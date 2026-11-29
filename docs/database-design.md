# Finance database design

The relational schema models eleven source tables in the `finance` namespace. The receivable and payable tables serve as document headers, line tables drive the income statement, and settlements drive outstanding balances. Each of these has a different level of detail. Summarize lines and settlements separately before joining to a header to avoid counting the same invoice or bill multiple times.

```mermaid
erDiagram
    BRANCHES ||--o{ ACCOUNTS_RECEIVABLE : issues
    BRANCHES ||--o{ ACCOUNTS_PAYABLE : records
    CUSTOMERS ||--o{ ACCOUNTS_RECEIVABLE : billed
    ACCOUNTS_RECEIVABLE ||--o{ REVENUE_TRANSACTIONS : contains
    ACCOUNTS_PAYABLE ||--o{ OPERATING_EXPENSES : contains
    ACCOUNTS_RECEIVABLE o|--o{ SETTLEMENTS : receives
    ACCOUNTS_PAYABLE o|--o{ SETTLEMENTS : pays
    PRODUCTS_SERVICES ||--o{ REVENUE_TRANSACTIONS : sold_as
    DEPARTMENTS ||--o{ REVENUE_TRANSACTIONS : earns
    DEPARTMENTS ||--o{ OPERATING_EXPENSES : incurs
    BRANCHES ||--o{ MONTHLY_BUDGETS : plans
    DEPARTMENTS ||--o{ MONTHLY_BUDGETS : plans
    BRANCHES o|--o{ FINANCIAL_TARGETS : scopes
    DEPARTMENTS o|--o{ FINANCIAL_TARGETS : scopes
```

- A settlement references exactly one of the two document types. Revenue and expense lines also carry the branch for analytical grouping. A combined foreign key verifies it matches the document branch.
- Primary keys identify the same source row across updates. Constraints validate dates, amounts, controlled values and uniqueness, including targets whose scope has empty fields. SQL computes net revenue and direct cost from the submitted line inputs. Indexes support date filtering, lookups by document and effective-date settlement queries.
- The `pipeline` schema holds run records, rejection details, pending deletion checks and the latest successful publish marker. Validation stages source data in memory and compares normalized rows with the committed finance state. Reporting queries can use the committed finance data and the last successful publish marker. [ETL publication rules](etl-setup.md)

## Review fixture

Run the migration and fixture on a fresh PostgreSQL 15 or newer development database. The fixture contains 26 simulated rows covering two branches, two departments, a multi-line invoice and bill, a partial receipt, an already-paid bill, and a payment after the aging date.

| January 2025 check | Amount |
| --- | ---: |
| Net revenue | ₹2,300.00 |
| Direct cost | ₹950.00 |
| Gross profit | ₹1,350.00 |
| Operating expense | ₹550.00 |
| Operating profit | ₹800.00 |
| Gross margin | 58.70% |
| Operating margin | 34.78% |
| Pune equipment revenue above its budget | ₹50.00 |
| Pune equipment operating expense below its budget | ₹25.00 |

On 15 February 2025, open receivables total ₹1,800.00, of which ₹1,000.00 is overdue. Open payables are ₹250.00, all overdue. The 20 February receipt does not affect this snapshot.

```powershell
psql $env:DATABASE_URL -v ON_ERROR_STOP=1 -f database/schemas/001_finance.sql
psql $env:DATABASE_URL -v ON_ERROR_STOP=1 -f database/fixtures/january_demo.sql
psql $env:DATABASE_URL -v ON_ERROR_STOP=1 -f tests/verify_schema.sql
```
