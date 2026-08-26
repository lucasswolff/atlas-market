resource "snowflake_warehouse" "atlas" {
  name                = "ATLAS_WH"
  warehouse_size      = "XSMALL"
  warehouse_type      = "STANDARD"
  auto_suspend        = 60
  auto_resume         = true
  initially_suspended = true
  comment             = "Warehouse for atlas-market"
}
