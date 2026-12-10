# Financial Performance & Profitability Analytics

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
