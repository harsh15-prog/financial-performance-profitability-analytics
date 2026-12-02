WITH bounds AS (
    SELECT CASE WHEN EXTRACT(DAY FROM %(start)s::date) = 1
                THEN date_trunc('month', %(start)s::date)
                ELSE date_trunc('month', %(start)s::date) + INTERVAL '1 month' END AS first_month,
           date_trunc('month', %(end)s::date + 1) AS first_excluded_month
), actuals AS (
    SELECT date_trunc('month', posting_date)::date AS month, branch_id, department_id,
           SUM(revenue) AS revenue, SUM(direct_cost) AS direct_cost,
           SUM(operating_expense) AS operating_expense
    FROM analytics.pnl_entries, bounds
    WHERE posting_date >= first_month AND posting_date < first_excluded_month
      AND (%(branch)s = '' OR branch_id = %(branch)s)
      AND (%(department)s = '' OR department_id = %(department)s)
    GROUP BY 1, 2, 3
), measures AS (
    SELECT month, branch_id, department_id, metric.measure, metric.amount AS actual
    FROM actuals
    CROSS JOIN LATERAL (VALUES
        ('REVENUE', actuals.revenue),
        ('DIRECT_COST', actuals.direct_cost),
        ('OPERATING_EXPENSE', actuals.operating_expense)
    ) AS metric(measure, amount)
), budgets AS (
    SELECT budget_month AS month, branch_id, department_id, measure, budget_amount AS budget
    FROM finance.monthly_budgets, bounds
    WHERE budget_month >= first_month AND budget_month < first_excluded_month
      AND (%(branch)s = '' OR branch_id = %(branch)s)
      AND (%(department)s = '' OR department_id = %(department)s)
)
SELECT month, measure, b.branch_name AS branch, d.department_name AS department,
       COALESCE(actual, 0) AS actual, budget,
       CASE WHEN measure = 'REVENUE' THEN COALESCE(actual, 0) - budget
            ELSE budget - COALESCE(actual, 0) END AS favorable_variance
FROM budgets FULL JOIN measures USING (month, branch_id, department_id, measure)
JOIN finance.branches AS b USING (branch_id)
JOIN finance.departments AS d USING (department_id)
ORDER BY month, measure, branch, department;
