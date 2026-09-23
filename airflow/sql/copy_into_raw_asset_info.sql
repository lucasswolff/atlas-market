{% set env = 'PROD' if params.prod else 'DEV' %}
COPY INTO ATLAS_MARKET_{{ env }}.RAW.ASSET_INFO
FROM (
    SELECT
        $1:symbol::STRING,
        $1:quote_type::STRING,
        $1:exchange::STRING,
        $1:full_exchange_name::STRING,
        $1:short_name::STRING,
        $1:long_name::STRING,
        $1:country::STRING,
        $1:sector::STRING,
        $1:industry::STRING,
        $1:long_business_summary::STRING,
        $1:shares_outstanding::INT,
        $1:currency::STRING,
        $1:financial_currency::STRING,
        $1:last_split_factor::STRING,
        TO_DATE(TO_TIMESTAMP_NTZ($1:last_split_date::NUMBER, 0)),
        TO_TIMESTAMP_NTZ($1:ingestion_datetime::NUMBER, 6)
    FROM @ATLAS_MARKET_{{ env }}.RAW.ATLAS_S3_{{ env }}/asset_info 
)
FORCE = FALSE
;