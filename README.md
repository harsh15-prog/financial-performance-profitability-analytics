# Financial Performance & Profitability Analytics

<!-- project-brief:start -->

> **Problem I faced** — I wanted one place to see what was driving profit, spending, and cash exposure.

**How I figured it out** — I modeled a simulated company, validated its source records, and calculated reporting metrics in SQL.

**What I built** — An eight-view finance dashboard with downloadable Excel reports.

**Workflow** — Simulate activity → write to Google Sheets → validate and load PostgreSQL → view KPIs or export Excel.

**Tech used** — Python, Google Sheets, Supabase PostgreSQL, Streamlit, Excel, GitHub Actions

[Open live demo](https://asterfield-finance-analytics.streamlit.app/)

<!-- project-brief:end -->

A portfolio project following financial operations at Asterfield Business Services, a simulated company. The project uses Google Sheets as the source and PostgreSQL as the basis for profitability, budget and cash exposure reporting.

The project includes an eight-page Streamlit dashboard and daily, weekly and monthly Excel reports. [Open the live dashboard](https://asterfield-finance-analytics.streamlit.app/) · [Run locally](docs/dashboard-setup.md) · [KPI definitions and findings](docs/finance-analysis.md) · [Deploy the project](docs/release.md)

![Executive Overview of the Asterfield Finance portfolio dashboard](docs/images/dashboard-preview.png)

```mermaid
flowchart LR
    A[Python simulator] --> B[Private Google Sheets]
    B --> C[Python ETL and validation]
    C --> D[PostgreSQL reporting tables]
    D --> E[Streamlit dashboard]
    D --> F[Excel reports]
    G[GitHub Actions] --> A
    G --> C
```

For the data flow, see the [database design and ER diagram](docs/database-design.md), the [Google Sheets source contract](docs/source-contract.md), the [simulator setup](docs/simulator-setup.md), and the [ETL setup and monitoring guide](docs/etl-setup.md). [Project status](PROJECT_STATUS.md) · [Design decisions](DECISIONS.md)
