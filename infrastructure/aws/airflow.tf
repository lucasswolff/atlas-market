# ---------- Airflow user: local docker-compose Airflow triggers Fargate runs ----------
# Airflow runs on a laptop, so there is no AWS principal to attach a role to; it
# authenticates with this user's access key. The key itself is created by hand
# (aws iam create-access-key) so the secret never lands in Terraform state.
resource "aws_iam_user" "airflow" {
  name = "${var.project}-airflow"
}

data "aws_iam_policy_document" "airflow" {
  # Start the ingestion task (any revision of the family), only on our cluster
  statement {
    effect    = "Allow"
    actions   = ["ecs:RunTask"]
    resources = ["arn:aws:ecs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:task-definition/${var.project}-ingestion:*"]

    condition {
      test     = "ArnEquals"
      variable = "ecs:cluster"
      values   = [aws_ecs_cluster.main.arn]
    }
  }

  # Poll the started task until it stops (and kill it on Airflow task abort)
  statement {
    effect    = "Allow"
    actions   = ["ecs:DescribeTasks", "ecs:StopTask"]
    resources = ["arn:aws:ecs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:task/${aws_ecs_cluster.main.name}/*"]
  }

  # reattach=True lists running tasks on the cluster before starting a new one
  statement {
    effect    = "Allow"
    actions   = ["ecs:ListTasks"]
    resources = ["*"]

    condition {
      test     = "ArnEquals"
      variable = "ecs:cluster"
      values   = [aws_ecs_cluster.main.arn]
    }
  }


  # RunTask hands the two roles to the task; the caller must be allowed to pass them
  statement {
    effect    = "Allow"
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.execution.arn, aws_iam_role.task.arn]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com"]
    }
  }

  # Stream the container's CloudWatch logs into the Airflow task log
  statement {
    effect    = "Allow"
    actions   = ["logs:GetLogEvents", "logs:DescribeLogStreams"]
    resources = ["${aws_cloudwatch_log_group.ingestion.arn}:*"]
  }
}

resource "aws_iam_user_policy" "airflow" {
  name   = "RunIngestionTask"
  user   = aws_iam_user.airflow.name
  policy = data.aws_iam_policy_document.airflow.json
}
