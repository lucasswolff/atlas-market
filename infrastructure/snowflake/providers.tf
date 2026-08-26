# Authentication comes from environment variables so no secrets live in the repo:
#   SNOWFLAKE_ORGANIZATION_NAME, SNOWFLAKE_ACCOUNT_NAME, SNOWFLAKE_USER,
#   SNOWFLAKE_AUTHENTICATOR=SNOWFLAKE_JWT, SNOWFLAKE_PRIVATE_KEY (or _FILE)
# Use a dedicated TERRAFORM service user with key-pair auth, not a personal login.
provider "snowflake" {
  role = "ACCOUNTADMIN"
}
