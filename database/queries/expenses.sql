WITH breakdown AS (
    SELECT COALESCE(expense_category, 'DIRECT_COST') AS category,
           SUM(direct_cost + operating_expense) AS expense
    FROM analytics.pnl_entries
    WHERE posting_date BETWEEN %(start)s AND %(end)s
      AND (%(branch)s = '' OR branch_id = %(branch)s)
      AND (%(department)s = '' OR department_id = %(department)s)
    GROUP BY 1
)
SELECT category, expense,
       ROUND(100 * expense / NULLIF(SUM(expense) OVER (), 0), 2) AS contribution
FROM breakdown ORDER BY expense DESC;
