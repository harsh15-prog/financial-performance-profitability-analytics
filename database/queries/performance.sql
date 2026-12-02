WITH selected AS (
    SELECT CASE WHEN posting_date >= %(start)s THEN 'Selected' ELSE 'Previous' END AS period,
           revenue, direct_cost, operating_expense
    FROM analytics.pnl_entries
    WHERE posting_date BETWEEN %(previous_start)s AND %(end)s
      AND (%(branch)s = '' OR branch_id = %(branch)s)
      AND (%(department)s = '' OR department_id = %(department)s)
)
SELECT period, SUM(revenue) AS revenue, SUM(direct_cost) AS direct_cost,
       SUM(operating_expense) AS operating_expense,
       SUM(direct_cost + operating_expense) AS total_expenses,
       SUM(revenue - direct_cost) AS gross_profit,
       SUM(revenue - direct_cost - operating_expense) AS operating_profit,
       ROUND(100 * SUM(revenue - direct_cost) / NULLIF(SUM(revenue), 0), 2) AS gross_margin,
       ROUND(100 * SUM(revenue - direct_cost - operating_expense) / NULLIF(SUM(revenue), 0), 2) AS operating_margin
FROM selected
GROUP BY period;
