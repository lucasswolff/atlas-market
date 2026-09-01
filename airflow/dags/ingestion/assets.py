from airflow.sdk import Asset

market_yahoo = Asset("s3://atlas-market/ingestion/market/yahoo")
market_twelve_data = Asset("s3://atlas-market/ingestion/market/twelve_data")
