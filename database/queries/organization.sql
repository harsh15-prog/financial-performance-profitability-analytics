SELECT b.branch_name AS branch, d.department_name AS department,
       SUM(p.revenue) AS revenue, SUM(p.direct_cost) AS direct_cost,
       SUM(p.operating_expense) AS operating_expense,
       SUM(p.revenue - p.direct_cost - p.operating_expense) AS operating_profit,
       ROUND(100 * SUM(p.revenue - p.direct_cost - p.operating_expense) /
             NULLIF(SUM(p.revenue), 0), 2) AS operating_margin
FROM analytics.pnl_entries AS p
JOIN finance.branches AS b USING (branch_id)
JOIN finance.departments AS d USING (department_id)
WHERE posting_date BETWEEN %(start)s AND %(end)s
  AND (%(branch)s = '' OR p.branch_id = %(branch)s)
  AND (%(department)s = '' OR p.department_id = %(department)s)
GROUP BY b.branch_id, b.branch_name, d.department_id, d.department_name
ORDER BY operating_profit DESC, branch, department;
