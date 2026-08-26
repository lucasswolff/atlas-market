# Running the Ingestion Image on ECS / Fargate

How to take the Docker image that GitHub Actions pushes to ECR and run it as a
one-off batch job on Fargate.

Each step below has three parts:

- **Why** — what the piece is for, and what breaks without it
- **Console** — click-by-click, for learning what you're actually building
- **CLI** — the same thing as commands, for repeating it later

Account: `879381285271` · Region: `us-east-1` · ECR repo: `atlas_market_ingestion`

> **These resources are now managed by Terraform in [`../infrastructure/aws/`](../infrastructure/aws/).**
>
> Steps 1–6 below describe how they were originally built by hand, and are kept
> because the *why* sections explain what the HCL is doing. But
> `infrastructure/aws/` is the source of truth — change resources there, not in the
> console, or the next `terraform plan` will show drift and try to undo you.
>
> Two names changed when Terraform took over:
>
> | Was (hand-built) | Now (Terraform) |
> |---|---|
> | `ecsTaskExecutionRole` | `atlas-market-ingestion-execution-role` |
> | `atlas-market-ingestion-task-rolePolicy` | `S3ReadWriteAtlasMarket` |
>
> Two things are deliberately **not** in Terraform: the SSM parameters (their
> values would land in `terraform.tfstate` in plaintext — only their ARNs are
> referenced) and `run-task` in Step 7 (an action, not infrastructure — Airflow
> owns it).

---

## Cost model (read this first)

You don't need to kill anything. A one-off `RunTask` is **not** a Service:

- ECS starts the container, `python -m ingestion` runs, the process exits, the
  task moves to `STOPPED` on its own.
- Fargate bills per-second (1-minute minimum) **only while the task runs**.
- The ECS cluster itself is free — on Fargate there are no instances to pay for.

A few-minute ingestion run costs fractions of a cent. *Services* are what keep
containers alive and cost money while idle — we are not creating one.

---

## Step 0 — Permissions to do any of this

### Why

`atlas-market-user` only has S3 + ECR permissions — the ones needed by the
pipelines and by CI. Setting up ECS additionally requires `iam:CreateRole`,
`iam:PassRole`, `ecs:*`, `logs:*`, `ec2:Describe*`, and `ssm:PutParameter`.

Keep `atlas-market-user` narrow: its keys live in GitHub Actions secrets, so the
smaller its blast radius the better. Create a separate admin user for setup work.

`iam:PassRole` is the one people miss. `run-task` *hands two roles to ECS*, and
without PassRole you get a confusing denial at task launch rather than at setup
time.

### Console

1. **IAM** → **Users** → **Create user**
2. User name: `atlas-admin` → **Next**
3. Permissions options: **Attach policies directly**
4. Search `AdministratorAccess`, tick it → **Next** → **Create user**
5. Click the new user → **Security credentials** tab → **Create access key**
6. Use case: **Command Line Interface (CLI)** → acknowledge → **Next** →
   **Create access key**
7. Copy the key and secret now — the secret is never shown again

### CLI

```bash
# configure a separate profile with the new admin keys
aws configure --profile atlas-admin
```

Every CLI command in this document already uses `--profile atlas-admin`, so
setup work never runs as `atlas-market-user`.

If you'd rather not repeat the flag, export it once per shell instead and drop
`--profile` from the commands:

```bash
export AWS_PROFILE=atlas-admin
```

Verify which identity you're actually using at any point:

```bash
aws --profile atlas-admin sts get-caller-identity
```

---

## Step 1 — CloudWatch log group

### Why

Locally, `docker run` attaches your terminal to the container's stdout — that's
how you read the `INFO Ingesting data from…` lines and any traceback. In Fargate
there is no terminal and no host filesystem you can reach.

If you don't configure a log destination, that output **goes nowhere**. A failed
task then gives you an exit code and nothing else — you couldn't tell a
`RuntimeError` about assets from an expired API key from an out-of-memory kill.

The `awslogs` log driver (configured in Step 6) ships stdout/stderr to
CloudWatch. It expects the group to already exist, and **the task fails at
startup if it doesn't**. ECS can auto-create it via the `awslogs-create-group`
option, but that needs extra `logs:CreateLogGroup` permission on the execution
role — simpler to create it once here.

Terminology: a **log group** is a named container. Each task run creates its own
**log stream** inside it, named `ecs/ingestion/<task-id>`.

Retention matters because the default is *Never Expire*. Storage is ~$0.03/GB per
month, so it's pennies — but there's no reason to keep 2026 debug logs in 2030.

### Console

1. **CloudWatch** → left nav **Logs** → **Log groups**
2. **Create log group**
3. Log group name: `/ecs/atlas-market-ingestion`
   (the `/ecs/` prefix is convention, not a requirement — it keeps ECS logs
   grouped together in the list)
4. Retention setting: **1 month (30 days)**
5. Log class: **Standard**
6. **Create**

### CLI

```bash
aws --profile atlas-admin logs create-log-group \
  --log-group-name /ecs/atlas-market-ingestion \
  --region us-east-1

aws --profile atlas-admin logs put-retention-policy \
  --log-group-name /ecs/atlas-market-ingestion \
  --retention-in-days 30
```

---

## Step 2 — The two IAM roles

### Why

Two roles, because they run at different times with different blast radius:

| Role | Used by | When | Needs |
|---|---|---|---|
| **Execution role** | ECS agent (infrastructure) | *before* your container starts | pull ECR image, write logs, fetch secrets |
| **Task role** | your Python code | while the container runs | S3 read/write |

The execution role never touches your data. The task role is what
`boto3.client('s3')` picks up at runtime. If the ingestion code were ever
compromised, it holds only S3 access to one bucket — not the ability to pull
arbitrary images or write logs anywhere.

**A role isn't attached to a person — it's assumed.** The *trust policy* says
"the ECS tasks service is allowed to become this role." Without it, nothing can
use the role at all.

**The task role replaces your `.env` AWS keys.** Fargate exposes short-lived,
auto-rotating credentials that boto3's default credential chain finds
automatically — the same mechanism that made `--env-file` work locally, just a
different source.

> **Do not** put `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` in the task
> definition. Explicit env vars take precedence over the task role, and you'd be
> back to long-lived keys.

`s3:ListBucket` on the bucket ARN (**no** `/*`) is required *separately* from
`s3:GetObject`, because `read_parquet_from_s3(bucket=..., prefix=...)` has to
list keys under the prefix before reading them. Forgetting it reproduces exactly
the `ACCESS_DENIED during HeadObject` error from earlier.

Note the two different ARN shapes:
`arn:aws:s3:::atlas-market` is the bucket, `arn:aws:s3:::atlas-market/*` is the
objects inside it.

### Console — 2a. Execution role

This role may already exist in your account if you've used ECS before. Check
**IAM → Roles** for `ecsTaskExecutionRole` first and skip this if it's there.

1. **IAM** → **Roles** → **Create role**
2. Trusted entity type: **AWS service**
3. Service or use case: **Elastic Container Service**
4. Use case: **Elastic Container Service Task** → **Next**
   (this is the option that writes the `ecs-tasks.amazonaws.com` trust policy
   for you — *not* "EC2 Role for Elastic Container Service")
5. Search `AmazonECSTaskExecutionRolePolicy`, tick it → **Next**
6. Role name: `ecsTaskExecutionRole` → **Create role**

### Console — 2b. Task role

1. **IAM** → **Roles** → **Create role**
2. Trusted entity type: **AWS service**
3. Service or use case: **Elastic Container Service** → use case
   **Elastic Container Service Task** → **Next**
4. Attach nothing here → **Next**
5. Role name: `atlas-market-ingestion-task-role` → **Create role**
6. Open the role you just created → **Add permissions** →
   **Create inline policy**
7. Click the **JSON** tab, paste the S3 policy below → **Next**
8. Policy name: `S3ReadWriteAtlasMarket` → **Create policy**

Inline (rather than a managed policy) because it's specific to this one role —
there's nothing to reuse it for.

### CLI

Shared trust policy — write it once:

```bash
cat > ecs-trust-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "ecs-tasks.amazonaws.com" },
    "Action": "sts:AssumeRole"
  }]
}
EOF
```

Execution role (`EntityAlreadyExists` just means it's already there — carry on):

```bash
aws --profile atlas-admin iam create-role --role-name ecsTaskExecutionRole \
  --assume-role-policy-document file://ecs-trust-policy.json

aws --profile atlas-admin iam attach-role-policy --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
```

Task role:

```bash
aws --profile atlas-admin iam create-role --role-name atlas-market-ingestion-task-role \
  --assume-role-policy-document file://ecs-trust-policy.json

cat > s3-access-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:::atlas-market/*"
    },
    {
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::atlas-market"
    }
  ]
}
EOF

aws --profile atlas-admin iam put-role-policy --role-name atlas-market-ingestion-task-role \
  --policy-name S3ReadWriteAtlasMarket \
  --policy-document file://s3-access-policy.json
```

---

## Step 3 — API keys into SSM Parameter Store

### Why

Plaintext `environment` values in a task definition are readable by anyone who
can call `describe-task-definition`, and they show in the console.
`SecureString` parameters are KMS-encrypted, free at this volume, and injected as
env vars at container start — so `os.getenv("FRED_API_KEY")` in
`ingestion/src/fred_ingestion.py` works unchanged.

The **execution** role fetches them, not the task role, because injection happens
*before* your process starts.

`load_dotenv()` becomes a silent no-op in the container — there's no `.env` there
by `.dockerignore` design — and that's fine, since `os.getenv` reads real
environment variables regardless of where they came from.

### Console — create the parameters

Do this twice, once per key:

1. **Systems Manager** → left nav **Parameter Store** → **Create parameter**
2. Name: `/atlas-market/twelve-data-api-key`
   (then `/atlas-market/fred-api-key` on the second pass)
3. Tier: **Standard** (free)
4. Type: **SecureString**
5. KMS key source: **My current account**, key `alias/aws/ssm`
   (the free AWS-managed key — a customer-managed key would additionally require
   `kms:Decrypt` on the execution role)
6. Value: paste the API key
7. **Create parameter**

### Console — let the execution role read them

1. **IAM** → **Roles** → `ecsTaskExecutionRole`
2. **Add permissions** → **Create inline policy** → **JSON** tab
3. Paste the SSM policy below → **Next**
4. Policy name: `ReadAtlasMarketParams` → **Create policy**

### CLI

```bash
aws --profile atlas-admin ssm put-parameter --name /atlas-market/twelve-data-api-key \
  --value "<your-key>" --type SecureString

aws --profile atlas-admin ssm put-parameter --name /atlas-market/fred-api-key \
  --value "<your-key>" --type SecureString
```

```bash
cat > ssm-read-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "ssm:GetParameters",
    "Resource": "arn:aws:ssm:us-east-1:879381285271:parameter/atlas-market/*"
  }]
}
EOF

aws --profile atlas-admin iam put-role-policy --role-name ecsTaskExecutionRole \
  --policy-name ReadAtlasMarketParams \
  --policy-document file://ssm-read-policy.json
```

---

## Step 4 — ECS cluster

### Why

`run-task` requires a cluster argument. On Fargate a cluster is purely a logical
namespace — no EC2 instances, no capacity to manage, no patching, no cost. It
exists so tasks (and any future services) group together.

### Console

1. **Elastic Container Service** → **Clusters** → **Create cluster**
2. Cluster name: `atlas-market`
3. Infrastructure: leave **AWS Fargate (serverless)** ticked; untick anything
   about EC2 instances
4. **Create**

### CLI

```bash
aws --profile atlas-admin ecs create-cluster --cluster-name atlas-market
```

---

## Step 5 — Networking

### Why

A Fargate task needs outbound internet access to pull from ECR and to reach the
Yahoo / Twelve Data / FRED APIs. Two ways to get it:

- **Public subnet + `assignPublicIp=ENABLED`** ← use this. Free.
- Private subnet + NAT Gateway — architecturally tidier, but a NAT costs
  ~$32/month whether you use it or not. Absurd for this project.

**A security group with no inbound rules is correct here.** New security groups
come with allow-all *outbound* and no inbound, which is exactly what you want —
nothing ever connects *to* this container. It only makes outbound calls.

Why `assignPublicIp` matters so much: a Fargate task in a public subnet *without*
a public IP has no route to the internet, and the failure is opaque. The task
sits in `PROVISIONING` and dies with
`ResourceInitializationError: unable to pull secrets or registry auth`. It looks
like a permissions problem but it's a routing problem.

### Console

Find a subnet:

1. **VPC** → **Subnets**
2. Filter by your default VPC
3. Note two subnet IDs in different Availability Zones (two gives you resilience
   if one AZ has no capacity)
4. Optional sanity check: select a subnet → **Route table** tab → confirm there's
   a `0.0.0.0/0` route to an `igw-…` internet gateway. That's what makes it a
   *public* subnet.

Create the security group:

1. **VPC** → **Security groups** → **Create security group**
2. Name: `atlas-market-ingestion-sg`
3. Description: `Outbound only for ingestion Fargate tasks`
4. VPC: your default VPC
5. Inbound rules: **leave completely empty**
6. Outbound rules: leave the default **All traffic → 0.0.0.0/0**
7. **Create security group**
8. Note the `sg-…` ID

### CLI

```bash
# list default-VPC subnets
aws --profile atlas-admin ec2 describe-subnets \
  --filters Name=default-for-az,Values=true \
  --query 'Subnets[].{Id:SubnetId,AZ:AvailabilityZone}' --output table

# find the default VPC id
aws --profile atlas-admin ec2 describe-vpcs --filters Name=isDefault,Values=true \
  --query 'Vpcs[0].VpcId' --output text

aws --profile atlas-admin ec2 create-security-group \
  --group-name atlas-market-ingestion-sg \
  --description "Outbound only for ingestion Fargate tasks" \
  --vpc-id <vpc-id>
```

---

## Step 6 — Task definition

### Why

The task definition is the blueprint: which image, how much CPU/memory, which
roles, where logs go, what secrets to inject.

Field by field, on the non-obvious ones:

- **`family`** — the name. Each registration creates a new numbered *revision*
  (`:1`, `:2`, …). Referencing the family alone uses the latest revision.
- **`cpu` / `memory` = 1024 / 2048** (1 vCPU, 2 GB). The 256/512 minimum will OOM
  once pandas concatenates a full backfill, and an OOM-killed container reports a
  bare exit code with no traceback — genuinely hard to diagnose. Fargate only
  accepts [specific CPU/memory pairs](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-cpu-memory-error.html).
- **`runtimePlatform` = X86_64** — matches what the GitHub `ubuntu-latest` runner
  builds. Only worth changing if you ever build on an ARM Mac, where an
  architecture mismatch produces `exec format error`.
- **`PYTHONUNBUFFERED=1`** — the same buffering issue behind the `print` that
  didn't show up earlier. `logging` flushes per record, but a bare `print` can
  sit in a buffer; with CloudWatch you'd see it minutes late, or — if the task
  crashes — never.
- **`"name": "ingestion"`** — remember this string exactly. The runtime command
  override has to match it.
- **No `command`** — deliberate, and the key design decision. The Dockerfile's
  `ENTRYPOINT ["python", "-m", "ingestion"]` stays fixed, and `command` supplies
  the arguments *after* it. Leaving it unset means **one task definition serves
  all four pipelines**, with the pipeline chosen per run.

### Console

The console's wizard adds a port mapping by default, which a batch job doesn't
need. If you'd rather skip the wizard entirely, use
**Create new task definition with JSON** and paste the JSON from the CLI section.

Via the wizard:

1. **ECS** → **Task definitions** → **Create new task definition**
2. Task definition family: `atlas-market-ingestion`
3. **Infrastructure requirements**
   - Launch type: **AWS Fargate**
   - Operating system/Architecture: **Linux/X86_64**
   - Task size: CPU **1 vCPU**, Memory **2 GB**
   - Task role: `atlas-market-ingestion-task-role`
   - Task execution role: `ecsTaskExecutionRole`
4. **Container - 1**
   - Name: `ingestion`
   - Image URI:
     `879381285271.dkr.ecr.us-east-1.amazonaws.com/atlas_market_ingestion:latest`
   - Essential container: **Yes**
   - **Port mappings: delete the default port 80 row.** Nothing connects to this
     container.
5. **Environment variables** — add four rows:

   | Key | Value type | Value |
   |---|---|---|
   | `AWS_DEFAULT_REGION` | Value | `us-east-1` |
   | `PYTHONUNBUFFERED` | Value | `1` |
   | `TWELVE_DATA_API_KEY` | ValueFrom | `arn:aws:ssm:us-east-1:879381285271:parameter/atlas-market/twelve-data-api-key` |
   | `FRED_API_KEY` | ValueFrom | `arn:aws:ssm:us-east-1:879381285271:parameter/atlas-market/fred-api-key` |

   **ValueFrom** is what turns a row into a secret reference rather than a
   literal — the console's equivalent of the `secrets` block in JSON.
6. **Logging** — keep **Use log collection** on, driver **Amazon CloudWatch**,
   and set `awslogs-group` to `/ecs/atlas-market-ingestion` (the console
   pre-fills `/ecs/atlas-market-ingestion` from the family name, but confirm it
   matches Step 1 exactly)
7. Under the container's **Docker configuration**: leave **Command** empty
8. **Create**

### CLI

```bash
cat > task-definition.json <<'EOF'
{
  "family": "atlas-market-ingestion",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "1024",
  "memory": "2048",
  "runtimePlatform": {
    "cpuArchitecture": "X86_64",
    "operatingSystemFamily": "LINUX"
  },
  "executionRoleArn": "arn:aws:iam::879381285271:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::879381285271:role/atlas-market-ingestion-task-role",
  "containerDefinitions": [
    {
      "name": "ingestion",
      "image": "879381285271.dkr.ecr.us-east-1.amazonaws.com/atlas_market_ingestion:latest",
      "essential": true,
      "environment": [
        { "name": "AWS_DEFAULT_REGION", "value": "us-east-1" },
        { "name": "PYTHONUNBUFFERED", "value": "1" }
      ],
      "secrets": [
        {
          "name": "TWELVE_DATA_API_KEY",
          "valueFrom": "arn:aws:ssm:us-east-1:879381285271:parameter/atlas-market/twelve-data-api-key"
        },
        {
          "name": "FRED_API_KEY",
          "valueFrom": "arn:aws:ssm:us-east-1:879381285271:parameter/atlas-market/fred-api-key"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/atlas-market-ingestion",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
EOF

aws --profile atlas-admin ecs register-task-definition --cli-input-json file://task-definition.json
```

---

## Step 7 — Trigger the one-off run

### Why

The `command` override is the literal equivalent of your local:

```bash
docker run --rm --env-file .env market-ingestion yahoo --backfill --assets AAPL
```

Note that `--assets AAPL` becomes **two separate array elements**. It's `argv`,
not a shell string, so there are no quoting games — which is also why
`__main__.py` receiving `sys.argv[2:]` works identically here.

**Nothing to kill.** The container exits when `python -m ingestion` returns, the
task goes to `STOPPED`, and billing stops there.

### Console

1. **ECS** → **Clusters** → `atlas-market` → **Tasks** tab → **Run new task**
2. **Compute configuration**
   - Compute options: **Launch type**
   - Launch type: **FARGATE**, Platform version: **LATEST**
3. **Deployment configuration**
   - Application type: **Task** (*not* Service — a Service would restart the
     container forever and cost money continuously)
   - Family: `atlas-market-ingestion`, Revision: **LATEST**
   - Desired tasks: `1`
4. **Networking**
   - VPC: your default VPC
   - Subnets: the ones from Step 5
   - Security group: **Use an existing security group** →
     `atlas-market-ingestion-sg`
   - Public IP: **Turned on**  ← required, see Step 5
5. Expand **Container Overrides** → `ingestion`
   - Command override: `yahoo,--backfill,--assets,AAPL`
     (**comma-separated, no spaces** — the console splits on commas to build the
     argv array)
6. **Create**

### CLI

Ask Terraform for the IDs rather than pasting them — a rebuilt security group
gets a new ID, and a mistyped subnet gives you `InvalidSubnetID.NotFound`:

```bash
cd infrastructure

SUBNETS=$(terraform output -json task_subnet_ids | tr -d '[]" \n')
SG=$(terraform output -raw task_security_group_id)

aws --profile atlas-admin ecs run-task \
  --cluster $(terraform output -raw cluster_name) \
  --task-definition $(terraform output -raw task_definition_family) \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNETS],securityGroups=[$SG],assignPublicIp=ENABLED}" \
  --overrides '{"containerOverrides":[{"name":"ingestion","command":["yahoo","--backfill","--assets","AAPL"]}]}' \
  --no-cli-pager
```

Other pipelines, same task definition:

```bash
# ...","command":["twelve_data","--backfill","--assets","XOM"]}]}'
# ...","command":["fred"]}]}'
# ...","command":["bcb","--prod"]}]}'
```

---

## Step 8 — Watch it and read the outcome

### Why

Exit code is the contract: **0 = success**, 1 = your Python raised (the
asset/provider `RuntimeError`, an API failure, a missing key). The logs tell you
*which*.

Common `stoppedReason` values and what they actually mean:

| Reason | Real cause |
|---|---|
| `OutOfMemoryError` | bump `memory` in Step 6 |
| `ResourceInitializationError: unable to pull secrets or registry auth` | Step 5 networking (no public IP) or Step 3 SSM permissions |
| `CannotPullContainerError` | image tag doesn't exist in ECR, or execution role can't read it |
| `Essential container in task exited` | normal — your process finished; check the exit code |

### Console

1. **ECS** → **Clusters** → `atlas-market` → **Tasks** tab
2. A finished task disappears from the default view — change the filter from
   **Running** to **Stopped** to find it
3. Click the task
   - **Logs** tab → the same `INFO Ingesting data from…` lines you see locally
   - **Configuration**/detail panel → **Stopped reason** and the container's
     **Exit code**

### CLI

Stream logs live:

```bash
aws --profile atlas-admin logs tail /ecs/atlas-market-ingestion --follow
```

Check the outcome:

```bash
aws --profile atlas-admin ecs describe-tasks --cluster atlas-market --tasks <task-arn> \
  --query 'tasks[0].{status:lastStatus,exit:containers[0].exitCode,reason:stoppedReason}'
```

---

## Terraform

`infrastructure/` is a single root module. Every command runs from that
directory — Terraform reads all `.tf` files there, and nothing above or below it.

```bash
cd infrastructure
terraform init      # download the AWS provider (once, and after version bumps)
terraform plan      # diff: code vs state vs reality
terraform apply     # make reality match the code
terraform output    # the values Airflow needs
```

### Which file covers which step

| Step above | File | Resources |
|---|---|---|
| — | `versions.tf` | Terraform + provider version pins |
| — | `providers.tf` | AWS provider: region, `atlas-admin` profile, default tags |
| — | `variables.tf` | region, profile, project name, bucket, task AZs |
| — | `data.tf` | `aws_caller_identity`, `aws_region` — so no account ID is hardcoded |
| CI | `ecr.tf` | the repository (**imported**, not created — it holds the images) |
| Step 1 | `logs.tf` | log group + 30-day retention |
| Step 2 | `iam.tf` | both roles, their trust policy, and their permissions |
| Step 3 | *(none)* | parameters stay out of Terraform; only their ARNs are referenced |
| Step 4 | `ecs.tf` | cluster |
| Step 5 | `network.tf` | security group; VPC and subnets are `data` lookups |
| Step 6 | `ecs.tf` | task definition |
| Step 7 | *(none)* | Airflow calls `RunTask` |

### `data` vs `resource`

`resource` = Terraform owns it and will create, update, and destroy it.
`data` = read-only lookup of something that already exists.

The default VPC and its subnets are `data` because AWS created them with the
account. Declaring them as resources would build a *second* VPC. The rule:
**manage what you own, look up what you don't.**

### The one gotcha in `network.tf`

AWS gives a new security group an allow-all-outbound rule. Terraform manages
the rule set *completely*, so omitting `egress` **deletes** that rule — and the
task then fails to pull its image with `ResourceInitializationError`, which
looks like a permissions problem and isn't. The explicit `egress` block is load-bearing.

### Which files to commit

| File | Commit? | Why |
|---|---|---|
| `*.tf` | yes | the configuration itself |
| `.terraform.lock.hcl` | **yes** | pins provider *checksums* so every machine resolves identical plugins |
| `terraform.tfstate` | **no** | can contain secrets, and concurrent edits corrupt it |
| `.terraform/` | no | provider download cache, rebuilt by `init` |
| `*.tfvars` | no | usually holds environment-specific or sensitive values |

State currently lives on one laptop. Losing it doesn't destroy anything in AWS,
but Terraform forgets the address→ID mapping, so every resource looks like it
needs creating and every create collides with what's there — you'd re-import by
hand. Moving state to an S3 bucket with a DynamoDB lock table fixes that, and is
the next sensible piece of work.

### Renaming a resource

The address `type.label` is the state key, not a comment. Renaming the label
reads as destroy-old + create-new. Use a `moved` block instead:

```hcl
moved {
  from = aws_cloudwatch_log_group.ingestion
  to   = aws_cloudwatch_log_group.ingestion_logs
}
```

That rewrites the state key with zero API calls.

## What Airflow inherits later

Everything above gets reused as-is. `EcsRunTaskOperator` takes `cluster`,
`task_definition`, `launch_type`, `network_configuration`, and the same
`overrides` dict shape, plus `awslogs_group` to pull container logs into the
Airflow task log view.

One DAG task per pipeline, differing only in the `command` list. **Step 7 is the
only step Airflow replaces** — everything in Steps 1–6 stays exactly as built.
