# ---------- trust policy, shared by both roles ----------
data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# ---------- execution role: used by the ECS agent, before your container starts ----------
resource "aws_iam_role" "execution" {
  name               = "${var.project}-ingestion-execution-role"
  description        = "Pulls the ECR image, writes logs, fetches SSM secrets"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "execution_managed" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "read_ssm_params" {
  statement {
    effect    = "Allow"
    actions   = ["ssm:GetParameters"]
    resources = ["arn:aws:ssm:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:parameter/atlas-market/*"]
  }
}

resource "aws_iam_role_policy" "execution_ssm" {
  name   = "ReadAtlasMarketParams"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.read_ssm_params.json
}

# ---------- task role: used by Python code, while it runs ----------
resource "aws_iam_role" "task" {
  name               = "${var.project}-ingestion-task-role"
  description        = "S3 access for the ingestion pipelines"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

data "aws_iam_policy_document" "s3_access" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["arn:aws:s3:::${var.s3_bucket}/*"]
  }

  statement {
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${var.s3_bucket}"]
  }
}

resource "aws_iam_role_policy" "task_s3" {
  name   = "S3ReadWriteAtlasMarket"
  role   = aws_iam_role.task.id
  policy = data.aws_iam_policy_document.s3_access.json
}


# ---------- Snowflake role: assumed by Snowflake's IAM user to read the bucket ----------
# The Snowflake IAM user ARN and external ID come from the storage integration managed in
# ../snowflake (read through terraform_remote_state in data.tf). Apply order on a fresh
# account: snowflake first (it only needs this role's ARN, which is deterministic), then aws.
# Before the Snowflake state exists the trust policy falls back to this account's root.
data "aws_iam_policy_document" "snowflake_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = [local.snowflake_iam_user_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [local.snowflake_external_id]
    }
  }
}

resource "aws_iam_role" "snowflake" {
  name               = "${var.project}-snowflake-role"
  description        = "Read-only S3 access for the Snowflake storage integration"
  assume_role_policy = data.aws_iam_policy_document.snowflake_assume.json
}

data "aws_iam_policy_document" "snowflake_s3_read" {
  statement {
    effect  = "Allow"
    actions = ["s3:GetObject", "s3:GetObjectVersion"]
    resources = [
      "arn:aws:s3:::${var.s3_bucket}/prod/ingestion/*",
      "arn:aws:s3:::${var.s3_bucket}/dev/ingestion/*",
    ]
  }

  statement {
    effect    = "Allow"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = ["arn:aws:s3:::${var.s3_bucket}"]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["prod/ingestion/*", "dev/ingestion/*"]
    }
  }
}

resource "aws_iam_role_policy" "snowflake_s3" {
  name   = "S3ReadAtlasMarketForSnowflake"
  role   = aws_iam_role.snowflake.id
  policy = data.aws_iam_policy_document.snowflake_s3_read.json
}

