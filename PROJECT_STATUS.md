# Finance project status

The design and source contract are approved. The simulator passed the private Google Sheets smoke test and awaits the workbook for the 24-month seed.

## Completed

- Documented the eleven workbook tabs, field types, relationships, controlled values and source validation rules.
- Added the detailed ER diagram, executable PostgreSQL migration, deterministic 26-row fixture and SQL verification checks.
- Verified all 11 tables and 26 fixture rows in a temporary PGlite instance running PostgreSQL 19. The tests verified January profit and loss totals, February aging totals, and rejection of five invalid writes. Hosted Supabase verification is pending.
- Implemented the seeded historical and daily simulator, workbook setup, replay-safe append batches and manual and scheduled GitHub Actions configuration.
- Passed four local simulator tests. An October dry run generated 394 source rows, including 30 revenue and 15 expense lines. Loaded all 394 generated rows into temporary PostgreSQL and verified that invoice and bill totals matched their lines.
- Created the eleven source tabs and the simulation ledger in a private Google Sheet. Read back all 394 sample rows and matched their cell values to the seed. A repeated seed wrote zero batches and left four unique ledger entries.

## Pending

- The full-history Google workbook, hosted database and two-year source load are pending. The schedule is disabled until configured in GitHub.
- ETL, business analysis, dashboard, reporting, tests at full volume and deployment follow in their respective phases.

## Next step

Set up the separate private full-history workbook and share it with the existing simulator service account. Point the local configuration to that workbook before seeding the full historical volume. [Setup steps](docs/simulator-setup.md)
