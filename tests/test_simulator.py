from collections import Counter
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from requests.exceptions import ConnectionError

from simulators import finance
from simulators.finance import simulate
from simulators.generate import chunks, financial_groups, master_data
from simulators.sheets import SheetWriter, row_data, setup
from simulators.source_layout import TITLE, WORKSHEET_HEADERS


def test_generation_is_deterministic_and_reconciles():
    start, end = date(2024, 11, 1), date(2026, 10, 31)
    inputs = ("history-test", 2025, start, end, 500, 220)
    groups = list(financial_groups(*inputs))
    assert groups == list(financial_groups(*inputs))
    assert groups != list(financial_groups("history-test", 2026, start, end, 500, 220))
    assert master_data() == master_data()
    customers = {row[0] for row in master_data()["customers"]}
    counts = Counter()
    keys = set()
    paid_dates = []
    overdue_receipt_seen = False
    for group in groups:
        counts.update({tab: len(rows) for tab, rows in group.items()})
        for rows in group.values():
            for row in rows:
                assert row[0] not in keys
                keys.add(row[0])
        if "accounts_receivable" in group:
            document = group["accounts_receivable"][0]
            lines = group["revenue_transactions"]
            total = sum(Decimal(str(line[7])) * line[6] - Decimal(str(line[8])) for line in lines)
            assert document[1] in customers
        else:
            document = group["accounts_payable"][0]
            lines = group["operating_expenses"]
            total = sum(Decimal(str(line[6])) for line in lines)
        assert all(line[1:3] == (document[0], document[2]) for line in lines)
        assert Decimal(str(document[5])) == total
        paid = sum(Decimal(str(row[4])) for row in group["settlements"])
        assert paid <= total
        for row in group["settlements"]:
            assert [key for key in row[1:3] if key is not None] == [document[0]]
            assert document[3] <= row[3] <= end.isoformat()
            paid_dates.append(row[3])
            overdue_receipt_seen |= row[1] is not None and row[3] > document[4]
    assert paid_dates and overdue_receipt_seen
    assert counts["revenue_transactions"] == 500
    assert counts["operating_expenses"] == 220
    for chunk in chunks(groups, max_rows=30):
        document_ids = {line[0] for tab in ("accounts_receivable", "accounts_payable") for line in chunk.get(tab, [])}
        assert all(line[1] in document_ids for tab in ("revenue_transactions", "operating_expenses") for line in chunk.get(tab, []))
        assert sum(map(len, chunk.values())) <= 30


def fake_book(tabs):
    book = Mock()
    book.fetch_sheet_metadata.return_value = {
        "properties": {"title": TITLE},
        "sheets": [{"properties": {"title": name, "sheetId": index}} for index, name in enumerate(tabs)],
    }
    book.values_batch_get.return_value = {"valueRanges": [{"values": [list(WORKSHEET_HEADERS[name])]} for name in tabs]}
    book.values_get.return_value = {}
    return book


def test_setup_preserves_other_tabs_and_creates_headers_once():
    book = fake_book([])
    book.fetch_sheet_metadata.return_value["sheets"].append({"properties": {"title": "Existing sheet", "sheetId": 1}})
    assert setup(book) == len(WORKSHEET_HEADERS)
    requests = book.batch_update.call_args.args[0]["requests"]
    assert not any("deleteSheet" in request for request in requests)
    added = [request["addSheet"]["properties"] for request in requests if "addSheet" in request]
    assert {entry["title"] for entry in added} == WORKSHEET_HEADERS.keys()
    assert not any(entry["sheetId"] == 1 for entry in added)
    assert setup(fake_book(WORKSHEET_HEADERS)) == 0


def test_sheet_writer_commits_payload_and_marker_in_same_request():
    book = fake_book(WORKSHEET_HEADERS)
    writer = SheetWriter(book)
    assert writer.publish("plan-2025-01", {"branches": [("BR-01", "Pune", "Pune", "West")]})
    requests = book.batch_update.call_args.args[0]["requests"]
    assert ["appendCells", "appendCells", "addNamedRange"] == [next(iter(request)) for request in requests]
    book.values_get.return_value = {"values": list(writer.published.items())}
    restarted = SheetWriter(book)
    assert not restarted.publish("plan-2025-01", {"branches": [("BR-01", "Pune", "Pune", "West")]})
    with pytest.raises(ValueError, match="different generated data"):
        restarted.publish("plan-2025-01", {"branches": []})
    assert book.batch_update.call_count == 1
    assert row_data(("001", None, 3.5))["values"] == [
        {"userEnteredValue": {"stringValue": "001"}}, {}, {"userEnteredValue": {"numberValue": 3.5}},
    ]


def test_dry_run_and_daily_overlap_guard():
    business_date = date(2025, 1, 5)
    args = SimpleNamespace(mode="daily", date=business_date, start=business_date, end=business_date,
                           seed=2025, batch=f"daily-{business_date}", revenue_lines=6, expense_lines=3)
    assert simulate(args)["generated_rows"]["revenue_transactions"] == 6
    writer = Mock()
    writer.published = {"run-history-2024-01_2025-12": "digest"}
    with pytest.raises(ValueError, match="existing historical seed window"):
        simulate(args, writer)
    writer.publish.assert_not_called()


def test_transient_connection_restarts_with_a_new_sheet_writer(monkeypatch):
    first_book, second_book = object(), object()
    connect = Mock(side_effect=[first_book, second_book])
    make_writer = Mock(side_effect=[ConnectionError("connection dropped"), Mock()])
    simulate = Mock(return_value={"new_data_batches": 0})
    sleep = Mock()
    monkeypatch.setattr(finance, "connect", connect)
    monkeypatch.setattr(finance, "SheetWriter", make_writer)
    monkeypatch.setattr(finance, "simulate", simulate)
    monkeypatch.setattr(finance, "sleep", sleep)
    args = SimpleNamespace(mode="history", dry_run=False)
    assert finance.execute_with_retry(args) == {"new_data_batches": 0}
    assert [invocation.args[0] for invocation in make_writer.call_args_list] == [first_book, second_book]
    sleep.assert_called_once_with(3)
