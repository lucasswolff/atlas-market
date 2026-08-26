# Same ARN the AWS module creates as aws_iam_role.snowflake; computed here so this module
# can be applied first and the AWS module can read our outputs through terraform_remote_state.
locals {
  snowflake_role_arn = "arn:aws:iam::${var.aws_account_id}:role/${var.project}-snowflake-role"
}

resource "snowflake_storage_integration_aws" "atlas_s3" {
  name                      = "ATLAS_S3_INTEGRATION"
  storage_provider          = "S3"
  enabled                   = true
  storage_aws_role_arn      = local.snowflake_role_arn
  storage_allowed_locations = [for prefix in values(var.environments) : "s3://${var.s3_bucket}/${prefix}"]
}

resource "snowflake_stage_external_s3" "atlas_s3" {
  for_each = var.environments

  name                = "ATLAS_S3_${each.key}"
  database            = snowflake_database.env[each.key].name
  schema              = snowflake_schema.raw[each.key].name
  url                 = "s3://${var.s3_bucket}/${each.value}"
  storage_integration = snowflake_storage_integration_aws.atlas_s3.name

  file_format {
    parquet {}
  }

  # Stated explicitly: an absent block would force replacement of the imported stages.
  directory {
    enable = false
  }
}
