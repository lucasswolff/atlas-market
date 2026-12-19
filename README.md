# atlas-market

A daily market data pipeline. It collects prices for stocks, indexes, commodities and currencies from Brazil, the US and Europe, and answers two questions:

- **What is each asset worth in USD, BRL, EUR and GBP on any given day?**
- **What is a historical price worth in today's money?** For example, a share that cost R$37 in 2010 is worth about R$95 in today's reais once you account for Brazilian inflation (IPCA). If it trades at R$41 today, it looks flat in nominal terms but has lost more than half its real value.

The main output is `fct_market_daily`: one row per asset and trading day, with the close in the original currency, converted to four currencies, and adjusted for inflation (IPCA for BRL, CPI for USD).

## Architecture

```mermaid
flowchart LR
    subgraph sources[APIs]
        Y[Yahoo Finance]
        T[Twelve Data]
        F[FRED]
        B[BCB]
    end

    subgraph aws[AWS]
        E["ECS Fargate<br/>Python ingestion"]
        S3[("S3<br/>parquet")]
    end

    subgraph snow[Snowflake]
        R[(raw)] --> ST[staging] --> I[intermediary] --> M["marts<br/>fct_market_daily"]
    end

    sources --> E --> S3 -->|COPY INTO| R
    A{{Airflow}} -.->|1. run task| E
    A -.->|2. load| R
    A -.->|3. dbt build| ST
```

| Layer | Tool | What it does |
|---|---|---|
| Ingestion | Python, Docker, ECS Fargate | One container image with a pipeline per source: Yahoo Finance and Twelve Data for prices, FRED and the Brazilian Central Bank (BCB) for inflation and interest rates. Each run pulls new data incrementally and writes parquet to S3. GitHub Actions builds the image and pushes it to ECR. |
| Storage | S3, Snowflake | S3 holds the raw files. Snowflake loads them with `COPY INTO` from an external stage into the `raw` schema. |
| Orchestration | Airflow (local, Docker Compose) | Ingestion DAGs run on weekdays and publish an Airflow asset when they finish. The load DAGs are triggered by those assets, and `dbt build` runs once both prices and macro data have landed. No cron alignment between steps. |
| Transformation | dbt | `staging` deduplicates re-ingested rows. `intermediary` cleans and imputes prices, builds a trading calendar, forward-fills gaps (up to 5 trading days), derives every currency pair (direct, inverse and cross rates) and compounds inflation into a price index. `marts` holds `fct_market_daily`, `dim_asset` and `dim_date`. A snapshot keeps the history of asset metadata. |
| Infrastructure | Terraform | AWS (ECS, ECR, IAM, S3 access) and Snowflake (databases, roles, users, warehouse, storage integration) are defined as code. CI checks formatting and validates both modules. |

Every step has a **dev** and a **prod** environment (S3 prefix, Snowflake database, dbt target), chosen by a `prod` parameter on each DAG.

## Testing the data

**In dbt**
- **Data tests (~240)** run against the real tables on every build: `not_null`, `unique`, `relationships` and `accepted_values` on the key columns, plus range and expression checks from `dbt_utils`. Six SQL tests cover business rules, for example: inverse and cross forex rates must agree, no implausible daily jumps in rates, and every asset has a price on the last trading day. Known issues in the source data are set to `warn` instead of failing the build.
- **Unit tests (14)** run the trickiest models on small mocked inputs with known expected outputs. They cover the forward-fill window, incremental reprocessing when late data arrives, cross-rate derivation, price imputation, minor-currency normalization (GBp → GBP), last-trading-day flags and the inflation adjustment. They run in dev and are excluded from prod builds.
- **Source freshness** warns if raw data is more than 24 hours old and errors after 48 hours.

**In Airflow**
- `dbt build` runs models and tests together in dependency order. A failing test skips everything downstream of it and fails the DAG run, so bad data doesn't reach the marts.
- dbt only runs after both the market and macro loads succeed.
- Ingestion tasks retry twice, 10 minutes apart, to ride out API outages. Reruns are safe: `COPY INTO` skips files it already loaded, and staging keeps only the latest ingestion of each row.

## Repository layout

```
ingestion/        Python ingestion pipelines + Dockerfile
airflow/          DAGs, COPY INTO SQL, Docker Compose setup
dbt/atlas_market/ dbt project (models, tests, seeds, snapshots)
infrastructure/   Terraform for AWS and Snowflake
.github/          CI: build the ingestion image, check Terraform
```

See [ingestion/README.md](ingestion/README.md) and [airflow/README.md](airflow/README.md) for how to run each part.
