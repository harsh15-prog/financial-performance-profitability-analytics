BEGIN;

CREATE SCHEMA analytics;

CREATE VIEW analytics.pnl_entries AS
SELECT r.posting_date, r.branch_id, r.department_id, i.customer_id,
       NULL::text AS expense_category, r.net_revenue::numeric AS revenue,
       r.direct_cost::numeric AS direct_cost, 0::numeric AS operating_expense
FROM finance.revenue_transactions AS r
JOIN finance.accounts_receivable AS i USING (invoice_id)
WHERE r.status = 'POSTED' AND i.status = 'POSTED'
UNION ALL
SELECT e.posting_date, e.branch_id, e.department_id, NULL::text,
       e.expense_category, 0::numeric, 0::numeric, e.expense_amount::numeric
FROM finance.operating_expenses AS e
JOIN finance.accounts_payable AS b USING (bill_id)
WHERE e.status = 'POSTED' AND b.status = 'POSTED';

CREATE VIEW analytics.open_documents AS
SELECT invoice_id AS document_id, 'Receivables'::text AS kind, branch_id,
       issue_date, due_date, original_amount
FROM finance.accounts_receivable WHERE status = 'POSTED'
UNION ALL
SELECT bill_id, 'Payables'::text, branch_id, issue_date, due_date, original_amount
FROM finance.accounts_payable WHERE status = 'POSTED';

CREATE VIEW analytics.latest_rejection_counts AS
SELECT worksheet, code, count(*) AS validation_errors
FROM pipeline.rejections
WHERE run_id = (SELECT run_id FROM pipeline.latest_success)
GROUP BY worksheet, code;

COMMIT;
