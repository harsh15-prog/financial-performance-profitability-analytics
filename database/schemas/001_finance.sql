BEGIN;

CREATE SCHEMA finance;

CREATE DOMAIN finance.money_inr AS numeric(18, 2)
    CHECK (VALUE >= 0 AND VALUE <> 'NaN'::numeric);

CREATE DOMAIN finance.posting_status AS text
    CHECK (VALUE IN ('POSTED', 'VOID'));

CREATE TABLE finance.branches (
    branch_id text PRIMARY KEY CHECK (branch_id ~ '^BR-[0-9]+$'),
    branch_name text NOT NULL CHECK (btrim(branch_name) <> ''),
    city text NOT NULL CHECK (btrim(city) <> ''),
    region text NOT NULL CHECK (btrim(region) <> '')
);

CREATE TABLE finance.departments (
    department_id text PRIMARY KEY CHECK (department_id ~ '^DEP-[0-9]+$'),
    department_name text NOT NULL CHECK (btrim(department_name) <> '')
);

CREATE TABLE finance.products_services (
    product_id text PRIMARY KEY CHECK (product_id ~ '^PRD-[0-9]+$'),
    product_name text NOT NULL CHECK (btrim(product_name) <> ''),
    product_type text NOT NULL CHECK (product_type IN ('GOODS', 'SERVICE')),
    category text NOT NULL CHECK (btrim(category) <> '')
);

CREATE TABLE finance.customers (
    customer_id text PRIMARY KEY CHECK (customer_id ~ '^CUS-[0-9]+$'),
    customer_name text NOT NULL CHECK (btrim(customer_name) <> ''),
    segment text NOT NULL CHECK (btrim(segment) <> '')
);

CREATE TABLE finance.accounts_receivable (
    invoice_id text PRIMARY KEY CHECK (invoice_id ~ '^INV-[0-9]+$'),
    customer_id text NOT NULL REFERENCES finance.customers,
    branch_id text NOT NULL REFERENCES finance.branches,
    issue_date date NOT NULL,
    due_date date NOT NULL CHECK (due_date >= issue_date),
    original_amount finance.money_inr NOT NULL,
    status finance.posting_status NOT NULL,
    UNIQUE (invoice_id, branch_id)
);

CREATE TABLE finance.accounts_payable (
    bill_id text PRIMARY KEY CHECK (bill_id ~ '^BILL-[0-9]+$'),
    vendor_name text NOT NULL CHECK (btrim(vendor_name) <> ''),
    branch_id text NOT NULL REFERENCES finance.branches,
    issue_date date NOT NULL,
    due_date date NOT NULL CHECK (due_date >= issue_date),
    original_amount finance.money_inr NOT NULL,
    status finance.posting_status NOT NULL,
    UNIQUE (bill_id, branch_id)
);

CREATE TABLE finance.revenue_transactions (
    revenue_line_id text PRIMARY KEY CHECK (revenue_line_id ~ '^REV-[0-9]+$'),
    invoice_id text NOT NULL,
    branch_id text NOT NULL,
    department_id text NOT NULL REFERENCES finance.departments,
    product_id text NOT NULL REFERENCES finance.products_services,
    posting_date date NOT NULL,
    quantity numeric(12, 3) NOT NULL CHECK (quantity > 0 AND quantity <> 'NaN'::numeric),
    unit_price finance.money_inr NOT NULL,
    discount_amount finance.money_inr NOT NULL,
    direct_unit_cost finance.money_inr NOT NULL,
    status finance.posting_status NOT NULL,
    net_revenue finance.money_inr GENERATED ALWAYS AS (
        round(quantity * unit_price, 2) - discount_amount
    ) STORED,
    direct_cost finance.money_inr GENERATED ALWAYS AS (
        round(quantity * direct_unit_cost, 2)
    ) STORED,
    FOREIGN KEY (invoice_id, branch_id) REFERENCES finance.accounts_receivable (invoice_id, branch_id),
    CHECK (discount_amount <= round(quantity * unit_price, 2))
);

CREATE TABLE finance.operating_expenses (
    expense_line_id text PRIMARY KEY CHECK (expense_line_id ~ '^EXP-[0-9]+$'),
    bill_id text NOT NULL,
    branch_id text NOT NULL,
    department_id text NOT NULL REFERENCES finance.departments,
    expense_category text NOT NULL CHECK (expense_category IN (
        'RENT', 'PAYROLL', 'UTILITIES', 'MARKETING', 'TRAVEL', 'SOFTWARE', 'ADMIN'
    )),
    posting_date date NOT NULL,
    expense_amount finance.money_inr NOT NULL,
    status finance.posting_status NOT NULL,
    FOREIGN KEY (bill_id, branch_id) REFERENCES finance.accounts_payable (bill_id, branch_id)
);

CREATE TABLE finance.monthly_budgets (
    budget_month date NOT NULL CHECK (extract(day FROM budget_month) = 1),
    branch_id text NOT NULL REFERENCES finance.branches,
    department_id text NOT NULL REFERENCES finance.departments,
    measure text NOT NULL CHECK (measure IN ('REVENUE', 'DIRECT_COST', 'OPERATING_EXPENSE')),
    budget_amount finance.money_inr NOT NULL,
    PRIMARY KEY (budget_month, branch_id, department_id, measure)
);

CREATE TABLE finance.financial_targets (
    target_id text PRIMARY KEY CHECK (target_id ~ '^TGT-[0-9]+$'),
    target_month date NOT NULL CHECK (extract(day FROM target_month) = 1),
    branch_id text REFERENCES finance.branches,
    department_id text REFERENCES finance.departments,
    kpi text NOT NULL,
    target_unit text NOT NULL,
    target_value numeric(18, 4) NOT NULL CHECK (target_value <> 'NaN'::numeric),
    UNIQUE NULLS NOT DISTINCT (target_month, branch_id, department_id, kpi),
    CHECK (
        (kpi = 'REVENUE' AND target_unit = 'INR' AND target_value >= 0 AND target_value = round(target_value, 2))
        OR (kpi = 'OPERATING_PROFIT' AND target_unit = 'INR' AND target_value = round(target_value, 2))
        OR (kpi IN ('GROSS_MARGIN', 'OPERATING_MARGIN') AND target_unit = 'PCT' AND target_value <= 100)
    )
);

CREATE TABLE finance.settlements (
    settlement_id text PRIMARY KEY CHECK (settlement_id ~ '^SET-[0-9]+$'),
    invoice_id text REFERENCES finance.accounts_receivable,
    bill_id text REFERENCES finance.accounts_payable,
    settlement_date date NOT NULL,
    amount finance.money_inr NOT NULL CHECK (amount > 0),
    status finance.posting_status NOT NULL,
    CHECK ((invoice_id IS NULL) <> (bill_id IS NULL))
);

CREATE INDEX revenue_by_posting_date ON finance.revenue_transactions (posting_date, branch_id, department_id);
CREATE INDEX revenue_by_invoice ON finance.revenue_transactions (invoice_id, branch_id);
CREATE INDEX expenses_by_posting_date ON finance.operating_expenses (posting_date, branch_id, department_id);
CREATE INDEX expenses_by_bill ON finance.operating_expenses (bill_id, branch_id);
CREATE INDEX settlements_by_invoice ON finance.settlements (invoice_id, settlement_date) WHERE invoice_id IS NOT NULL;
CREATE INDEX settlements_by_bill ON finance.settlements (bill_id, settlement_date) WHERE bill_id IS NOT NULL;

COMMIT;
