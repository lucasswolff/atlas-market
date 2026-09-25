with asset_info as (
    select * from {{ source('raw','asset_info') }}
),
asset_currency_override as (
    select * from {{ ref('asset_currency_override') }}
),
deduped as (
    select *
    from asset_info
    qualify row_number() over (partition by symbol order by ingestion_datetime desc) = 1
)
select 
    a.symbol as asset,
    quote_type as asset_type,
    exchange,
    full_exchange_name as exchange_name,
    short_name as asset_short_name,
    coalesce(long_name, short_name) as asset_long_name,
    country,
    sector,
    industry,
    coalesce(a.currency, o.currency) as currency,
    financial_currency,
    shares_outstanding,
    last_split_factor,
    last_split_date,
    long_business_summary as business_summary,
    ingestion_datetime
from deduped a
left join asset_currency_override o on a.symbol = o.asset