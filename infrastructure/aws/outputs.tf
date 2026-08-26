output "cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "task_definition_family" {
  value = aws_ecs_task_definition.ingestion.family
}

output "task_subnet_ids" {
  value = data.aws_subnets.task.ids
}

output "task_security_group_id" {
  value = aws_security_group.ingestion.id
}

output "ecr_repository_url" {
  value = aws_ecr_repository.ingestion.repository_url
}

output "snowflake_role_arn" {
  description = "Assumed by the Snowflake storage integration (../snowflake computes the same ARN)"
  value       = aws_iam_role.snowflake.arn
}
