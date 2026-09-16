-- can be null if the ingestion happened at the forex_date (i.e. rate ingested, but not closed yet)
select
    currency_from,
    currency_to,
    rate_date,
    provider
from {{ ref('int_forex_rates') }}
where forex_rate is null
  and rate_date <> (select max(ingestion_datetime)::date from {{ ref('int_forex_rates') }})