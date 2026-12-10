# Finance project status

The private Google Sheets finance source feeds Supabase PostgreSQL. The public eight-page Streamlit dashboard displays simulated management data and offers Excel downloads. [Open the live dashboard](https://asterfield-finance-analytics.streamlit.app/)

## Completed

- Documented the eleven workbook tabs, field types, relationships, controlled values and source validation rules.
- Added the detailed ER diagram, executable PostgreSQL migration, deterministic 26-row fixture and SQL verification checks.
- Verified all 11 tables and 26 fixture rows in a temporary PGlite instance running PostgreSQL 19. The tests verified January profit and loss totals, February aging totals, and rejection of five invalid writes.
- Implemented the seeded historical and daily simulator, workbook setup, replay-safe append batches and manual and scheduled GitHub Actions configuration.
- Passed four local simulator tests. An October dry run generated 394 source rows, including 30 revenue and 15 expense lines. Loaded all 394 generated rows into temporary PostgreSQL and verified that invoice and bill totals matched their lines.
- Created the eleven source tabs and the simulation ledger in a private Google Sheet. Read back all 394 sample rows and matched their cell values to the seed. A repeated seed wrote zero batches and left four unique ledger entries.
- Loaded 50,000 revenue lines and 25,000 operating-expense lines from November 2024 through October 2026 into the separate full-history workbook. Read back every source row and matched all 179,834 rows across 11 tabs to the generated data. Verified 250 unique seed markers and zero new batches on a complete replay.
- Recovered from Google Sheets connection interruptions by reopening the workbook and resuming from its committed batch markers. The simulator CLI now retries temporary connection failures and rechecks those markers. Five local simulator tests passed.
- Verified the live Google Sheets to temporary PostgreSQL path with all 179,834 source rows. The first run inserted all rows with zero rejects, and replaying the same source snapshot produced zero finance inserts, updates or deletes. SQL confirmed 50,000 revenue lines and 25,000 expense lines and the latest-success marker.
- Passed 11 simulator and ETL tests with temporary PostgreSQL. Coverage includes duplicates, missing and invalid values, broken keys, mismatched document totals, two-scan deletion, connection failure, interrupted runs, publication rollback, and successful replay.
- Loaded the full Google Sheets dataset into persistent local preview storage. Applied the analytics views and checked KPI totals against source finance tables.
- Implemented the eight Streamlit pages, date and organization filters, refresh status, and Excel downloads. Exercised all pages and filters and verified the fully rendered browser chart, navigation and workbook download.
- Generated daily, weekly and monthly Excel snapshots. Verified their selected-period totals against SQL and checked all report tabs and the summary chart. [KPI definitions and findings](docs/finance-analysis.md)
- Prepared the GitHub release README and screenshot, managed database role grants, Streamlit deployment instructions and Excel report artifacts in the refresh workflow. Tested the migrations and access grants against a fresh local PostgreSQL runtime. [Release instructions](docs/release.md)

- Deployed the dashboard to Streamlit Community Cloud with a read-only Supabase database account. Verified the public executive KPIs and downloaded the monthly Excel report.
- Verified the [hosted ETL and Excel report build](https://github.com/harsh15-prog/financial-performance-profitability-analytics/actions/runs/48490343073) and the [hosted daily simulator](https://github.com/harsh15-prog/financial-performance-profitability-analytics/actions/runs/48490574460) by manual dispatch. Enabled their daily schedules. The first scheduled runs are pending.
