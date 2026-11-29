-- Run after the January review fixture. All invalid-write probes roll back.
DO $$
DECLARE
    revenue numeric;
    cost numeric;
    expense numeric;
    receivables numeric;
    overdue_receivables numeric;
    payables numeric;
    overdue_payables numeric;
    aging_date constant date := DATE '2025-02-15';
BEGIN
    SELECT sum(net_revenue), sum(direct_cost) INTO revenue, cost
    FROM finance.revenue_transactions
    WHERE status = 'POSTED' AND posting_date >= DATE '2025-01-01' AND posting_date < DATE '2025-02-01';

    SELECT sum(expense_amount) INTO expense
    FROM finance.operating_expenses
    WHERE status = 'POSTED' AND posting_date >= DATE '2025-01-01' AND posting_date < DATE '2025-02-01';

    IF (revenue, cost, expense, revenue - cost - expense) IS DISTINCT FROM (2300.00, 950.00, 550.00, 800.00) THEN
        RAISE EXCEPTION 'Unexpected January totals: %, %, %', revenue, cost, expense;
    END IF;

    WITH collected AS (
        SELECT invoice_id, sum(amount) AS total
        FROM finance.settlements
        WHERE invoice_id IS NOT NULL AND status = 'POSTED' AND settlement_date <= aging_date
        GROUP BY invoice_id
    )
    SELECT sum(original_amount - coalesce(total, 0)),
           sum(original_amount - coalesce(total, 0)) FILTER (WHERE due_date < aging_date)
    INTO receivables, overdue_receivables
    FROM finance.accounts_receivable LEFT JOIN collected USING (invoice_id)
    WHERE status = 'POSTED' AND issue_date <= aging_date;

    WITH paid AS (
        SELECT bill_id, sum(amount) AS total
        FROM finance.settlements
        WHERE bill_id IS NOT NULL AND status = 'POSTED' AND settlement_date <= aging_date
        GROUP BY bill_id
    )
    SELECT sum(original_amount - coalesce(total, 0)),
           sum(original_amount - coalesce(total, 0)) FILTER (WHERE due_date < aging_date)
    INTO payables, overdue_payables
    FROM finance.accounts_payable LEFT JOIN paid USING (bill_id)
    WHERE status = 'POSTED' AND issue_date <= aging_date;

    IF (receivables, overdue_receivables, payables, overdue_payables)
        IS DISTINCT FROM (1800.00, 1000.00, 250.00, 250.00) THEN
        RAISE EXCEPTION 'Unexpected aging totals: %, %, %, %', receivables, overdue_receivables, payables, overdue_payables;
    END IF;

    BEGIN
        UPDATE finance.revenue_transactions SET branch_id = 'BR-02' WHERE revenue_line_id = 'REV-01';
        RAISE EXCEPTION 'Invoice and line branch mismatch was accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE finance.revenue_transactions SET discount_amount = 1001 WHERE revenue_line_id = 'REV-01';
        RAISE EXCEPTION 'Discount above line value was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        INSERT INTO finance.financial_targets VALUES ('TGT-99', '2025-01-01', NULL, NULL, 'OPERATING_MARGIN', 'PCT', 35);
        RAISE EXCEPTION 'Duplicate company target was accepted';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE finance.settlements SET bill_id = 'BILL-01' WHERE settlement_id = 'SET-01';
        RAISE EXCEPTION 'Settlement with two parent documents was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE finance.accounts_receivable SET due_date = '2025-01-05' WHERE invoice_id = 'INV-01';
        RAISE EXCEPTION 'Due date before issue date was accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;
END;
$$;
