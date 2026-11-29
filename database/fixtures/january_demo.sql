-- Simulated review fixture. Run once against an empty finance schema.
BEGIN;

INSERT INTO finance.branches (branch_id, branch_name, city, region) VALUES
    ('BR-01', 'Pune', 'Pune', 'West'),
    ('BR-02', 'Bengaluru', 'Bengaluru', 'South');

INSERT INTO finance.departments (department_id, department_name) VALUES
    ('DEP-01', 'Equipment'),
    ('DEP-02', 'Field Services');

INSERT INTO finance.products_services (product_id, product_name, product_type, category) VALUES
    ('PRD-01', 'Desktop Scanner', 'GOODS', 'Office Equipment'),
    ('PRD-02', 'Installation Visit', 'SERVICE', 'Support Services');

INSERT INTO finance.customers (customer_id, customer_name, segment) VALUES
    ('CUS-01', 'Demo Customer A', 'Small Business'),
    ('CUS-02', 'Demo Customer B', 'Mid-market');

INSERT INTO finance.accounts_receivable (invoice_id, customer_id, branch_id, issue_date, due_date, original_amount, status) VALUES
    ('INV-01', 'CUS-01', 'BR-01', '2025-01-06', '2025-01-31', 1500.00, 'POSTED'),
    ('INV-02', 'CUS-02', 'BR-02', '2025-01-28', '2025-02-28', 800.00, 'POSTED');

INSERT INTO finance.accounts_payable (bill_id, vendor_name, branch_id, issue_date, due_date, original_amount, status) VALUES
    ('BILL-01', 'Demo Supplier A', 'BR-01', '2025-01-07', '2025-02-01', 300.00, 'POSTED'),
    ('BILL-02', 'Demo Supplier B', 'BR-02', '2025-01-20', '2025-02-10', 250.00, 'POSTED');

INSERT INTO finance.revenue_transactions (revenue_line_id, invoice_id, branch_id, department_id, product_id, posting_date, quantity, unit_price, discount_amount, direct_unit_cost, status) VALUES
    ('REV-01', 'INV-01', 'BR-01', 'DEP-01', 'PRD-01', '2025-01-06', 1, 1000.00, 100.00, 400.00, 'POSTED'),
    ('REV-02', 'INV-01', 'BR-01', 'DEP-02', 'PRD-02', '2025-01-06', 2, 300.00, 0.00, 100.00, 'POSTED'),
    ('REV-03', 'INV-02', 'BR-02', 'DEP-01', 'PRD-01', '2025-01-28', 1, 800.00, 0.00, 350.00, 'POSTED');

INSERT INTO finance.operating_expenses (expense_line_id, bill_id, branch_id, department_id, expense_category, posting_date, expense_amount, status) VALUES
    ('EXP-01', 'BILL-01', 'BR-01', 'DEP-01', 'RENT', '2025-01-07', 200.00, 'POSTED'),
    ('EXP-02', 'BILL-01', 'BR-01', 'DEP-02', 'UTILITIES', '2025-01-07', 100.00, 'POSTED'),
    ('EXP-03', 'BILL-02', 'BR-02', 'DEP-01', 'SOFTWARE', '2025-01-20', 250.00, 'POSTED');

INSERT INTO finance.monthly_budgets (budget_month, branch_id, department_id, measure, budget_amount) VALUES
    ('2025-01-01', 'BR-01', 'DEP-01', 'REVENUE', 850.00),
    ('2025-01-01', 'BR-01', 'DEP-01', 'DIRECT_COST', 390.00),
    ('2025-01-01', 'BR-01', 'DEP-01', 'OPERATING_EXPENSE', 225.00);

INSERT INTO finance.financial_targets (target_id, target_month, branch_id, department_id, kpi, target_unit, target_value) VALUES
    ('TGT-01', '2025-01-01', NULL, NULL, 'OPERATING_MARGIN', 'PCT', 30.00),
    ('TGT-02', '2025-01-01', 'BR-01', NULL, 'REVENUE', 'INR', 1450.00);

INSERT INTO finance.settlements (settlement_id, invoice_id, bill_id, settlement_date, amount, status) VALUES
    ('SET-01', 'INV-01', NULL, '2025-02-12', 500.00, 'POSTED'),
    ('SET-02', NULL, 'BILL-01', '2025-01-29', 300.00, 'POSTED'),
    ('SET-03', 'INV-02', NULL, '2025-02-20', 800.00, 'POSTED');

COMMIT;
