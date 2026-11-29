"""Run the Asterfield finance simulator from the repository root."""

import argparse
import json
import sys
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
from time import sleep
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google.auth.exceptions import GoogleAuthError, TransportError
from gspread.exceptions import APIError, SpreadsheetNotFound
from requests.exceptions import RequestException

from .generate import chunks, financial_groups, master_data, plan, shift_month
from .sheets import SheetWriter, connect, setup


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def month_value(value):
    if len(value) != 7:
        raise argparse.ArgumentTypeError("Enter a month as YYYY-MM.")
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError as error:
        raise argparse.ArgumentTypeError("Enter a valid month as YYYY-MM.") from error


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("setup", help="Create missing tabs and validate existing headers.")
    local_today = today()
    history = modes.add_parser("history", help="Seed one historical window in the workbook.")
    history.add_argument("--end-month", type=month_value, default=shift_month(local_today, -1))
    history.add_argument("--months", type=int, default=24, choices=range(1, 25), metavar="1..24")
    history.set_defaults(standard_revenue=50_000, standard_expense=25_000)
    daily = modes.add_parser("daily", help="Append activity for one business date.")
    daily.add_argument("--date", type=date.fromisoformat, default=local_today - timedelta(days=1))
    daily.set_defaults(standard_revenue=90, standard_expense=38)
    for mode in (history, daily):
        mode.add_argument("--seed", type=int, default=2025)
        mode.add_argument("--revenue-lines", type=int)
        mode.add_argument("--expense-lines", type=int)
        mode.add_argument("--dry-run", action="store_true", help="Generate locally and print counts without contacting Google.")
    args = parser.parse_args()
    if args.mode == "setup":
        return args
    args.revenue_lines = args.standard_revenue if args.revenue_lines is None else args.revenue_lines
    args.expense_lines = args.standard_expense if args.expense_lines is None else args.expense_lines
    if min(args.revenue_lines, args.expense_lines) < 0 or not 0 < args.revenue_lines + args.expense_lines <= 100_000:
        parser.error("Provide nonnegative line counts totaling between 1 and 100,000.")
    if args.mode == "history":
        args.start = shift_month(args.end_month, 1 - args.months)
        args.end = args.end_month.replace(day=monthrange(args.end_month.year, args.end_month.month)[1])
        if args.end >= local_today:
            parser.error("--end-month must be a completed business month.")
        args.batch = f"history-{args.start:%Y-%m}_{args.end:%Y-%m}"
    else:
        args.start = args.end = args.date
        if args.date > local_today:
            parser.error("--date cannot be in the future.")
        args.batch = f"daily-{args.date}"
    return args


def check_history_window(writer, args):
    historical_runs = {
        batch.removeprefix("run-")
        for batch in writer.published if batch.startswith("run-history-")
    }
    if args.mode == "history":
        if historical_runs - {args.batch}:
            raise ValueError("This workbook already has a different historical seed window.")
        for batch in writer.published:
            if batch.startswith("run-daily-") and args.start <= date.fromisoformat(batch[10:]) <= args.end:
                raise ValueError("Historical seed overlaps an existing daily simulation.")
    else:
        for batch in historical_runs:
            start_month, end_month = batch.removeprefix("history-").split("_")
            if start_month <= f"{args.date:%Y-%m}" <= end_month:
                raise ValueError("Daily simulation date falls within the existing historical seed window.")


def simulate(args, writer=None):
    if writer is not None:
        check_history_window(writer, args)
        parameters = [args.seed, args.revenue_lines, args.expense_lines]
        writer.publish(f"run-{args.batch}", {}, context=parameters)
    counts = Counter()
    written_chunks = 0

    def send(batch_id, tables):
        nonlocal written_chunks
        counts.update({tab: len(rows) for tab, rows in tables.items()})
        if writer is not None and writer.publish(batch_id, tables):
            written_chunks += 1

    send("master-v1", master_data())
    month = args.start.replace(day=1)
    while month <= args.end:
        send(f"plan-{month:%Y-%m}", plan(month))
        month = shift_month(month, 1)
    groups = financial_groups(
        args.batch, args.seed, args.start, args.end, args.revenue_lines, args.expense_lines,
    )
    for index, tables in enumerate(chunks(groups), start=1):
        send(f"{args.batch}-{index:04}", tables)
    return {"batch": args.batch, "dry_run": writer is None, "new_data_batches": written_chunks,
            "generated_rows": dict(sorted(counts.items()))}


def execute(args):
    if args.mode == "setup":
        return {"tabs_created": setup(connect())}
    return simulate(args, None if args.dry_run else SheetWriter(connect()))


def execute_with_retry(args):
    for attempt in range(1, 9):
        try:
            return execute(args)
        except (APIError, RequestException, TransportError) as error:
            if isinstance(error, APIError) and error.response.status_code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 8:
                raise
            delay = min(30, 3 * attempt)
            print(f"Temporary Sheets connection error. Rechecking batch markers in {delay}s.", file=sys.stderr)
            sleep(delay)


def main():
    load_dotenv()
    args = arguments()
    try:
        print(json.dumps(execute_with_retry(args), indent=2))
    except (ValueError, GoogleAuthError, APIError, SpreadsheetNotFound, RequestException) as error:
        raise SystemExit(f"Finance simulator: {error}") from error


if __name__ == "__main__":
    main()
