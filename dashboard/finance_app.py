"""Streamlit dashboard for Asterfield Business Services."""

import os
import sys
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import psycopg2
import streamlit as st
from dotenv import load_dotenv

# Streamlit Community Cloud adds the entry script's directory to sys.path.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dashboard.data import Filters, options, query, reader, recent_rejections, recent_runs, refresh_status
from reports.finance import PERIODS, build_report

VIEWS = (
    "Executive Overview",
    "Revenue Analysis",
    "Expense Analysis",
    "Profitability Analysis",
    "Budget vs Actual",
    "Branch and Department Performance",
    "Receivables and Payables",
    "Data Quality and Pipeline Monitoring",
)
PALETTE = ["#087D70", "#4267AA", "#B66B32", "#815FA8"]
AGING_BUCKETS = ["Current", "1–30 days", "31–60 days", "61–90 days", "91+ days"]
KOLKATA = ZoneInfo("Asia/Kolkata")


def present(value):
    return value is not None and bool(pd.notna(value))


def rupees(value):
    if not present(value):
        return "—"
    return f"{'-' if value < 0 else ''}₹{abs(value):,.0f}"


def percentage(value):
    return f"{value:,.2f}%" if present(value) else "—"


def metric_strip(performance, fields):
    totals = performance.set_index("period")
    selected = totals.loc["Selected"] if "Selected" in totals.index else {}
    previous = totals.loc["Previous"] if "Previous" in totals.index else {}
    for column, (field, label) in zip(st.columns(len(fields)), fields, strict=True):
        current, prior = selected.get(field), previous.get(field)
        margin = field.endswith("margin")
        delta = None
        if present(current) and present(prior):
            if margin:
                delta = f"{current - prior:+.2f} pp"
            elif prior:
                delta = f"{100 * (current - prior) / abs(prior):+.1f}%"
        column.metric(label, percentage(current) if margin else rupees(current), delta,
                      delta_color="inverse" if field in ("direct_cost", "operating_expense", "total_expenses") else "normal")


def readable(data):
    return data.rename(columns=lambda field: field.replace("_", " ").title())


def show_table(data):
    st.dataframe(readable(data), hide_index=True, width="stretch")


def chart_lines(data, fields, labels=None):
    if data.empty or data[list(fields)].dropna(how="all").empty:
        st.info("No posted transactions for these filters.")
        return
    shown = data[["month", *fields]].rename(columns=labels or {})
    chart = px.line(shown, x="month", y=list(shown.columns[1:]), markers=True,
                    color_discrete_sequence=PALETTE, labels={"month": "Month", "value": "INR", "variable": "Metric"})
    chart.update_layout(legend_title_text=None, margin=dict(t=12, b=12, l=8, r=8), hovermode="x unified")
    st.plotly_chart(chart, width="stretch")


def show_overview(cursor, filters):
    st.caption("Change versus the preceding period of equal length.")
    metric_strip(query(cursor, "performance", filters), (
        ("revenue", "Net revenue"), ("total_expenses", "Total expenses"),
        ("operating_profit", "Operating profit"), ("operating_margin", "Operating margin"),
    ))
    st.subheader("Revenue and operating profit")
    chart_lines(query(cursor, "monthly", filters), ("revenue", "operating_profit"),
                {"revenue": "Net revenue", "operating_profit": "Operating profit"})
    st.subheader("Results by branch and department")
    show_table(query(cursor, "organization", filters))


def show_revenue(cursor, filters):
    metric_strip(query(cursor, "performance", filters), (("revenue", "Net revenue"),))
    data = query(cursor, "monthly", filters)
    st.subheader("Net revenue by month")
    chart_lines(data, ("revenue",), {"revenue": "Net revenue"})
    st.subheader("Monthly and annual growth")
    show_table(data[["month", "revenue", "mom_growth", "yoy_growth"]])
    st.caption("Growth compares complete calendar months. Partial months or unavailable comparison periods are blank.")
    st.subheader("Customer revenue contribution")
    show_table(query(cursor, "customers", filters))


def show_expenses(cursor, filters):
    metric_strip(query(cursor, "performance", filters), (
        ("total_expenses", "Total expenses"), ("direct_cost", "Direct costs"), ("operating_expense", "Operating expenses"),
    ))
    st.subheader("Expense contribution")
    data = query(cursor, "expenses", filters)
    if not data.empty:
        st.plotly_chart(px.bar(data, x="expense", y="category", orientation="h",
                              color_discrete_sequence=PALETTE, labels={"expense": "INR", "category": "Category"}),
                        width="stretch")
    show_table(data)


def show_profitability(cursor, filters):
    metric_strip(query(cursor, "performance", filters), (
        ("gross_profit", "Gross profit"), ("operating_profit", "Operating profit"),
        ("gross_margin", "Gross margin"), ("operating_margin", "Operating margin"),
    ))
    st.subheader("Operating profit by month")
    chart_lines(query(cursor, "monthly", filters), ("operating_profit",), {"operating_profit": "Operating profit"})
    st.subheader("Profitability by branch and department")
    show_table(query(cursor, "organization", filters))


def show_budget(cursor, filters):
    st.caption("Compares complete months. A positive variance is favorable. Blank budget values mark unplanned activity.")
    frame = query(cursor, "budget", filters)
    if frame.empty:
        st.info("Select at least one complete month to compare budgets and actuals.")
        return
    selection = st.selectbox("Measure", ("Revenue", "Direct cost", "Operating expense"))
    selected = frame[frame["measure"] == selection.upper().replace(" ", "_")]
    monthly = selected.groupby("month", as_index=False)[["actual", "budget"]].sum(min_count=1)
    chart_lines(monthly, ("actual", "budget"), {"actual": "Actual", "budget": "Budget"})
    st.subheader("Variance by branch and department")
    selected = readable(selected.drop(columns="measure"))
    styled = selected.style.map(
        lambda value: "color: #a52727; font-weight: 600" if present(value) and value < 0 else "",
        subset=["Favorable Variance"],
    )
    st.dataframe(styled, hide_index=True, width="stretch")
    st.subheader("Financial targets")
    targets = query(cursor, "targets", filters)
    if targets.empty:
        st.caption("No targets are defined for the selected scope and months.")
    else:
        show_table(targets)


def show_organization(cursor, filters):
    data = query(cursor, "organization", filters)
    st.caption("Choose a branch or department in the sidebar to drill into results.")
    group = st.radio("Group operating profit by", ("Branch", "Department"), horizontal=True)
    if not data.empty:
        group = group.lower()
        rolled_up = data.groupby(group, as_index=False)["operating_profit"].sum()
        st.plotly_chart(px.bar(rolled_up, x=group, y="operating_profit", color_discrete_sequence=PALETTE,
                              labels={group: group.title(), "operating_profit": "Operating profit (INR)"}), width="stretch")
    show_table(data)


def show_aging(cursor, filters):
    st.caption(f"As of {filters.end:%d %B %Y}. Aging uses whole documents and follows the branch filter.")
    data = query(cursor, "aging", filters)
    if data.empty:
        st.info("No open balances for this branch and date.")
        return
    for column, kind in zip(st.columns(2), ("Receivables", "Payables"), strict=True):
        amount = data.loc[data["kind"] == kind, "outstanding"].sum()
        column.metric(f"Open {kind.lower()}", rupees(amount))
    summary = data.groupby(["kind", "aging_bucket"], as_index=False)["outstanding"].sum()
    st.plotly_chart(px.bar(summary, x="aging_bucket", y="outstanding", color="kind", barmode="group",
                          category_orders={"aging_bucket": AGING_BUCKETS}, color_discrete_sequence=PALETTE,
                          labels={"aging_bucket": "Aging bucket", "outstanding": "Outstanding (INR)", "kind": "Type"}),
                    width="stretch")
    kind = st.selectbox("Document type", ("Receivables", "Payables"))
    selected = data[data["kind"] == kind].drop(columns="kind")
    st.caption(f"Showing the 200 longest overdue documents first, out of {len(selected):,} open documents.")
    show_table(selected.head(200))


def show_quality(cursor, _filters):
    runs = recent_runs(cursor)
    st.caption("This view covers the whole workbook and ignores financial filters.")
    if not runs.empty:
        st.metric("Latest run status", runs.iloc[0]["status"])
    st.subheader("Recent ETL runs")
    show_table(runs)
    st.subheader("Validation issues in the latest successful run")
    errors = recent_rejections(cursor)
    if errors.empty:
        st.success("No validation issues recorded for the latest successful run.")
    else:
        show_table(errors)


RENDERERS = dict(zip(VIEWS, (
    show_overview, show_revenue, show_expenses, show_profitability, show_budget, show_organization, show_aging, show_quality,
), strict=True))


@st.cache_data(ttl=60, show_spinner=False)
def cached_options(database_url):
    return options(database_url)


@st.fragment(run_every="60s")
def render_page(database_url, page, filters):
    try:
        with reader(database_url) as cursor:
            status = refresh_status(cursor)
            left, right = st.columns([3, 1], vertical_alignment="center")
            if status:
                time = status["finished_at"].astimezone(KOLKATA)
                left.caption(f"Last successful data refresh · {time:%d %b %Y, %H:%M IST} · View checks every minute")
            else:
                left.caption("No successful ETL run recorded.")
            right.button("Refresh view", width="stretch")
            RENDERERS[page](cursor, filters)
    except psycopg2.Error:
        st.error("Finance data is temporarily unavailable. Check the database connection or try refreshing.")


def main():
    load_dotenv()
    st.set_page_config(page_title="Asterfield Finance", page_icon="📊", layout="wide")
    st.sidebar.title("Asterfield Finance")
    st.sidebar.caption("Simulated management data")
    page = st.sidebar.radio("Navigate", VIEWS)
    st.title(page)
    database_url = os.getenv("FINANCE_DASHBOARD_DATABASE_URL") or os.getenv("FINANCE_DATABASE_URL")
    if not database_url:
        st.info("Set FINANCE_DASHBOARD_DATABASE_URL or FINANCE_DATABASE_URL to open the dashboard.")
        return
    try:
        first, last, branches, departments = cached_options(database_url)
    except psycopg2.Error:
        st.error("Could not read the finance database. Check the connection and run the analytics migration.")
        return
    if first is None or last is None:
        st.info("Run the finance ETL to publish data for this dashboard.")
        return
    selection = st.sidebar.date_input("Posting dates", (max(first, last - timedelta(days=364)), last),
                                      min_value=first, max_value=last, format="DD/MM/YYYY")
    if len(selection) != 2:
        st.info("Select a start and end date.")
        return
    branch = st.sidebar.selectbox("Branch", ("", *branches), format_func=lambda key: branches.get(key, "All branches"))
    department = st.sidebar.selectbox("Department", ("", *departments),
                                      format_func=lambda key: departments.get(key, "All departments"),
                                      disabled=page == "Receivables and Payables")
    with st.sidebar.expander("Excel management report"):
        period = st.selectbox("Reporting period", PERIODS, index=2)
        st.caption("Includes data through the selected end date.")
        st.download_button("Download Excel",
                           data=lambda: build_report(database_url, selection[1], branch, department, period),
                           file_name=f"asterfield-{period.lower()}-{selection[1]}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           on_click="ignore", width="stretch")
    render_page(database_url, page, Filters(*selection, branch, department))


main()
