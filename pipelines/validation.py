"""Normalize finance inputs and validate the proposed published dataset."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from simulators.source_layout import CHOICES, HEADERS

KEYS = {
    tab: (fields[0],) if tab != "monthly_budgets" else fields[:4]
    for tab, fields in HEADERS.items()
}
OFFSETS = {tab: {field: index for index, field in enumerate(fields)} for tab, fields in HEADERS.items()}
ID_PREFIX = dict(zip(
    ("branch_id", "department_id", "product_id", "customer_id", "invoice_id", "bill_id",
     "revenue_line_id", "expense_line_id", "target_id", "settlement_id"),
    ("BR", "DEP", "PRD", "CUS", "INV", "BILL", "REV", "EXP", "TGT", "SET"),
    strict=True,
))
FOREIGN_TABLES = {"branch_id": "branches", "department_id": "departments", "product_id": "products_services",
                  "customer_id": "customers", "invoice_id": "accounts_receivable", "bill_id": "accounts_payable"}
DOCUMENT_LINES = {"accounts_receivable": "revenue_transactions", "accounts_payable": "operating_expenses"}
NULLABLE = {"financial_targets": {"branch_id", "department_id"}, "settlements": {"invoice_id", "bill_id"}}
MONEY = {"original_amount", "unit_price", "discount_amount", "direct_unit_cost", "expense_amount", "budget_amount", "amount"}
CENT = Decimal("0.01")
NUMBER = re.compile(r"^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?$")


@dataclass(frozen=True)
class Rejection:
    tab: str
    row: int | None
    key: tuple | None
    code: str
    reason: str
    values: list | None


def lookup(tab, values, field):
    return values[OFFSETS[tab][field]]


def key_of(tab, values):
    return tuple(lookup(tab, values, field) for field in KEYS[tab])


def decimal_value(value, places, integer_digits):
    if isinstance(value, bool):
        raise ValueError("expected a number")
    text = str(value).strip().removeprefix("INR").removeprefix("₹").strip()
    if isinstance(value, str) and not NUMBER.fullmatch(text):
        raise ValueError("expected a decimal number")
    try:
        parsed = Decimal(text.replace(",", ""))
        if not parsed.is_finite() or abs(parsed) >= Decimal(10) ** integer_digits:
            raise ValueError("number is out of range")
        normalized = parsed.quantize(Decimal(10) ** -places)
    except InvalidOperation as error:
        raise ValueError("invalid decimal number") from error
    if normalized != parsed:
        raise ValueError(f"allows at most {places} decimals")
    return normalized


def business_date(value):
    if type(value) in (int, float) and 1 <= value <= 2958465 and value == int(value):
        return date(1899, 12, 30) + timedelta(days=int(value))
    if isinstance(value, str):
        for pattern in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(value, pattern).date()
            except ValueError:
                continue
    raise ValueError("expected a date without a time")


def normalize(tab, field, value):
    value = value.strip() if isinstance(value, str) else value
    if value is None or value == "":
        if field in NULLABLE.get(tab, ()):
            return None
        raise ValueError("required field is empty")
    if isinstance(value, str) and value.startswith("="):
        raise ValueError("formula cells are not accepted in the source")
    if field in ID_PREFIX:
        if not isinstance(value, str) or not re.fullmatch(ID_PREFIX[field] + r"-[0-9]+", value.upper()):
            raise ValueError(f"expected a {ID_PREFIX[field]} identifier")
        return value.upper()
    if field in CHOICES:
        if isinstance(value, str):
            option = value.upper().replace(" ", "_").replace("-", "_")
            if option in CHOICES[field]:
                return option
        raise ValueError("unknown category or status")
    if field.endswith(("_date", "_month")):
        result = business_date(value)
        if field.endswith("_month") and result.day != 1:
            raise ValueError("month must start on day one")
        return result
    if field in MONEY:
        result = decimal_value(value, 2, 16)
        if result < 0 or (field == "amount" and result == 0):
            raise ValueError("invalid monetary amount")
        return result
    if field in ("quantity", "target_value"):
        result = decimal_value(value, 3 if field == "quantity" else 4, 9 if field == "quantity" else 14)
        if field == "quantity" and result <= 0:
            raise ValueError("quantity must be positive")
        return result
    if not isinstance(value, str):
        raise ValueError("expected text")
    return value


def rounded(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def line_revenue(values):
    return rounded(values[6] * values[7]) - values[8]


def verify_row(tab, values):
    if tab in DOCUMENT_LINES and values[4] < values[3]:
        raise ValueError("due date precedes issue date")
    if tab == "settlements" and sum(value is not None for value in values[1:3]) != 1:
        raise ValueError("settlement must link to exactly one invoice or bill")
    if tab == "revenue_transactions":
        if not 0 <= line_revenue(values) < 10 ** 16:
            raise ValueError("invalid discount or net revenue")
        if rounded(values[6] * values[9]) >= 10 ** 16:
            raise ValueError("direct cost exceeds database precision")
    if tab == "financial_targets":
        kpi, unit, amount = values[4:]
        if kpi.endswith("MARGIN"):
            if unit != "PCT" or amount > 100:
                raise ValueError("margin target must be PCT and no greater than 100")
        elif unit != "INR" or rounded(amount) != amount or (kpi == "REVENUE" and amount < 0):
            raise ValueError("invalid INR target amount or target unit")


def validate_source(raw):
    accepted, observed, locations, rejects, unknown_keys = {}, {}, {}, [], set()
    for tab, fields in HEADERS.items():
        accepted[tab], observed[tab], locations[tab] = {}, set(), {}
        duplicates = set()
        for number, row in raw[tab]:
            padded = row + [None] * (len(fields) - len(row))
            try:
                key = tuple(normalize(tab, name, padded[OFFSETS[tab][name]]) for name in KEYS[tab])
            except ValueError as error:
                unknown_keys.add(tab)
                rejects.append(Rejection(tab, number, None, "INVALID_KEY", str(error), row))
                continue
            if key in observed[tab]:
                if key not in duplicates:
                    first, first_values = locations[tab][key]
                    rejects.append(Rejection(tab, first, key, "DUPLICATE_KEY", "Key occurs more than once", first_values))
                duplicates.add(key)
                accepted[tab].pop(key, None)
                rejects.append(Rejection(tab, number, key, "DUPLICATE_KEY", "Key occurs more than once", row))
                continue
            observed[tab].add(key)
            locations[tab][key] = (number, row)
            field = "row"
            try:
                if len(row) > len(fields):
                    raise ValueError("source has values beyond the declared columns")
                values = []
                for field, value in zip(fields, padded, strict=True):
                    values.append(normalize(tab, field, value))
                field = "row"
                verify_row(tab, values)
            except ValueError as error:
                rejects.append(Rejection(tab, number, key, "INVALID_ROW", f"{field}: {error}", row))
                continue
            accepted[tab][key] = tuple(values)
    return accepted, observed, locations, rejects, unknown_keys


def grouped_documents(state, tab):
    id_field = KEYS[tab][0]
    line_tab = DOCUMENT_LINES[tab]
    groups = defaultdict(list)
    for group_tab in (line_tab, "settlements"):
        for key, values in state[group_tab].items():
            document = lookup(group_tab, values, id_field)
            if document is not None:
                groups[(document,)].append((group_tab, key, values))
    return groups


def violations(state, previous):
    for tab, fields in HEADERS.items():
        references = {field: FOREIGN_TABLES[field] for field in fields
                      if field in FOREIGN_TABLES and FOREIGN_TABLES[field] != tab}
        for key, values in state[tab].items():
            for field, target in references.items():
                ref = lookup(tab, values, field)
                if ref is not None and (ref,) not in state[target]:
                    yield [(tab, key), (target, (ref,))], f"Unknown {field} reference"

    scopes = {}
    for key, values in state["financial_targets"].items():
        scope = values[1:5]
        if scope in scopes:
            yield [("financial_targets", key), ("financial_targets", scopes[scope])], "Duplicate target scope"
        scopes[scope] = key

    for tab in DOCUMENT_LINES:
        groups = grouped_documents(state, tab)
        old_groups = grouped_documents(previous, tab)
        for key, header in state[tab].items():
            rows = groups.get(key, [])
            lines = [row for related_tab, _, row in rows if related_tab == DOCUMENT_LINES[tab] and row[-1] == "POSTED"]
            settlements = [row for related_tab, _, row in rows if related_tab == "settlements" and row[-1] == "POSTED"]
            if header[-1] == "VOID":
                valid = not lines and not settlements
            else:
                amounts = (line_revenue(row) if tab == "accounts_receivable" else row[6] for row in lines)
                valid = (bool(lines) and sum(amounts) == header[5] and sum(row[4] for row in settlements) <= header[5]
                         and all(row[3] >= header[3] for row in settlements))
            if not valid or any(row[2] != header[2] for related_tab, _, row in rows if related_tab != "settlements"):
                related = (*rows, *old_groups.get(key, []))
                yield [(tab, key), *((related_tab, row_key) for related_tab, row_key, _ in related)], (
                    "Document branch, posted line totals, settlement dates or outstanding balance failed validation"
                )
