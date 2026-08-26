# Consumed by ../aws through terraform_remote_state for the IAM role trust policy.
output "storage_aws_iam_user_arn" {
  value = snowflake_storage_integration_aws.atlas_s3.describe_output[0].iam_user_arn
}

output "storage_aws_external_id" {
  value = snowflake_storage_integration_aws.atlas_s3.describe_output[0].external_id
}

output "snowflake_role_arn" {
  description = "Must match aws_iam_role.snowflake in ../aws"
  value       = local.snowflake_role_arn
}
