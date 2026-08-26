data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
# Outputs of the Snowflake root module (../snowflake), which owns the storage integration.
data "terraform_remote_state" "snowflake" {
  backend = "s3"
  config = {
    bucket  = "atlas-market-tfstate"
    key     = "snowflake/terraform.tfstate"
    region  = "us-east-1"
    profile = var.aws_profile
  }
}

locals {
  snowflake_iam_user_arn = try(
    data.terraform_remote_state.snowflake.outputs.storage_aws_iam_user_arn,
    "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root",
  )
  snowflake_external_id = try(
    data.terraform_remote_state.snowflake.outputs.storage_aws_external_id,
    "placeholder",
  )
}
