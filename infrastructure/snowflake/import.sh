#!/usr/bin/env bash
# One-off: adopt the objects created by hand in ../../snowflake/snowflake_setup.sql.
# Grants are not imported: applying them re-runs GRANT, which is idempotent.
set -euo pipefail
: "${ADMIN_USER:?set ADMIN_USER to your Snowflake user name}"
cd "$(dirname "$0")"

terraform import snowflake_warehouse.atlas ATLAS_WH
for env in DEV PROD; do
  terraform import "snowflake_database.env[\"$env\"]"   "ATLAS_MARKET_$env"
  terraform import "snowflake_schema.raw[\"$env\"]"     "\"ATLAS_MARKET_$env\".\"RAW\""
  terraform import "snowflake_stage_external_s3.atlas_s3[\"$env\"]" "\"ATLAS_MARKET_$env\".\"RAW\".\"ATLAS_S3_$env\""
done
terraform import snowflake_storage_integration_aws.atlas_s3 ATLAS_S3_INTEGRATION
terraform import 'snowflake_account_role.this["ATLAS"]' ATLAS
terraform import 'snowflake_grant_account_role.atlas_to_admin_user' "\"ATLAS\"|USER|\"$ADMIN_USER\""
