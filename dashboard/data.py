"""Read the finance dashboard's parameterized queries."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor

QUERY_DIRECTORY = Path(__file__).resolve().parents[1] / "database" / "queries"
QUERIES = {file.stem: file.read_text(encoding="utf-8") for file in QUERY_DIRECTORY.glob("*.sql")}


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    branch: str = ""
    department: str = ""

    def parameters(self):
        return {
            "start": self.start,
            "end": self.end,
            "previous_start": self.start - (self.end - self.start + timedelta(days=1)),
            "branch": self.branch,
            "department": self.department,
        }


@contextmanager
def reader(database_url):
    with closing(psycopg2.connect(database_url, connect_timeout=8)) as connection:
        connection.set_session(readonly=True, isolation_level="REPEATABLE READ")
        with connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SET LOCAL statement_timeout = '30s'")
            yield cursor


def table(cursor, statement, parameters=None):
    cursor.execute(statement, parameters)
    names = [column.name for column in cursor.description]
    return pd.DataFrame.from_records(cursor.fetchall(), columns=names, coerce_float=True)


def query(cursor, name, filters):
    return table(cursor, QUERIES[name], filters.parameters())


def dimensions(cursor):
    cursor.execute("SELECT branch_id, branch_name FROM finance.branches ORDER BY branch_name")
    branches = {item["branch_id"]: item["branch_name"] for item in cursor}
    cursor.execute("SELECT department_id, department_name FROM finance.departments ORDER BY department_name")
    departments = {item["department_id"]: item["department_name"] for item in cursor}
    return branches, departments


def options(database_url):
    with reader(database_url) as cursor:
        cursor.execute("SELECT MIN(posting_date) AS first_date, MAX(posting_date) AS last_date FROM analytics.pnl_entries")
        dates = cursor.fetchone()
        branches, departments = dimensions(cursor)
    return dates["first_date"], dates["last_date"], branches, departments


def refresh_status(cursor):
    cursor.execute("SELECT run_id, finished_at, detail FROM pipeline.latest_success")
    return cursor.fetchone()


def recent_runs(cursor):
    return table(cursor, """
        SELECT run_id, status, started_at, finished_at,
               (detail ->> 'rejected')::int AS rejected_rows,
               (detail ->> 'delete_candidates')::int AS delete_candidates
        FROM pipeline.runs ORDER BY run_id DESC LIMIT 20
    """)


def recent_rejections(cursor):
    return table(cursor, """
        SELECT worksheet, code, validation_errors FROM analytics.latest_rejection_counts
        ORDER BY validation_errors DESC, worksheet, code
    """)
