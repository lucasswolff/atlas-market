with market as (
    select * from {{ source('raw','market') }}
),
deduped as (
    select *
    from market
    qualify row_number() over (partition by market_date, asset order by ingestion_datetime desc) = 1
)
select 
    asset::varchar as asset,
    asset_type::varchar as asset_type,
    currency::varchar as currency,
    market::varchar as market,
    upper(provider::varchar) as provider,
    market_date::date as market_date,
    open::float as open,
    low::float as low,
    high::float as high,
    close::float as close,
    volume::int as volume,
    ingestion_datetime::timestamp_tz as ingestion_datetime
from deduped