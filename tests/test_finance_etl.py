import os
from collections import Counter
from contextlib import closing
from pathlib import Path

import psycopg2
import pytest

from pipelines import finance
from pipelines.finance import run
from pipelines.reconcile import reconcile
from simulators.source_layout import HEADERS


def sample(*, extra=False):
    data = {
        "branches": [("BR-01", "Pune", "Pune", "West")],
        "departments": [("DEP-01", "Services")],
        "products_services": [("PRD-01", "Installation", "SERVICE", "Support")],
        "customers": [("CUS-01", "Demo Customer", "Retail")],
        "accounts_receivable": [("INV-01", "CUS-01", "BR-01", "2025-01-05", "2025-01-31", 1000, "POSTED")],
        "revenue_transactions": [
            ("REV-01", "INV-01", "BR-01", "DEP-01", "PRD-01", "2025-01-05", 1, 1000, 0, 350, "POSTED"),
        ],
        "settlements": [("SET-01", "INV-01", "", "2025-01-20", 200, "POSTED")],
    }
    if extra:
        data["customers"].append(("CUS-02", "Demo Customer 2", "Retail"))
    return {tab: [(number, list(row)) for number, row in enumerate(data.get(tab, []), start=2)] for tab in HEADERS}


def state(publication):
    return publication.writes


def test_typed_rows_and_reconciliation():
    baseline = reconcile(sample(), {tab: {} for tab in HEADERS}, set())
    assert baseline.summary["rejected"] == 0
    raw = sample(extra=True)
    raw["branches"][0][1][1] = " Pune Studio "
    raw["revenue_transactions"][0][1][7] = "INR 1,000.00"
    raw["settlements"] = []
    first = reconcile(raw, state(baseline), set())
    assert first.summary["tables"]["customers"]["inserted"] == 1
    assert first.summary["tables"]["branches"]["updated"] == 1
    assert first.summary["tables"]["revenue_transactions"]["updated"] == 0
    assert first.summary["delete_candidates"] == 1
    second = reconcile(raw, state(baseline), first.pending)
    assert second.deletes["settlements"] == [("SET-01",)]
    assert second.summary["delete_candidates"] == 0


def test_invalid_edits_protect_previous_and_new_orphans_are_rejected():
    baseline = reconcile(sample(), {tab: {} for tab in HEADERS}, set())
    raw = sample()
    raw["accounts_receivable"][0][1][5] = 900
    raw["revenue_transactions"].append((3, ["REV-02", "INV-50", "BR-01", "DEP-01", "PRD-01",
                                           "2025-01-05", 1, 25, 0, 5, "POSTED"]))
    result = reconcile(raw, state(baseline), set())
    assert not result.writes["accounts_receivable"]
    assert not result.writes["revenue_transactions"]
    assert Counter(error.code for error in result.rejects) == {"CROSS_RULE": 2}


def test_invalid_keys_hold_deletions_and_duplicates_keep_prior_data():
    baseline = reconcile(sample(), {tab: {} for tab in HEADERS}, set())
    raw = sample()
    raw["settlements"][0][1][0] = ""
    raw["branches"].append((3, ["br-01", "Other", "Pune", "West"]))
    result = reconcile(raw, state(baseline), {("settlements", ("SET-01",))})
    assert result.summary["deletions_blocked"]["settlements"]["invalid_primary_keys"]
    assert not result.deletes["settlements"]
    assert not result.writes["branches"]
    assert Counter(error.code for error in result.rejects) == {"DUPLICATE_KEY": 2, "INVALID_KEY": 1}


def test_blank_invalid_types_and_formula_are_quarantined():
    raw = sample()
    raw["customers"][0][1][1] = ""
    raw["revenue_transactions"][0][1][6] = "not a quantity"
    raw["settlements"][0][1][4] = "=200"
    baseline = reconcile(raw, {tab: {} for tab in HEADERS}, set())
    assert Counter(error.code for error in baseline.rejects)["INVALID_ROW"] == 3
    assert baseline.writes["accounts_receivable"] == {}


def test_database_connection_failure_stops_before_source_extraction(monkeypatch, caplog):
    monkeypatch.setenv("FINANCE_DATABASE_URL", "postgresql://fake:private-value@localhost/finance")
    monkeypatch.setenv("FINANCE_SHEET_ID", "fixture-source")

    def fail(*args, **kwargs):
        raise psycopg2.OperationalError("private-value")

    def unexpected_source():
        pytest.fail("A failed database connection must not trigger extraction")

    monkeypatch.setattr(finance.psycopg2, "connect", fail)
    monkeypatch.setattr(finance, "open_source", unexpected_source)
    monkeypatch.setattr("sys.argv", ["finance"])
    with pytest.raises(SystemExit) as failure:
        finance.main()
    assert failure.value.code == 1
    assert "OperationalError" in caplog.text
    assert "private-value" not in caplog.text


@pytest.mark.skipif(not os.getenv("FINANCE_TEST_DATABASE_URL"), reason="requires a disposable PostgreSQL database")
def test_transactional_publication_and_audit():
    database_url = os.environ["FINANCE_TEST_DATABASE_URL"]
    directory = Path(__file__).resolve().parents[1] / "database" / "schemas"
    with closing(psycopg2.connect(database_url)) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regnamespace('finance'), to_regnamespace('pipeline')")
            assert cursor.fetchone() == (None, None), "Use an empty disposable test database"
            for migration in sorted(directory.glob("*.sql")):
                cursor.execute(migration.read_text(encoding="utf8"))
        original = run(connection, "fixture-source", sample)
        assert original["tables"]["revenue_transactions"]["inserted"] == 1
        replay = run(connection, "fixture-source", sample)
        assert replay["tables"]["revenue_transactions"]["updated"] == 0

        def changed():
            rows = sample(extra=True)
            rows["settlements"] = []
            rows["branches"][0][1][1] = "New Pune Name"
            return rows

        assert run(connection, "fixture-source", changed)["delete_candidates"] == 1
        deleted = run(connection, "fixture-source", changed)
        assert deleted["tables"]["settlements"]["deleted"] == 1

        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE finance.revenue_transactions ADD CHECK (unit_price <> 900)")
        connection.commit()

        def fails_during_load():
            rows = changed()
            rows["branches"][0][1][1] = "Should roll back"
            rows["accounts_receivable"][0][1][5] = 900
            rows["revenue_transactions"][0][1][7] = 900
            return rows

        with pytest.raises(psycopg2.errors.CheckViolation):
            run(connection, "fixture-source", fails_during_load)

        def interrupt():
            raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            run(connection, "fixture-source", interrupt)

        with connection.cursor() as cursor:
            cursor.execute("SELECT branch_name FROM finance.branches")
            assert cursor.fetchone() == ("New Pune Name",)
            cursor.execute("SELECT count(*) FROM finance.settlements")
            assert cursor.fetchone() == (0,)
            cursor.execute("SELECT status FROM pipeline.runs ORDER BY run_id DESC LIMIT 2")
            assert cursor.fetchall() == [("INTERRUPTED",), ("FAILED",)]
            cursor.execute("SELECT run_id FROM pipeline.latest_success")
            assert cursor.fetchone() == (deleted["run_id"],)
