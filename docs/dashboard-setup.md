# Run the local finance dashboard

The application reads PostgreSQL using a read-only transaction. Google Sheets remains the source. Run the ETL to publish source edits, then the dashboard reads updated results on refresh or within its 60-second refresh interval while open.

## Connect and launch

Use a dedicated PostgreSQL database for the finance project and set `FINANCE_DATABASE_URL` in the project environment. For a dashboard-specific login, set `FINANCE_DASHBOARD_DATABASE_URL` to a read-only role with access to the analytics views, the finance branches, departments, customers, monthly budgets, financial targets and settlements, `pipeline.latest_success` and `pipeline.runs`. The rejection-count view lets the dashboard read aggregate diagnostics without accessing rejected source values. [ETL setup](etl-setup.md)

On a new database, apply these migrations once in order. On an existing finance database with the first two already installed, apply the analytics migration.

```powershell
psql $env:FINANCE_DATABASE_URL -v ON_ERROR_STOP=1 -f database/schemas/001_finance.sql
psql $env:FINANCE_DATABASE_URL -v ON_ERROR_STOP=1 -f database/schemas/002_pipeline.sql
psql $env:FINANCE_DATABASE_URL -v ON_ERROR_STOP=1 -f database/schemas/003_analytics.sql
python -m pip install -r requirements.txt
python -m pipelines.finance
python -m streamlit run dashboard/finance_app.py
```

During local review, the preview uses a PostgreSQL-compatible PGlite runtime listening on loopback port `54174`, with its data stored in the ignored `.local` directory. The Streamlit preview is at `http://127.0.0.1:8501`. This environment is separate from the project's cloud deployment.

To publish Sheet changes to the running local preview, use the finance project folder in PowerShell.

```powershell
$env:FINANCE_DATABASE_URL = 'postgresql://postgres@127.0.0.1:54174/postgres?sslmode=disable'
python -m pipelines.finance
```

## Excel report options

Choose Daily, Weekly, or Monthly in the sidebar and click **Download Excel**. Daily covers the selected end date. Weekly runs from Monday through that date. Monthly runs from the first of that month through the selected date. Each report compares its selected dates against the immediately preceding period of equal length.

The workbook includes a summary and chart, branch and department detail, expense contribution, budget variances, aging and pipeline quality. Aging uses the branch selection at document level. Budget comparisons appear for complete months.

```powershell
python -m reports.finance --period Monthly --as-of 2026-10-31 --output asterfield-october.xlsx
```

The report command can be invoked by a scheduler. The current workbook upload and dashboard are verified locally. Hosted deployment and scheduled report delivery are pending.
