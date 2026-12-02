# Publish Asterfield Finance

The application uses three accounts. GitHub serves the code and runs the jobs. Supabase hosts the PostgreSQL reporting data. Streamlit Community Cloud serves the dashboard. The private Google Sheet stays under its current owner.

## 1. Prepare the database

1. Create a dedicated Free Supabase project named **Asterfield Finance**. Keep its database password in your password manager. From **Connect → Session pooler**, save the connection URI with the password filled in and `sslmode=require`. Session pooling lets the ETL retain its PostgreSQL advisory lock for the entire run. [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. Add the administrator URI to your local `.env` as `FINANCE_DATABASE_URL` for the initial setup. Apply [001_finance.sql](../database/schemas/001_finance.sql), [002_pipeline.sql](../database/schemas/002_pipeline.sql), and [003_analytics.sql](../database/schemas/003_analytics.sql) in order to the dedicated database.
3. Create login roles named `finance_etl` and `finance_dashboard` with different passwords through your database administration client. Apply [finance_roles.sql](../database/deployment/finance_roles.sql). Create the pooled URLs using usernames `finance_etl.<project-ref>` and `finance_dashboard.<project-ref>` respectively. The dashboard role can read aggregate validation counts through a view.
4. With the ETL login URI in `FINANCE_DATABASE_URL`, run `python -m pipelines.finance` against the hosted database twice. Verify the first load and the no-change replay against `pipeline.latest_success` and run totals. If the workbook has changed since the historical seed, compare with the fresh source counts.

## 2. Publish the repository and configure automation

1. Create or identify a GitHub repository for this project. The recommended name is `financial-performance-profitability-analytics`. Publish the committed `main` branch.
2. In **Settings → Secrets and variables → Actions**, set `FINANCE_SHEET_ID`, `FINANCE_DATABASE_URL` (ETL login), `FINANCE_DASHBOARD_DATABASE_URL` (read-only login for report generation), `FINANCE_ETL_CREDENTIALS_JSON` (the workbook Viewer), and `FINANCE_SIMULATOR_CREDENTIALS_JSON` (the workbook Editor). [GitHub Actions secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions)
3. Run **Refresh finance analytics database** manually. Verify the ETL outcome and the report artifact containing Daily, Weekly, and Monthly workbooks. Run the simulator workflow manually when you want to demonstrate an intentional append. After both pass, turn on `FINANCE_ETL_ENABLED` and `FINANCE_SIMULATION_ENABLED` in the repository variables. Verify that a run with the schedule event completes.

## 3. Deploy the dashboard

1. Open [Streamlit Community Cloud](https://share.streamlit.io/) and authorize access to the GitHub repository. Choose **Create app → Yup, I have an app**. [Streamlit deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
2. Select the finance repository, branch `main`, entrypoint `dashboard/finance_app.py`, and Python 3.12.
3. In **Advanced settings → Secrets**, add the read-only pooled URI. Top-level Streamlit secrets are available as environment variables. [Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

```toml
FINANCE_DASHBOARD_DATABASE_URL = "postgresql://finance_dashboard.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require"
```

4. Deploy. Open the resulting link in a fresh browser session and verify the executive KPIs, branch and date filters, aging, latest successful refresh, and Excel download. Match one KPI against the hosted SQL output. Once verified, add the app link to the README and label the uploaded data as simulated.

The Free database can pause during inactivity, and Community Cloud can put an idle app to sleep. [Supabase Free limits](https://supabase.com/pricing) · [Streamlit hibernation](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app#app-hibernation)
