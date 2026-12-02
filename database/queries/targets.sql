WITH bounds AS (
    SELECT CASE WHEN EXTRACT(DAY FROM %(start)s::date) = 1
                THEN date_trunc('month', %(start)s::date)
                ELSE date_trunc('month', %(start)s::date) + INTERVAL '1 month' END AS first_month,
           date_trunc('month', %(end)s::date + 1) AS first_excluded_month
), entries AS (
    SELECT date_trunc('month', posting_date)::date AS month, branch_id, department_id,
           revenue, direct_cost, operating_expense
    FROM analytics.pnl_entries, bounds
    WHERE posting_date >= first_month AND posting_date < first_excluded_month
), actuals AS (
    SELECT month, branch_id, department_id,
           SUM(revenue) AS revenue,
           SUM(revenue - direct_cost - operating_expense) AS operating_profit,
           ROUND(100 * SUM(revenue - direct_cost) / NULLIF(SUM(revenue), 0), 4) AS gross_margin,
           ROUND(100 * SUM(revenue - direct_cost - operating_expense) / NULLIF(SUM(revenue), 0), 4) AS operating_margin
    FROM entries
    GROUP BY GROUPING SETS ((month, branch_id, department_id), (month, branch_id), (month, department_id), (month))
)
SELECT t.target_month AS month, COALESCE(b.branch_name, 'All branches') AS branch,
       COALESCE(d.department_name, 'All departments') AS department, t.kpi, t.target_unit AS unit,
       t.target_value AS target, CASE t.kpi WHEN 'REVENUE' THEN a.revenue
                                       WHEN 'OPERATING_PROFIT' THEN a.operating_profit
                                       WHEN 'GROSS_MARGIN' THEN a.gross_margin
                                       WHEN 'OPERATING_MARGIN' THEN a.operating_margin END AS actual
FROM finance.financial_targets AS t
LEFT JOIN actuals AS a
    ON a.month = t.target_month AND a.branch_id IS NOT DISTINCT FROM t.branch_id
    AND a.department_id IS NOT DISTINCT FROM t.department_id
LEFT JOIN finance.branches AS b ON b.branch_id = t.branch_id
LEFT JOIN finance.departments AS d ON d.department_id = t.department_id
CROSS JOIN bounds
WHERE t.target_month >= first_month AND t.target_month < first_excluded_month
  AND (%(branch)s = '' OR t.branch_id = %(branch)s)
  AND (%(department)s = '' OR t.department_id = %(department)s)
ORDER BY month DESC, branch, department, kpi;
