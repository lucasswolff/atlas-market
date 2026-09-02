# Airflow

Local Airflow (Docker Compose, `LocalExecutor`) that orchestrates the ingestion
pipelines on ECS Fargate and loads the results into Snowflake RAW.

## Architecture

Two independent chains, coordinated by [assets](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/assets.html)
(pub/sub, not cron alignment):

```
ingestion_market_yahoo_s3 ─── emits market_yahoo ──┐
                                                   ├─ OR ─▶ copy_market_into_snowflake
ingestion_market_twelve_data_s3 ─ emits market_twelve_data ┘

ingestion_macro_fred_s3 ────── emits macro_fred ───┐
                                                   ├─ OR ─▶ copy_macro_into_snowflake
ingestion_macro_bcb_s3 ─────── emits macro_bcb ────┘
```

- Each **ingestion DAG** (cron `0 10 * * 2-6`) runs one `EcsRunTaskOperator`
  that launches the `atlas-market-ingestion` Fargate task with the pipeline
  name as the container command (`yahoo`, `twelve_data`, `fred`, `bcb`).
  On success the task emits its asset event (`outlets`).
- Each **copy DAG** has no cron; it is asset-scheduled with OR logic, so it
  runs as soon as *either* source lands (an upstream failure doesn't block the
  other source's copy). It runs `CREATE TABLE IF NOT EXISTS` then `COPY INTO`
  via `SQLExecuteQueryOperator`. `COPY` relies on Snowflake load history
  (`FORCE = FALSE`), so extra runs are no-ops — the OR double-fire is harmless.
- Asset objects live in `dags/ingestion/assets.py` (shared by producers and
  consumers). They are logical names, not real S3 paths.

### Trigger-form params

All DAGs render templates as native objects, so the trigger UI exposes:

| Param | DAGs | Effect |
|---|---|---|
| `prod` (bool, default `True`) | all | ingestion: `--prod` → `prod/` S3 prefix; copy: `ATLAS_MARKET_PROD` db + `ATLAS_S3_PROD` stage (unchecked = `_DEV`) |
| `backfill` (bool, default `False`) | ingestion | `--backfill` → full history instead of incremental |
| `assets` (string, default empty) | market ingestion only | space-separated stock codes, e.g. `AAPL MSFT`; empty = all |

The SQL files in `sql/` are Jinja templates; `{{ 'PROD' if params.prod else 'DEV' }}`
picks the database/stage, so keep the two environments symmetric.

## First-time setup

1. `.env` in this directory (gitignored) with: `AIRFLOW_UID`, `FERNET_KEY`,
   `AIRFLOW__API_AUTH__JWT_SECRET`, `_AIRFLOW_WWW_USER_USERNAME`,
   `_AIRFLOW_WWW_USER_PASSWORD`.
2. Snowflake key for the `AIRFLOW` service user at `keys/airflow_key.p8`
   (gitignored; mounted read-only at `/opt/airflow/keys/`).
3. Initialize the metadata DB and admin user, then start:

   ```bash
   docker compose up airflow-init
   docker compose up -d
   ```

   UI at http://localhost:8080.

4. **Connections** (Admin → Connections):
   - `aws_default` (type `aws`): access key of the `atlas-market-airflow` IAM
     user (its policy is Terraform-managed in `infrastructure/aws/airflow.tf`).
   - `snowflake_connection_atlas` (type `snowflake`): login `AIRFLOW`,
     schema `RAW`, extra
     `{"account": "<ORG-ACCOUNT>", "warehouse": "ATLAS_WH", "database": "ATLAS_MARKET_PROD", "role": "AIRFLOW", "private_key_file": "/opt/airflow/keys/airflow_key.p8"}`.
     (SQL is fully qualified, so the default database is a fallback only.)

   Test: `docker compose exec airflow-scheduler airflow connections test <id>`
5. **Variables** (Admin → Variables), values from
   `terraform -chdir=infrastructure/aws output`:
   - `atlas_task_subnets`: JSON list, e.g. `["subnet-...", "subnet-..."]`
   - `atlas_task_security_group`: plain string, e.g. `sg-...`

## Day-to-day

```bash
docker compose up -d      # start (state kept in the postgres volume)
docker compose down       # stop; keeps metadata DB
docker compose down -v    # wipe metadata DB (re-run airflow-init afterwards)

docker compose exec airflow-scheduler airflow dags list-import-errors
```

Notes:

- DAGs are created **paused** (`DAGS_ARE_PAUSED_AT_CREATION`) — unpause after
  adding or re-creating one. A paused asset-scheduled DAG queues its events
  and fires once unpaused.
- Fargate pulls `:latest` from ECR, so ingestion code changes only reach
  Airflow runs after the image is rebuilt and pushed (see `ingestion/README.md`).
- A failed task that's been fixed: **Clear** it (re-runs it and its
  downstream in the same run) instead of triggering a new run.
- `reattach=True` on the ECS operator re-attaches to a still-running task
  after a worker restart instead of launching a duplicate (needs
  `ecs:ListTasks`, already in the IAM policy).
