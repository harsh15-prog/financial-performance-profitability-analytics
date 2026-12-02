WITH paid AS (
    SELECT COALESCE(invoice_id, bill_id) AS document_id, SUM(amount) AS amount
    FROM finance.settlements
    WHERE status = 'POSTED' AND settlement_date <= %(end)s
    GROUP BY 1
), balance AS (
    SELECT x.kind, x.document_id, b.branch_name AS branch, x.issue_date, x.due_date,
           %(end)s::date - x.due_date AS days_overdue,
           x.original_amount - COALESCE(paid.amount, 0) AS outstanding
    FROM analytics.open_documents AS x
    JOIN finance.branches AS b USING (branch_id)
    LEFT JOIN paid USING (document_id)
    WHERE x.issue_date <= %(end)s AND (%(branch)s = '' OR x.branch_id = %(branch)s)
)
SELECT *, CASE WHEN days_overdue <= 0 THEN 'Current'
               WHEN days_overdue <= 30 THEN '1–30 days'
               WHEN days_overdue <= 60 THEN '31–60 days'
               WHEN days_overdue <= 90 THEN '61–90 days'
               ELSE '91+ days' END AS aging_bucket
FROM balance
WHERE outstanding > 0
ORDER BY kind, days_overdue DESC, document_id;
