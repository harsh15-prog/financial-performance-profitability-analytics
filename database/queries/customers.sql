WITH customer_revenue AS (
    SELECT COALESCE(p.customer_id, '') AS customer_id, SUM(p.revenue) AS revenue
    FROM analytics.pnl_entries AS p
    WHERE p.posting_date BETWEEN %(start)s AND %(end)s
      AND p.customer_id IS NOT NULL
      AND (%(branch)s = '' OR p.branch_id = %(branch)s)
      AND (%(department)s = '' OR p.department_id = %(department)s)
    GROUP BY 1
)
SELECT c.customer_id, c.customer_name, c.segment, r.revenue,
       ROUND(100 * r.revenue / NULLIF(SUM(r.revenue) OVER (), 0), 2) AS contribution
FROM customer_revenue AS r
JOIN finance.customers AS c USING (customer_id)
ORDER BY r.revenue DESC, c.customer_id;
