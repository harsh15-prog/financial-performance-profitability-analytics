"""Deterministic business source records. Amounts use integer paise internally."""

from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from random import Random

from faker import Faker

from .source_layout import EXPENSE_CATEGORIES, HEADERS

BRANCHES = (
    ("BR-01", "Pune", "Pune", "West"),
    ("BR-02", "Bengaluru", "Bengaluru", "South"),
    ("BR-03", "Mumbai", "Mumbai", "West"),
    ("BR-04", "Delhi", "New Delhi", "North"),
)
BRANCH_WEIGHTS = (25, 29, 34, 12)
DEPARTMENTS = (("DEP-01", "Equipment"), ("DEP-02", "Field Services"), ("DEP-03", "Support"))
# Product ID, name, type, category, department, base price in paise, cost percentage.
PRODUCTS = (
    ("PRD-01", "Desktop Scanner", "GOODS", "Office Equipment", "DEP-01", 865_000, 67),
    ("PRD-02", "Label Printer", "GOODS", "Office Equipment", "DEP-01", 1_440_000, 72),
    ("PRD-03", "Installation Visit", "SERVICE", "Field Service", "DEP-02", 365_000, 46),
    ("PRD-04", "Maintenance Plan", "SERVICE", "Support Services", "DEP-03", 620_000, 43),
    ("PRD-05", "Remote Support", "SERVICE", "Support Services", "DEP-03", 210_000, 39),
)
EXPENSE_BASE = dict(zip(EXPENSE_CATEGORIES, (194_000, 143_000, 53_000, 96_000, 42_000, 82_000, 35_000), strict=True))
CUSTOMER_IDS = tuple(f"CUS-{number:04}" for number in range(1, 241))
SEASON = (91, 93, 112, 89, 87, 92, 96, 101, 109, 126, 121, 110)


def money(paise):
    return paise / 100


def percent(amount, rate):
    return (amount * rate + 50) // 100


def namespace(batch_id):
    return f"{int.from_bytes(sha256(batch_id.encode()).digest()[:10]):025d}"


def master_data():
    fake = Faker("en_IN")
    fake.seed_instance(2025)
    return {
        "branches": list(BRANCHES),
        "departments": list(DEPARTMENTS),
        "products_services": [product[:4] for product in PRODUCTS],
        "customers": [
            (customer, f"Simulated {fake.company()}", ("Small Business", "Mid-market", "Enterprise")[i % 3])
            for i, customer in enumerate(CUSTOMER_IDS)
        ],
    }


def shift_month(month, offset):
    year, month_index = divmod(month.year * 12 + month.month - 1 + offset, 12)
    return date(year, month_index + 1, 1)


def plan(month):
    month = month.replace(day=1)
    batch = f"plan-{month:%Y-%m}"
    budgets, targets = [], []
    for branch, branch_weight in zip(BRANCHES, BRANCH_WEIGHTS, strict=True):
        for department, share in zip(DEPARTMENTS, (58, 25, 17), strict=True):
            planned_sales = 3_200_000_000 * branch_weight * share * SEASON[month.month - 1] // 1_000_000
            dimensions = (month.isoformat(), branch[0], department[0])
            for measure, value in (
                ("REVENUE", planned_sales),
                ("DIRECT_COST", percent(planned_sales, 61)),
                ("OPERATING_EXPENSE", percent(planned_sales, 22)),
            ):
                budgets.append((*dimensions, measure, money(value)))
    for index, branch in enumerate(BRANCHES, start=1):
        targets.append((f"TGT-{namespace(batch)}{index:02}", month.isoformat(), branch[0], None,
                        "OPERATING_MARGIN", "PCT", 18 + index))
    return {"monthly_budgets": budgets, "financial_targets": targets}


def posting_dates(start, end, count, rng, seasonal):
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    weights = [SEASON[day.month - 1] * (6 if day.weekday() < 5 else 2) if seasonal else
               (8 if day.day in (1, 25, 28) else 3) for day in days]
    return sorted(rng.choices(days, weights=weights, k=count))


def document_dates(dates, rng):
    offset = 0
    while offset < len(dates):
        day = dates[offset]
        stop = offset + 1
        max_lines = rng.choices((1, 2, 3), weights=(59, 30, 11))[0]
        while stop < len(dates) and dates[stop] == day and stop - offset < max_lines:
            stop += 1
        yield day, stop - offset
        offset = stop


def settlements_for(rng, document, issue, due, total, as_of, batch, sequence, is_sale):
    # Receipts include deposits, near-due payments, and overdue or open balances.
    pattern = rng.choices(("upfront", "single", "partial", "open"),
                          weights=(19, 46, 25, 10) if is_sale else (14, 66, 16, 4))[0]
    final_date = max(issue, due + timedelta(days=rng.randint(-7, 32 if is_sale else 14)))
    partial = percent(total, rng.randint(20, 55))
    payments = {
        "upfront": [(issue, total)],
        "single": [(final_date, total)],
        "partial": [(issue, partial), (final_date, total - partial)],
        "open": [],
    }
    invoice, bill = (document, None) if is_sale else (None, document)
    return [
        (f"SET-{batch}{sequence:09}{part}", invoice, bill, paid_on.isoformat(), money(amount), "POSTED")
        for part, (paid_on, amount) in enumerate(payments[pattern], start=1)
        if paid_on <= as_of and amount > 0
    ]


def financial_groups(batch_id, seed, start, end, revenue_lines, expense_lines):
    rng = Random(f"{seed}:{batch_id}")
    batch = namespace(batch_id)
    sequence = 0
    for is_sale, count in ((True, revenue_lines), (False, expense_lines)):
        dates = posting_dates(start, end, count, rng, is_sale)
        for posting, line_count in document_dates(dates, rng):
            sequence += 1
            branch_index = rng.choices(range(len(BRANCHES)), weights=BRANCH_WEIGHTS)[0]
            branch = BRANCHES[branch_index][0]
            document = f"{'INV' if is_sale else 'BILL'}-{batch}{sequence:09}"
            due = posting + timedelta(days=rng.choice((15, 30, 30, 45, 60)))
            lines = []
            total = 0
            for line_number in range(1, line_count + 1):
                line_key = f"{batch}{sequence:09}{line_number}"
                if is_sale:
                    product, _, _, _, department, price, cost_rate = rng.choice(PRODUCTS)
                    quantity = rng.choices((1, 2, 3, 5, 8), weights=(50, 25, 15, 8, 2))[0]
                    unit_price = percent(price, rng.randint(92, 109) + (0, 4, 6, -2)[branch_index])
                    discount = percent(quantity * unit_price, rng.choice((0, 0, 3, 5, 8, 12)))
                    unit_cost = percent(price, cost_rate + rng.randint(-5, 7) + (0, -3, 0, 5)[branch_index])
                    total += quantity * unit_price - discount
                    lines.append((f"REV-{line_key}", document, branch, department, product, posting.isoformat(),
                                  quantity, money(unit_price), money(discount), money(unit_cost), "POSTED"))
                else:
                    category = rng.choices(EXPENSE_CATEGORIES, weights=(13, 23, 13, 12, 15, 10, 14))[0]
                    department = rng.choice(DEPARTMENTS)[0]
                    amount = percent(5 * EXPENSE_BASE[category], rng.randint(69, 145) + (3, 18, 30, -8)[branch_index])
                    total += amount
                    lines.append((f"EXP-{line_key}", document, branch, department, category,
                                  posting.isoformat(), money(amount), "POSTED"))
            party = (rng.choice(CUSTOMER_IDS[:75] if rng.random() < 0.72 else CUSTOMER_IDS)
                     if is_sale else f"Simulated Business Supplier {rng.randint(1, 30)}")
            yield {
                ("accounts_receivable" if is_sale else "accounts_payable"): [
                    (document, party, branch, posting.isoformat(), due.isoformat(), money(total), "POSTED"),
                ],
                ("revenue_transactions" if is_sale else "operating_expenses"): lines,
                "settlements": settlements_for(
                    rng, document, posting, due, total, end, batch, sequence, is_sale,
                ),
            }


def chunks(groups, max_rows=800):
    combined = defaultdict(list)
    size = 0
    for group in groups:
        group_size = sum(map(len, group.values()))
        if size and size + group_size > max_rows:
            yield dict(combined)
            combined.clear()
            size = 0
        for tab, rows in group.items():
            if any(len(row) != len(HEADERS[tab]) for row in rows):
                raise ValueError(f"Incorrect row width for {tab}")
            combined[tab].extend(rows)
        size += group_size
    if size:
        yield dict(combined)
