resource "aws_cloudwatch_log_group" "ingestion" {
  name              = "/ecs/${var.project}-ingestion"
  retention_in_days = 30
}
