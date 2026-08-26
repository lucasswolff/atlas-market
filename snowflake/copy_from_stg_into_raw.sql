USE ROLE SYSADMIN;
USE SCHEMA ATLAS_MARKET_DEV.RAW;

CREATE OR REPLACE TABLE ATLAS_MARKET_DEV.RAW.MARKET (
    ASSET STRING,
    ASSET_TYPE STRING,
    CURRENCY STRING,
    MARKET STRING,
    PROVIDER STRING,
    MARKET_DATE DATE,
    OPEN FLOAT,
    LOW FLOAT,
    HIGH FLOAT,
    CLOSE FLOAT,
    VOLUME INT,
    INGESTION_DATETIME DATETIME
);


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
FROM @atlas_s3_dev/market
limit 10
;



COPY INTO ATLAS_MARKET_DEV.RAW.MARKET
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
    FROM @atlas_s3_dev/market
);


CREATE OR REPLACE TABLE ATLAS_MARKET_DEV.RAW.MACRO (
    SERIES_ID STRING,
    NAME STRING,
    TYPE STRING,
    MARKET STRING,
    PROVIDER STRING,
    DATE DATE,
    VALUE FLOAT,
    INGESTION_DATETIME DATETIME
);


SELECT 
    $1:series_id::STRING,
    $1:name::STRING,
    $1:type::STRING,
    $1:market::STRING,
    $1:provider::STRING,
    TO_DATE(TO_TIMESTAMP_NTZ($1:date::NUMBER, 6)),
    TRY_TO_DOUBLE($1:value::STRING) AS value,
    TO_TIMESTAMP_NTZ($1:ingestion_datetime::NUMBER, 6)
FROM @atlas_s3_dev/macro
limit 10
;


COPY INTO ATLAS_MARKET_DEV.RAW.MACRO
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
    FROM @atlas_s3_dev/macro
);

SELECT * 
FROM ATLAS_MARKET_DEV.RAW.MACRO
WHERE SERIES_ID = 'CPIAUCSL'
    AND DATE = '2025-10-01'
    
