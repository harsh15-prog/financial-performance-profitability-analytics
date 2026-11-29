# Finance simulator setup

The simulator uses Faker and seeded Python business rules. Historical generation distributes revenue across branches and seasons, generates related bills and document lines, and produces partial and late settlements dated within the seed window. The daily simulator appends new revenue, expenses and same-day settlements. Later settlement entry for those daily documents remains a workbook operation.

## Verify locally

Run commands from the finance repository. Use Python 3.12 for parity with GitHub Actions.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_simulator.py
.\.venv\Scripts\python.exe -m simulators.finance history --end-month 2026-10 --months 1 --revenue-lines 30 --expense-lines 15 --dry-run
```

## Prepare the live smoke-test workbook

1. In Google Drive, create a **new private** spreadsheet named `Asterfield Business Services — Simulated Finance Source`. Keep the default tab. Copy the spreadsheet ID from between `/d/` and `/edit` in the address.
2. In the Google Cloud console, open **APIs & Services → Library**, select your project, and enable **Google Sheets API**.
3. Under **IAM & Admin → Service Accounts**, create a simulator account. Share the workbook with that account's email as Editor. Use a separate Viewer account when ETL is configured later. For the local test, use an Application Default Credentials configuration for that service account. If your organization permits service account keys and you use one, save the JSON outside the repository. [gspread service account setup](https://docs.gspread.org/en/v6.2.1/oauth2.html)
4. Copy `.env.example` to `.env` in the finance repository. Fill in `FINANCE_SHEET_ID` and set `GOOGLE_APPLICATION_CREDENTIALS` to the absolute credential file path. Keep the file and its contents outside Git and chat.

```powershell
.\.venv\Scripts\python.exe -m simulators.finance setup
.\.venv\Scripts\python.exe -m simulators.finance history --end-month 2026-10 --months 1 --revenue-lines 30 --expense-lines 15
.\.venv\Scripts\python.exe -m simulators.finance history --end-month 2026-10 --months 1 --revenue-lines 30 --expense-lines 15
```

The initial setup creates 11 source tabs and one hidden simulation ledger. Check for 30 revenue lines, 15 expense lines and 394 total source rows, excluding headers and the ledger. The repeat command should report `new_data_batches: 0`. The smoke test needs its own workbook because each workbook reserves one historical seed window. Once the live test passes, create a separate private workbook with the same title for the full 24-month seed and set `FINANCE_SHEET_ID` to that workbook's ID.

The verified full-history run used the following commands and seeded November 2024 through October 2026.

```powershell
.\.venv\Scripts\python.exe -m simulators.finance setup
.\.venv\Scripts\python.exe -m simulators.finance history --end-month 2026-10 --months 24 --revenue-lines 50000 --expense-lines 25000
```

## Scheduling and retries

- The repository workflow supports manual dispatch and a proposed daily 07:07 Kolkata schedule. Add repository Actions secrets `FINANCE_SHEET_ID` and `FINANCE_SIMULATOR_CREDENTIALS_JSON` after the smoke test and production setup. Set repository variable `FINANCE_SIMULATION_ENABLED` to `true` when ready. The manual date input is optional. [GitHub Actions secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions)
- For a CLI daily run, use `python -m simulators.finance daily --date YYYY-MM-DD --revenue-lines 90 --expense-lines 38`. The default business date is yesterday in Kolkata. Current-day activity represents a partial business day when run before close.
- Reuse the same date or historical window, counts and seed when retrying. Each write batch contains complete document groups and records its signature in the same Sheets request. The CLI reconnects after temporary errors and reads the committed markers again. After the retry limit, rerun the same command to resume. Keep the hidden ledger and its named ranges. Schedule one simulator writer per workbook. [Atomic Sheets batch requests](https://developers.google.com/workspace/sheets/api/limits)
