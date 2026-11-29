"""Run the Sheets-to-PostgreSQL finance ETL."""

import argparse
import json
import logging
import os
from contextlib import closing

import psycopg2
from dotenv import load_dotenv

from simulators.source_layout import HEADERS

from .postgres import begin_run, finish, publish, read_previous
from .reconcile import reconcile
from .source import extract, open_source

LOG = logging.getLogger(__name__)


def run(connection, source_id, read_source):
    run_id = begin_run(connection, source_id)
    try:
        LOG.info("Finance ETL run %s started", run_id)
        records = read_source()
        previous, pending = read_previous(connection)
        result = reconcile(records, previous, pending)
        publish(connection, run_id, source_id, result)
    except (Exception, KeyboardInterrupt) as error:
        status = "INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "FAILED"
        try:
            connection.rollback()
            finish(connection, run_id, status, {"error_type": type(error).__name__})
            connection.commit()
        except psycopg2.Error:
            LOG.error("Could not update run %s after the database connection failed", run_id)
        raise
    LOG.info("Published finance ETL run %s with %s validation errors", run_id, result.summary["validation_errors"])
    return {"run_id": run_id, **result.summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="Validate the complete source without a database or writes.")
    args = parser.parse_args()
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if args.preflight:
            result = reconcile(extract(open_source()), {tab: {} for tab in HEADERS}, set())
            print(json.dumps(result.summary, indent=2))
            if result.rejects:
                raise SystemExit(2)
            return
        database_url, source_id = os.getenv("FINANCE_DATABASE_URL"), os.getenv("FINANCE_SHEET_ID")
        if not database_url or not source_id:
            raise ValueError("Set FINANCE_DATABASE_URL and FINANCE_SHEET_ID in the finance project environment.")
        with closing(psycopg2.connect(database_url, connect_timeout=15)) as connection:
            print(json.dumps(run(connection, source_id, lambda: extract(open_source())), indent=2))
    except ValueError as error:
        LOG.error("%s", error)
        raise SystemExit(1) from error
    except Exception as error:
        LOG.error("Finance ETL stopped (%s). Check database, source permissions and run logs.", type(error).__name__)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
