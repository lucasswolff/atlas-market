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
