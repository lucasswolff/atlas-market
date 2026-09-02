{% set env = 'PROD' if params.prod else 'DEV' %}
COPY INTO ATLAS_MARKET_{{ env }}.RAW.MACRO
FROM (
    SELECT
        $1:series_id::STRING,
        $1:name::STRING,
        $1:type::STRING,
        $1:market::STRING,
        $1:provider::STRING,
        TO_DATE(TO_TIMESTAMP_NTZ($1:date::NUMBER, 6)),
        TRY_TO_DOUBLE($1:value::STRING),
        TO_TIMESTAMP_NTZ($1:ingestion_datetime::NUMBER, 6)
    FROM @ATLAS_MARKET_{{ env }}.RAW.ATLAS_S3_{{ env }}/macro 
)
FORCE = FALSE
;

