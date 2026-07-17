Main Sources
- Stocks time series: Twelve Data
- Exchange rate time series: Twelve Data
- Stocks dim: yfinance (need data cleaning to match Twelve data symbols)
- Commodities: Twelve Data
- Macroeconomics: 
    - FRED (US): CPIAUCSL, FEDFUNDS
    - BC (Brazil): Selic, IPCA (tunr into index)

Reconcilation
- Once a week reconcile stock price and exchange rage
- Stock: yfinance
- Exchange rate: Frankfurter API


Stocks dim: 
- use yfinance data.info, create a seed to match yfinance ticker with Twelve Data
- fields: country, city, website, industry, sector, longBusinessSummary, fullTimeEmployees, 
 
Data ingestion
1) Save the data as json in s3 (landing/)
2) Second step that converts into parquet (raw/)
- First day: ingest historical; incremental: get today's data
- allow backfill
- I'll need to have a catchup in Airflow in case the job fails
- Later, create another pipeline for hourly data. This will be overwritten everyday