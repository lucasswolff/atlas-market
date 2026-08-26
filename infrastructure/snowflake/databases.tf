resource "snowflake_database" "env" {
  for_each = var.environments

  name                           = "ATLAS_MARKET_${each.key}"
  drop_public_schema_on_creation = true
}

resource "snowflake_schema" "raw" {
  for_each = var.environments

  database = snowflake_database.env[each.key].name
  name     = "RAW"

  # Stated explicitly: the provider treats "default" != "false" and would replace the schema.
  is_transient        = "false"
  with_managed_access = "false"
}
