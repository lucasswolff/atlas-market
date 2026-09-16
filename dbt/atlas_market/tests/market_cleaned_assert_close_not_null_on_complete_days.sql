-- can be null if the ingestion happened at the market_date (i.e. asset ingested, but not closed yet)
select
    asset,
    market_date,
    provider
from {{ ref('int_market_cleaned') }}
where close is null
  and market_date <> (select max(ingestion_datetime)::date from {{ ref('int_market_cleaned') }})