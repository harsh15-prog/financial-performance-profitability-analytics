# Finance project status

The design and source contract are approved. The private Google Sheets source contains the verified 24-month historical seed. ETL development awaits the next phase approval.

## Completed

- Documented the eleven workbook tabs, field types, relationships, controlled values and source validation rules.
- Added the detailed ER diagram, executable PostgreSQL migration, deterministic 26-row fixture and SQL verification checks.
- Verified all 11 tables and 26 fixture rows in a temporary PGlite instance running PostgreSQL 19. The tests verified January profit and loss totals, February aging totals, and rejection of five invalid writes. Hosted Supabase verification is pending.
- Implemented the seeded historical and daily simulator, workbook setup, replay-safe append batches and manual and scheduled GitHub Actions configuration.
- Passed four local simulator tests. An October dry run generated 394 source rows, including 30 revenue and 15 expense lines. Loaded all 394 generated rows into temporary PostgreSQL and verified that invoice and bill totals matched their lines.
- Created the eleven source tabs and the simulation ledger in a private Google Sheet. Read back all 394 sample rows and matched their cell values to the seed. A repeated seed wrote zero batches and left four unique ledger entries.
- Loaded 50,000 revenue lines and 25,000 operating-expense lines from November 2024 through October 2026 into the separate full-history workbook. Read back every source row and matched all 179,834 rows across 11 tabs to the generated data. Verified 250 unique seed markers and zero new batches on a complete replay.
- Recovered from Google Sheets connection interruptions by reopening the workbook and resuming from its committed batch markers. The simulator CLI now retries temporary connection failures and rechecks those markers. Five local simulator tests passed.

## Pending

- The hosted database is pending. The schedule is disabled until configured in GitHub.
- ETL, business analysis, dashboard, reporting, tests at full volume and deployment follow in their respective phases.

## Next step

After approval, build the Project 1 ETL, including full source extraction, incremental writes, rejection logging and reconciliation. Use the verified full-history workbook as the source.
