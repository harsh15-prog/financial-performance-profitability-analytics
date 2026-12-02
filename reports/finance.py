"""Generate an Excel snapshot from the finance dashboard's SQL."""

import argparse
import os
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from dotenv import load_dotenv
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from dashboard.data import Filters, dimensions, options, query, reader, recent_rejections, recent_runs, refresh_status

PERIODS = ("Daily", "Weekly", "Monthly")
METRICS = {
    "revenue": "Net revenue", "total_expenses": "Total expenses", "gross_profit": "Gross profit",
    "operating_profit": "Operating profit", "gross_margin": "Gross margin", "operating_margin": "Operating margin",
}
RATES = {"gross_margin", "operating_margin", "contribution", "mom_growth", "yoy_growth"}
DATE_FORMAT = "dd mmm yyyy"
INR = '"₹"#,##0.00;("₹"#,##0.00);"–"'
KOLKATA = ZoneInfo("Asia/Kolkata")


def report_start(period, end):
    if period == "Daily":
        return end
    if period == "Weekly":
        return end - timedelta(days=end.weekday())
    if period == "Monthly":
        return end.replace(day=1)
    raise ValueError(f"Unknown report period: {period}")


def append(sheet, values):
    sheet.append(tuple(values))
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"
        cell.font = Font(name="Helvetica Neue", size=10, color="172B34")
        cell.alignment = Alignment(vertical="center")


def initialize(sheet, title, width):
    sheet.sheet_view.showGridLines = False
    sheet.column_dimensions["A"].width = 2
    sheet["B2"] = title
    sheet["B2"].font = Font(name="Helvetica Neue", size=14, bold=True, color="172B34")
    for column in range(2, width + 2):
        sheet.cell(row=2, column=column).border = Border(bottom=Side(style="thin", color="536D73"))
        sheet.column_dimensions[get_column_letter(column)].width = 20
    sheet["B3"] = sheet.title
    sheet["B3"].font = Font(name="Helvetica Neue", size=10, color="536D73")


def format_header(sheet, row):
    for cell in sheet[row][1:]:
        cell.fill = PatternFill("solid", fgColor="E6EEF0")
        cell.font = Font(name="Helvetica Neue", size=10, color="172B34", bold=True)
    sheet.row_dimensions[row].height = 17


def excel_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, datetime) and value.tzinfo:
        return value.astimezone(KOLKATA).replace(tzinfo=None)
    return value


def detail_sheet(workbook, name, frame, money=()):
    sheet = workbook.create_sheet(name)
    initialize(sheet, name, len(frame.columns))
    append(sheet, (None, *(name.replace("_", " ").title() for name in frame.columns)))
    format_header(sheet, 4)
    for values in frame.itertuples(index=False, name=None):
        append(sheet, (None, *(excel_value(value) for value in values)))
        for cell, field in zip(sheet[sheet.max_row][1:], frame.columns, strict=True):
            if cell.value is None:
                continue
            if field in RATES:
                cell.value /= 100
                cell.number_format = "0.00%"
            elif field in money:
                cell.number_format = INR
            elif isinstance(cell.value, date):
                cell.number_format = DATE_FORMAT if not isinstance(cell.value, datetime) else f"{DATE_FORMAT} hh:mm"
        sheet.row_dimensions[sheet.max_row].height = 14
    if sheet.max_row > 4:
        sheet.auto_filter.ref = f"B4:{get_column_letter(sheet.max_column)}{sheet.max_row}"
    sheet.freeze_panes = "C5"
    if "favorable_variance" in frame and not frame.empty:
        column = get_column_letter(frame.columns.get_loc("favorable_variance") + 2)
        sheet.conditional_formatting.add(
            f"{column}5:{column}{sheet.max_row}",
            CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor="FCE8E5")),
        )
    return sheet


def executive_summary(sheet, data, filters, period, status, branch_name, department_name):
    initialize(sheet, "Asterfield management report", 5)
    sheet.column_dimensions["B"].width = 36
    append(sheet, (None, "Reporting period", period, filters.start, filters.end))
    for cell in ("D4", "E4"):
        sheet[cell].number_format = DATE_FORMAT
    append(sheet, (None, "Scope", branch_name, department_name))
    append(sheet, (None, "Generated (IST)", datetime.now(KOLKATA).replace(tzinfo=None)))
    sheet["C6"].number_format = f"{DATE_FORMAT} hh:mm"
    append(sheet, (None, "Latest successful ETL run", status["run_id"] if status else None))
    append(sheet, (None, "Metric", "Selected period", "Prior equal period", "Change", "Unit"))
    format_header(sheet, 8)
    data = data.set_index("period")
    current = data.loc["Selected"] if "Selected" in data.index else {}
    previous = data.loc["Previous"] if "Previous" in data.index else {}
    for field, label in METRICS.items():
        amounts = [excel_value(selection.get(field)) for selection in (current, previous)]
        margin = field in RATES
        change = amounts[0] - amounts[1] if None not in amounts else None
        displayed = [amount / 100 if margin and amount is not None else amount for amount in amounts]
        append(sheet, (None, label, *displayed, change, "pp" if margin else "INR"))
        for cell in sheet[sheet.max_row][2:5]:
            cell.number_format = ("0.00%" if cell.column != 5 else "0.00") if margin else INR
    change = sheet["E12"].value
    if change is not None:
        direction = "increased" if change > 0 else "decreased" if change < 0 else "was flat"
        note = f"Operating profit {direction} by ₹{abs(change):,.0f} versus the prior equal-length period."
        if change == 0:
            note = "Operating profit was unchanged versus the prior equal-length period."
        append(sheet, (None, note))
        sheet.merge_cells("B15:F15")
    chart = BarChart()
    chart.title = "Selected period vs prior period"
    chart.y_axis.title = "INR"
    chart.add_data(Reference(sheet, min_col=3, max_col=4, min_row=8, max_row=12), titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=2, min_row=9, max_row=12))
    chart.width = 19
    sheet.add_chart(chart, "B17")


def build_report(database_url, end, branch, department, period):
    filters = Filters(report_start(period, end), end, branch, department)
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    with reader(database_url) as cursor:
        branches, departments = dimensions(cursor)
        executive_summary(summary, query(cursor, "performance", filters), filters, period, refresh_status(cursor),
                          branches.get(branch, "All branches"), departments.get(department, "All departments"))
        detail_sheet(wb, "Branch and Department", query(cursor, "organization", filters),
                     {"revenue", "direct_cost", "operating_expense", "operating_profit"})
        detail_sheet(wb, "Expenses", query(cursor, "expenses", filters), {"expense"})
        detail_sheet(wb, "Budget Variance", query(cursor, "budget", filters), {"actual", "budget", "favorable_variance"})
        open_items = query(cursor, "aging", filters)
        aging = open_items.groupby(["kind", "aging_bucket"], as_index=False)["outstanding"].sum()
        detail_sheet(wb, "Aging by Branch Scope", aging, {"outstanding"})
        detail_sheet(wb, "Pipeline Runs", recent_runs(cursor))
        detail_sheet(wb, "Validation Errors", recent_rejections(cursor))
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period", choices=PERIODS, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat)
    parser.add_argument("--branch", default="")
    parser.add_argument("--department", default="")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    load_dotenv()
    database_url = os.getenv("FINANCE_DASHBOARD_DATABASE_URL") or os.getenv("FINANCE_DATABASE_URL")
    if not database_url:
        parser.error("Set FINANCE_DATABASE_URL or FINANCE_DASHBOARD_DATABASE_URL.")
    first, last, branches, departments = options(database_url)
    if not first or args.branch not in {"", *branches} or args.department not in {"", *departments}:
        parser.error("The database has no published rows or the branch or department ID is unknown.")
    end = args.as_of or last
    if not first <= end <= last:
        parser.error("Choose a date within the published data range.")
    content = build_report(database_url, end, args.branch, args.department, args.period)
    with args.output.open("xb") as report:
        report.write(content)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
