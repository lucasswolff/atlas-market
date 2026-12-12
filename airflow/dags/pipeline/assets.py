from airflow.sdk import Asset


#### INGESTION TO S3
market_yahoo = Asset("market_yahoo")
market_twelve_data = Asset("market_twelve_data")

macro_fred = Asset("macro_fred")
macro_bcb = Asset("macro_bcb")

asset_info = Asset("asset_info")

#### COPY TO SNOWFLAKE
snowflake_market = Asset("snowflake_market")
snowflake_macro = Asset("snowflake_macro")
snowflake_asset = Asset("snowflake_asset")