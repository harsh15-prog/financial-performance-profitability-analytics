WITH months AS (
    SELECT generate_series(
        date_trunc('month', %(start)s::date) - INTERVAL '1 year',
        date_trunc('month', %(end)s::date),
        INTERVAL '1 month'
    )::date AS month
), monthly AS (
    SELECT date_trunc('month', posting_date)::date AS month,
           SUM(revenue) AS revenue, SUM(direct_cost) AS direct_cost,
           SUM(operating_expense) AS operating_expense,
           SUM(revenue) FILTER (WHERE posting_date BETWEEN %(start)s AND %(end)s) AS selected_revenue,
           SUM(direct_cost) FILTER (WHERE posting_date BETWEEN %(start)s AND %(end)s) AS selected_cost,
           SUM(operating_expense) FILTER (WHERE posting_date BETWEEN %(start)s AND %(end)s) AS selected_expense
    FROM analytics.pnl_entries
    WHERE posting_date >= date_trunc('month', %(start)s::date) - INTERVAL '1 year'
      AND posting_date < date_trunc('month', %(end)s::date) + INTERVAL '1 month'
      AND (%(branch)s = '' OR branch_id = %(branch)s)
      AND (%(department)s = '' OR department_id = %(department)s)
    GROUP BY 1
), trend AS (
    SELECT months.month,
           monthly.revenue, monthly.selected_revenue, monthly.selected_cost, monthly.selected_expense,
           LAG(monthly.revenue) OVER (ORDER BY months.month) AS prior_month,
           LAG(monthly.revenue, 12) OVER (ORDER BY months.month) AS prior_year
    FROM months LEFT JOIN monthly USING (month)
)
SELECT month, selected_revenue AS revenue, selected_cost AS direct_cost,
       selected_expense AS operating_expense,
       selected_revenue - selected_cost - selected_expense AS operating_profit,
       CASE WHEN month >= %(start)s AND month + INTERVAL '1 month' <= %(end)s::date + 1
            THEN ROUND(100 * (revenue - prior_month) / NULLIF(prior_month, 0), 2) END AS mom_growth,
       CASE WHEN month >= %(start)s AND month + INTERVAL '1 month' <= %(end)s::date + 1
            THEN ROUND(100 * (revenue - prior_year) / NULLIF(prior_year, 0), 2) END AS yoy_growth
FROM trend
WHERE month >= date_trunc('month', %(start)s::date)
ORDER BY month;
