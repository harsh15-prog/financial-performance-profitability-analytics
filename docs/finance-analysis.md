# Finance analysis and KPI definitions

The dashboard uses the committed PostgreSQL finance tables. Revenue and costs follow posted dates. Receivables and payables follow issue, due and settlement dates. All amounts are simulated INR and exclude tax. The original data covers November 2024 through October 2026.

| KPI | Definition |
| --- | --- |
| Net revenue | Sum of posted invoice lines after discounts. Each line is quantity × unit price, rounded to cents, less its line discount. |
| Direct costs | Sum of posted quantities × direct unit cost, rounded per line. |
| Operating expenses | Sum of posted expense lines for supplier bills. These exclude direct costs from the revenue lines. |
| Total expenses | Direct costs plus operating expenses. |
| Gross profit and margin | Net revenue less direct costs. Divide gross profit by net revenue for the margin. |
| Operating profit and margin | Gross profit less operating expenses. Divide operating profit by net revenue for the margin. |
| Selected-period change | Compare the selected dates with the immediately preceding period of the same number of days. Margin changes use percentage points. |
| Month-over-month and year-over-year revenue growth | Calculate percentage change versus the preceding month or same month in the preceding year. Use complete calendar months and leave unavailable or zero-base comparisons blank. |
| Expense and customer contribution | Divide a category's expense or a customer's revenue by the corresponding filtered total. |
| Favorable budget variance | Actual minus budget for revenue, and budget minus actual for costs. Compare complete months at month, branch, department, and measure grain. Missing budgets stay blank. |
| Financial target | Compare the actual KPI with its published target for the same period, metric and scope. |
| Branch and department profitability | Use the posted line's branch and department. Aggregate revenue and costs before calculating margins. |
| Receivable and payable aging | Subtract posted settlements through the selected date from each posted document's original amount. Classify positive balances as current or overdue by days past due. The branch filter applies to whole documents. |

## Findings from the two-year seed

- **₹69.57 crore in net revenue** and **₹11.35 crore in operating profit** produced an operating margin of **16.31%**. Direct costs plus operating expenses totaled ₹58.23 crore. The dashboard totals reconciled to the posted PostgreSQL lines.
- **Mumbai led operating profit at ₹4.04 crore**, closely followed by Bengaluru at ₹3.94 crore. Delhi contributed ₹0.76 crore. Review branch sales mix and operating costs before interpreting the difference as efficiency.
- **October 2026 revenue rose 11.57% from September and fell 8.99% from October 2025.** October 2025 was the strongest revenue month at ₹3.79 crore. Use both comparisons when reviewing a strong month within a seasonal period.
- **₹7.40 crore of ₹10.19 crore in open receivables was overdue** on 31 October 2026. The aging page helps prioritize collections by branch, balance and delinquency.

The simulator intentionally includes seasonal demand. The two-year history has two annual cycles, which supports descriptive comparison. A forecast would need a separate validation decision.
