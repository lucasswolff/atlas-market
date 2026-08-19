# Ingestion

## Running locally with Docker

Build:

```
docker build -t market-ingestion .
```

Run a pipeline (`yahoo`, `fred`, `bcb`, or `twelve_data`), passing AWS credentials via an env file so they never get baked into the image:

```
docker run --rm --env-file .env market-ingestion yahoo
```

`.env` (in this directory, gitignored) should contain:

```
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1
TWELVE_DATA_API_KEY=...
FRED_API_KEY=...
```

Extra arguments after the pipeline name are forwarded to that pipeline's CLI, e.g.:

```
docker run --rm --env-file .env market-ingestion yahoo --backfill
docker run --rm --env-file .env market-ingestion yahoo --backfill --assets AAPL MSFT
```

By default, data is saved under the `dev/` prefix in S3. Pass `--prod` to save under `prod/` instead:

```
docker run --rm --env-file .env market-ingestion yahoo --prod
```

## Assets and providers

Each row in `config/assets_to_ingest.csv` has a `provider` column (`yfinance` or
`twelve_data`), and each pipeline only sees the rows matching its own provider.

So `--assets AAPL` fails on the `yahoo` pipeline if AAPL's provider is
`twelve_data`, even though it is in the CSV. The error says
"Passed assets not found in ...", but the real cause is usually
"not configured for *this* provider".

## Running on AWS

See [../docs/fargate_ingestion_setup.md](../docs/fargate_ingestion_setup.md) for
running the ECR image as a one-off Fargate task.
