"""Ordered definitions of the finance source tabs."""

TITLE = "Asterfield Business Services — Simulated Finance Source"
LEDGER = "_simulation_batches"
EXPENSE_CATEGORIES = ("RENT", "PAYROLL", "UTILITIES", "MARKETING", "TRAVEL", "SOFTWARE", "ADMIN")

HEADERS = {
    "branches": ("branch_id", "branch_name", "city", "region"),
    "departments": ("department_id", "department_name"),
    "products_services": ("product_id", "product_name", "product_type", "category"),
    "customers": ("customer_id", "customer_name", "segment"),
    "accounts_receivable": ("invoice_id", "customer_id", "branch_id", "issue_date", "due_date", "original_amount", "status"),
    "accounts_payable": ("bill_id", "vendor_name", "branch_id", "issue_date", "due_date", "original_amount", "status"),
    "revenue_transactions": (
        "revenue_line_id", "invoice_id", "branch_id", "department_id", "product_id", "posting_date",
        "quantity", "unit_price", "discount_amount", "direct_unit_cost", "status",
    ),
    "operating_expenses": (
        "expense_line_id", "bill_id", "branch_id", "department_id", "expense_category",
        "posting_date", "expense_amount", "status",
    ),
    "monthly_budgets": ("budget_month", "branch_id", "department_id", "measure", "budget_amount"),
    "financial_targets": ("target_id", "target_month", "branch_id", "department_id", "kpi", "target_unit", "target_value"),
    "settlements": ("settlement_id", "invoice_id", "bill_id", "settlement_date", "amount", "status"),
}

WORKSHEET_HEADERS = {**HEADERS, LEDGER: ("batch_id", "sha256")}

CHOICES = {
    "expense_category": EXPENSE_CATEGORIES,
    "product_type": ("GOODS", "SERVICE"),
    "measure": ("REVENUE", "DIRECT_COST", "OPERATING_EXPENSE"),
    "kpi": ("REVENUE", "OPERATING_PROFIT", "GROSS_MARGIN", "OPERATING_MARGIN"),
    "target_unit": ("INR", "PCT"),
    "status": ("POSTED", "VOID"),
}
