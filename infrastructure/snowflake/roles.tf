# ATLAS: human/analyst role, read-only on RAW.
# AIRFLOW: service role that runs COPY INTO (needs the warehouse, the stages and write on RAW).
# TRANSFORMER: service role that runs dbt
locals {
  roles = {
    ATLAS       = { table_privileges = ["SELECT"], schema_privileges = ["USAGE"], database_privileges = ["USAGE"] }
    AIRFLOW     = { table_privileges = ["SELECT", "INSERT", "TRUNCATE"], schema_privileges = ["USAGE", "CREATE TABLE"], database_privileges = ["USAGE"] }
    TRANSFORMER = { table_privileges = ["SELECT"], schema_privileges = ["USAGE"], database_privileges = ["USAGE", "CREATE SCHEMA"] }
  }
  role_env = { for pair in setproduct(keys(local.roles), keys(var.environments)) :
  "${pair[0]}_${pair[1]}" => { role = pair[0], env = pair[1] } }
}

resource "snowflake_account_role" "this" {
  for_each = local.roles
  name     = each.key
}

# Keep SYSADMIN on top of the hierarchy so admins can see everything the roles own.
resource "snowflake_grant_account_role" "to_sysadmin" {
  for_each         = local.roles
  role_name        = snowflake_account_role.this[each.key].name
  parent_role_name = "SYSADMIN"
}

resource "snowflake_grant_account_role" "atlas_to_admin_user" {
  role_name = snowflake_account_role.this["ATLAS"].name
  user_name = var.admin_user
}

resource "snowflake_grant_account_role" "transformer_to_admin_user" {
  role_name = snowflake_account_role.this["TRANSFORMER"].name
  user_name = var.admin_user
}

resource "snowflake_grant_privileges_to_account_role" "warehouse" {
  for_each          = local.roles
  account_role_name = snowflake_account_role.this[each.key].name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.atlas.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "integration" {
  for_each          = local.roles
  account_role_name = snowflake_account_role.this[each.key].name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "INTEGRATION"
    object_name = snowflake_storage_integration_aws.atlas_s3.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "database" {
  for_each          = local.role_env
  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = local.roles[each.value.role].database_privileges
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.env[each.value.env].name
  }
}

resource "snowflake_grant_privileges_to_account_role" "schema" {
  for_each          = local.role_env
  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = local.roles[each.value.role].schema_privileges
  on_schema {
    schema_name = snowflake_schema.raw[each.value.env].fully_qualified_name
  }
}

resource "snowflake_grant_privileges_to_account_role" "stage" {
  for_each          = local.role_env
  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = ["USAGE"]
  on_schema_object {
    object_type = "STAGE"
    object_name = snowflake_stage_external_s3.atlas_s3[each.value.env].fully_qualified_name
  }
}

resource "snowflake_grant_privileges_to_account_role" "tables_all" {
  for_each          = local.role_env
  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = local.roles[each.value.role].table_privileges
  on_schema_object {
    all {
      object_type_plural = "TABLES"
      in_schema          = snowflake_schema.raw[each.value.env].fully_qualified_name
    }
  }
}

resource "snowflake_grant_privileges_to_account_role" "tables_future" {
  for_each          = local.role_env
  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = local.roles[each.value.role].table_privileges
  on_schema_object {
    future {
      object_type_plural = "TABLES"
      in_schema          = snowflake_schema.raw[each.value.env].fully_qualified_name
    }
  }
}

# ATLAS reads everything in the database, not just RAW: dbt creates STAGING /
# INTERMEDIATE / MARTS at run time and owns them, so ATLAS needs database-wide
# grants that cover schemas which do not exist yet.
resource "snowflake_grant_privileges_to_account_role" "atlas_schemas_all" {
  for_each          = var.environments
  account_role_name = snowflake_account_role.this["ATLAS"].name
  privileges        = ["USAGE"]
  on_schema {
    all_schemas_in_database = snowflake_database.env[each.key].name
  }
}

resource "snowflake_grant_privileges_to_account_role" "atlas_schemas_future" {
  for_each          = var.environments
  account_role_name = snowflake_account_role.this["ATLAS"].name
  privileges        = ["USAGE"]
  on_schema {
    future_schemas_in_database = snowflake_database.env[each.key].name
  }
}

# Views as well as tables: the staging and intermediate layers materialise as views.
locals {
  atlas_readable_objects = { for pair in setproduct(keys(var.environments), ["TABLES", "VIEWS"]) :
  "${pair[0]}_${pair[1]}" => { env = pair[0], object_type = pair[1] } }
}

resource "snowflake_grant_privileges_to_account_role" "atlas_objects_all" {
  for_each          = local.atlas_readable_objects
  account_role_name = snowflake_account_role.this["ATLAS"].name
  privileges        = ["SELECT"]
  on_schema_object {
    all {
      object_type_plural = each.value.object_type
      in_database        = snowflake_database.env[each.value.env].name
    }
  }
}

resource "snowflake_grant_privileges_to_account_role" "atlas_objects_future" {
  for_each          = local.atlas_readable_objects
  account_role_name = snowflake_account_role.this["ATLAS"].name
  privileges        = ["SELECT"]
  on_schema_object {
    future {
      object_type_plural = each.value.object_type
      in_database        = snowflake_database.env[each.value.env].name
    }
  }
}
