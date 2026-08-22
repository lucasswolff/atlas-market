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

# ---------- task role: used by your Python code, while it runs ----------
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
