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

## Running on AWS (one-off Fargate task)

CI pushes the image to ECR on every change under `ingestion/`, and the ECS task
definition points at `:latest` — so a task always runs the newest build.

Run from the repo root. The IDs come from Terraform outputs rather than being
pasted, because a rebuilt security group gets a new ID:

```bash
SUBNETS=$(terraform -chdir=infrastructure/aws output -json task_subnet_ids | tr -d '[]" \n')
SG=$(terraform -chdir=infrastructure/aws output -raw task_security_group_id)

aws --profile atlas-admin ecs run-task \
  --cluster $(terraform -chdir=infrastructure/aws output -raw cluster_name) \
  --task-definition $(terraform -chdir=infrastructure/aws output -raw task_definition_family) \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNETS],securityGroups=[$SG],assignPublicIp=ENABLED}" \
  --overrides '{"containerOverrides":[{"name":"ingestion","command":["yahoo","--backfill","--assets","AAPL"]}]}' \
  --no-cli-pager
```

The `command` array is exactly what you'd pass to `docker run` locally — one
element per argument, no shell quoting. Other pipelines, same task definition:

```bash
# "command":["fred"]
# "command":["bcb","--prod"]
# "command":["twelve_data","--backfill","--assets","XOM"]
```

`assignPublicIp=ENABLED` is required: without it the task has no route to ECR or
the provider APIs, and it dies with a misleading
`ResourceInitializationError: unable to pull secrets or registry auth`.

Nothing needs to be shut down. The container exits when `python -m ingestion`
returns, the task moves to `STOPPED`, and Fargate bills only for the seconds it
ran.

### Watching it

```bash
aws --profile atlas-admin logs tail /ecs/atlas-market-ingestion --follow
```

Exit code and stop reason (only available for about an hour after the task
stops — the logs last 30 days):

```bash
aws --profile atlas-admin ecs describe-tasks \
  --cluster atlas-market --tasks <task-id> --no-cli-pager \
  --query 'tasks[0].{status:lastStatus,exit:containers[0].exitCode,reason:stoppedReason,cmd:overrides.containerOverrides[0].command}'
```

### More

- [../docs/fargate_ingestion_setup.md](../docs/fargate_ingestion_setup.md) — how
  the infrastructure was built, step by step, and why each piece exists
- [../infrastructure/aws/](../infrastructure/aws/) — the Terraform that now owns it
