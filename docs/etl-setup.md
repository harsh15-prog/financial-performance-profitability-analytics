# Finance ETL and reconciliation

The pipeline reads the private finance workbook using the Sheets read-only scope and publishes accepted changes to PostgreSQL. Google Sheets is read in full on each run because edits and deletions can occur anywhere in the workbook. Publication is incremental. Source values are normalized and compared with the last published values so equivalent types and unchanged rows generate no finance-table writes.

## Run flow

1. Acquire a session-level lock and start a run record. A single PostgreSQL database is bound to one workbook after the first successful publication.
2. Check the required tab names and exact headers, then read bounded ranges. A read failure or a change to worksheet dimensions aborts the scan. Rows with formulas, invalid keys, unsupported values or duplicate keys are rejected. Blank optional target scope and settlement reference cells are accepted.
3. Normalize business dates, INR amounts, identifiers and controlled values. Validate foreign keys and document branches, posted invoice and bill totals, payment dates, cumulative settlements and target scope uniqueness.
4. Build a proposed state from the new values and the last accepted records. Keep the prior accepted values when rejecting an edit. If a document group becomes inconsistent, reject the changes causing the failure and retain the prior consistent group. A first-time invalid record stays unpublished.
5. A missing published key must be absent from two complete successful scans to qualify for removal. A tab with malformed keys or more than the larger of one row and 5% of its published keys missing is protected from deletion. Related facts can also prevent removal. Use explicit `VOID` statuses for ordinary cancellations.
6. Apply PostgreSQL changes, publish row rejections and update the success timestamp in one transaction. A failed load rolls back the finance changes and the success timestamp stays on the preceding publication. If a connection disappears abruptly, the next locked run records the abandoned run as interrupted.

Google Sheets does not provide a transactionally consistent snapshot across the paged reads. Schedule loads when the workbook is idle and avoid manual edits during extraction. The two-scan policy and cross-row checks reduce the risk of treating a partial or inconsistent view as a deletion.

## Configure the hosted database

1. Create a dedicated Free project in Supabase for finance. In **Connect → Session pooler**, copy the PostgreSQL connection string. Add its database password locally and include `sslmode=require` (use certificate verification where configured). Session pooling is required for a stable advisory lock. [Supabase database connection options](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. In the new project's SQL Editor, run [001_finance.sql](../database/schemas/001_finance.sql) and then [002_pipeline.sql](../database/schemas/002_pipeline.sql). Use a separate fresh database for integration tests. In a deployed setup, use a dedicated ETL database role with `CONNECT` on the database, `USAGE` on the `finance` and `pipeline` schemas, table read/write permissions, and usage on the audit sequences. Apply migrations with a database administrator role.
3. In your local `.env`, place the connection value under `FINANCE_DATABASE_URL`. Keep `FINANCE_SHEET_ID` pointing to the verified 24-month source. Configure a Google service account shared as **Viewer** on the workbook and put the absolute path to its local credential file in `FINANCE_ETL_GOOGLE_CREDENTIALS`. An existing ADC configuration also works, with a Sheets read-only token requested by this pipeline. Store passwords and JSON files outside Git and chat.

## Run locally and schedule

```powershell
python -m pip install -r requirements.txt
python -m pipelines.finance --preflight
python -m pipelines.finance
```

`--preflight` validates a full source snapshot from a clean baseline without reaching PostgreSQL. It exits with status 2 if the source contains validation rejects. The regular command records the run, publishes valid changes and prints per-table counts for source rows, inserts, updates, deletes, and published rows.

For GitHub Actions, add `FINANCE_SHEET_ID`, `FINANCE_DATABASE_URL` and `FINANCE_ETL_CREDENTIALS_JSON` as repository secrets. The manual workflow is **Refresh finance analytics database**. Enable its proposed 07:37 Kolkata schedule with `FINANCE_ETL_ENABLED=true`. It shares a concurrency group with the simulator workflow. Verify a manual run before enabling the schedule.

## Inspect run status in PostgreSQL

```sql
SELECT run_id, finished_at, detail FROM pipeline.latest_success;

SELECT run_id, status, started_at, finished_at, detail
FROM pipeline.runs
ORDER BY run_id DESC
LIMIT 10;

SELECT worksheet, code, count(*) AS errors
FROM pipeline.rejections
WHERE run_id = (SELECT run_id FROM pipeline.latest_success)
GROUP BY worksheet, code
ORDER BY worksheet, code;
```

`pipeline.rejections` stores the worksheet, row number, record key, reason, and raw values where available. Restrict access to this data to ETL operators. A successful run with nonzero validation errors means that eligible changes were published and rejected records were held back.

The test suite accepts `FINANCE_TEST_DATABASE_URL` for an empty, disposable PostgreSQL database to exercise migrations, publication, replay, and rollback. The integration test creates both schemas and exits if either schema already exists.
