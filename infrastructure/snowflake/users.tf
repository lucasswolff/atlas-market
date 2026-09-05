# Key-pair service user for Airflow. Generate the key locally, keep the private key in the
# Airflow connection, and pass only the public key here (TF_VAR_airflow_rsa_public_key).
resource "snowflake_service_user" "airflow" {
  count = var.airflow_rsa_public_key == null ? 0 : 1

  name              = "AIRFLOW"
  rsa_public_key    = var.airflow_rsa_public_key
  default_role      = snowflake_account_role.this["AIRFLOW"].name
  default_warehouse = snowflake_warehouse.atlas.name
  comment           = "Service user for the Airflow COPY INTO tasks"
}

resource "snowflake_grant_account_role" "airflow_to_user" {
  count     = var.airflow_rsa_public_key == null ? 0 : 1
  role_name = snowflake_account_role.this["AIRFLOW"].name
  user_name = snowflake_service_user.airflow[0].name
}

resource "snowflake_service_user" "dbt" {
  count = var.dbt_rsa_public_key == null ? 0 : 1

  name              = "DBT"
  rsa_public_key    = var.dbt_rsa_public_key
  default_role      = snowflake_account_role.this["TRANSFORMER"].name
  default_warehouse = snowflake_warehouse.atlas.name
  comment           = "Service user for dbt"
}

resource "snowflake_grant_account_role" "transformer_to_dbt_user" {
  count     = var.dbt_rsa_public_key == null ? 0 : 1
  role_name = snowflake_account_role.this["TRANSFORMER"].name
  user_name = snowflake_service_user.dbt[0].name
}

