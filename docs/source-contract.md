# Asterfield Business Services source contract

All records describe a simulated company. Use a private Google Sheets workbook named **Asterfield Business Services — Simulated Finance Source**. The row-one headers below are ordered, case-sensitive, and aligned with the PostgreSQL schema. The simulator and ETL will open the workbook by spreadsheet ID. The workbook owner retains sharing control.

## Workbook tabs and data dictionary

`*` marks a primary key or part of a composite key. `?` marks a nullable column. These markers are documentation only. Each other column is required. SQL-generated revenue and direct-cost amounts are calculated after extraction.

| Tab | One row represents | Columns in workbook order |
| --- | --- | --- |
| `branches` | Branch | `branch_id*`, `branch_name`, `city`, `region` |
| `departments` | Department | `department_id*`, `department_name` |
| `products_services` | Product or service | `product_id*`, `product_name`, `product_type`, `category` |
| `customers` | Customer | `customer_id*`, `customer_name`, `segment` |
| `accounts_receivable` | Customer invoice header | `invoice_id*`, `customer_id`, `branch_id`, `issue_date`, `due_date`, `original_amount`, `status` |
| `accounts_payable` | Supplier bill header | `bill_id*`, `vendor_name`, `branch_id`, `issue_date`, `due_date`, `original_amount`, `status` |
| `revenue_transactions` | Recognized invoice line | `revenue_line_id*`, `invoice_id`, `branch_id`, `department_id`, `product_id`, `posting_date`, `quantity`, `unit_price`, `discount_amount`, `direct_unit_cost`, `status` |
| `operating_expenses` | Posted bill expense line | `expense_line_id*`, `bill_id`, `branch_id`, `department_id`, `expense_category`, `posting_date`, `expense_amount`, `status` |
| `monthly_budgets` | Planned amount per month, branch, department, and measure | `budget_month*`, `branch_id*`, `department_id*`, `measure*`, `budget_amount` |
| `financial_targets` | Target per month, scope, and KPI | `target_id*`, `target_month`, `branch_id?`, `department_id?`, `kpi`, `target_unit`, `target_value` |
| `settlements` | Dated invoice receipt or supplier payment | `settlement_id*`, `invoice_id?`, `bill_id?`, `settlement_date`, `amount`, `status` |

| Fields | Format and meaning |
| --- | --- |
| IDs | Plain text, immutable, with a prefix and digits. `BR`, `DEP`, `PRD`, `CUS`, `INV`, `BILL`, `REV`, `EXP`, `TGT`, and `SET` identify their record types. References use the full ID. |
| Names, city, region, customer segment, product category | Non-empty text after trimming. Use simulated customer and supplier names. Apply a controlled mapping during data cleaning if a category has known spelling variants. |
| Issue, due, posting and settlement dates | ISO `YYYY-MM-DD` business dates. `issue_date` is the document date. `posting_date` is the recognition date and drives profit and loss reporting. `due_date` drives overdue aging. `settlement_date` is the effective cash date. |
| `budget_month`, `target_month` | ISO date for the first day of the period. |
| `quantity` | Positive number with up to three decimal places, in units. |
| Money fields | INR decimal values with up to two decimal places. Enter without symbols or grouping separators. `discount_amount` is the discount for the whole line. `direct_unit_cost` is the cost for one unit. `original_amount` is the document total before settlements. `amount` is the positive cash amount per settlement. |
| `target_value` and `target_unit` | `INR` with up to two decimal places or `PCT` with up to four decimal places. `30` denotes 30%. |
| `product_type`, `expense_category`, `measure`, `kpi`, `status` | Use the controlled values listed below. |

| Field | Allowed values |
| --- | --- |
| `product_type` | `GOODS`, `SERVICE` |
| `expense_category` | `RENT`, `PAYROLL`, `UTILITIES`, `MARKETING`, `TRAVEL`, `SOFTWARE`, `ADMIN` |
| `measure` | `REVENUE`, `DIRECT_COST`, `OPERATING_EXPENSE` |
| Target `kpi` | `REVENUE` and `OPERATING_PROFIT` in `INR`. `GROSS_MARGIN` and `OPERATING_MARGIN` in `PCT`. |
| `status` | `POSTED`, `VOID` |

## Source validation and publishing rules

- Configure date and ID fields as plain text. Use literal values in data tabs. Freeze and protect the header row and add workbook validation for controlled values. The ETL will validate types and precision before loading so malformed inputs cannot be rounded silently. An entirely empty row can be skipped. A partially populated row enters validation.
- The invoice or bill and its lines must agree on branch. Customer attribution comes from the invoice header. One settlement references exactly one invoice or bill. Its date must be on or after the document issue date. Cumulative posted settlements may not exceed the original amount.
- Posted header totals must equal the sum of their posted line net amounts. A zero-value posted document still needs at least one posted line. Voided documents must have no active lines or settlements. Reconcile edits and voids as document groups before publishing. Database constraints cover row values and references. Cross-row sums, document status checks, and settlement chronology will run during ETL validation.
- Use a single currency and exclude taxes from the simulation. Revenue per line equals rounded quantity times unit price less the line discount. Direct cost equals rounded quantity times direct unit cost. Supplier bills describe operating expenses in this dataset. Cash settlement only changes outstanding balances.
- A target with both scope fields blank applies to the company. A filled branch or department narrows scope, and both filled applies to their intersection. Use the same scope when calculating the actual. The budget has a composite key, so a corrected amount updates its existing row.
- Use `VOID` for financial corrections that cancel a posted record. Treat physical disappearance as a deletion candidate only after complete scans. A malformed row with a usable ID counts as present. Block deletion for missing tabs, changed headers, incomplete extraction, or an unexpected volume of disappearing records. Preserve history in pipeline audit records and apply approved removals in dependency order. Historical aging uses the current accepted dataset as of a business date. Exact reconstruction of a prior workbook version would require change history for every edit.
- During seeding, use `50,000` invoice lines and `25,000` expense lines as the target mix. Include branches with different sales and margin profiles, seasonal demand, planned-versus-actual deviations and on-time, partial and late settlement patterns. Use a seed and a configurable end month for reproducible generation across 24 complete calendar months.

## Google Sheets setup at the next approval gate

1. In Google Drive, create the private workbook in the account that will own it. Set the locale to India, the time zone to Kolkata, and the tab headers to the table above. During the source setup phase we can generate the tab definitions in bulk once access is authorized.
2. In the Google Cloud console, select or create a project. Go to **APIs & Services → Library** and enable **Google Sheets API**. Use the spreadsheet ID from the workbook URL and a Sheets-only scope for direct access.
3. Go to **IAM & Admin → Service Accounts** and provision the two source identities. Share the workbook with the ETL account as Viewer and the simulator account as Editor. Configure GitHub Actions authentication during setup. If federation is unavailable and the account permits keys, put each key in the appropriate secret store. Keep keys and raw credentials out of chat, Sheets, and Git. [gspread authentication](https://docs.gspread.org/en/v6.2.1/oauth2.html)
