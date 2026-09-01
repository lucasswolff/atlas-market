{% set env = 'PROD' if params.prod else 'DEV' %}
COPY INTO ATLAS_MARKET_{{ env }}.RAW.MARKET
FROM (
    SELECT
        $1:asset::STRING,
        $1:asset_type::STRING,
        $1:currency::STRING,
        $1:market::STRING,
        $1:provider::STRING,
        TO_DATE(TO_TIMESTAMP_NTZ($1:market_date::NUMBER, 6)),
        $1:open::FLOAT,
        $1:low::FLOAT,
        $1:high::FLOAT,
        $1:close::FLOAT,
        $1:volume::INT,
        TO_TIMESTAMP_NTZ($1:ingestion_datetime::NUMBER, 6)
    FROM @ATLAS_MARKET_{{ env }}.RAW.ATLAS_S3_{{ env }}/market 
)
FORCE = FALSE
;