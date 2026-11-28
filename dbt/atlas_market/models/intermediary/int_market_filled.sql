{{ config(materialized='table') }}

with market_cleaned as (
    select * from {{ ref('int_market_cleaned') }}
),
trading_calendar as (
    select * from {{ ref('int_trading_calendar') }}
),
assets as (
    select asset, asset_type, currency, provider, min(market_date) as min_asset_date
    from market_cleaned
    group by 1,2,3,4
),
asset_calendar as (
    select asset, asset_type, currency, provider, date_day
    from trading_calendar
    cross join assets
    where date_day >= min_asset_date 
        and is_trading_day
),
asset_all_days as (
    select 
        ac.asset,
        ac.asset_type,
        ac.currency,
        ac.provider,
        ac.date_day,
        mc.open,
        mc.low,
        mc.high,
        mc.close,
        mc.volume,
        mc.is_price_imputed,
        mc.asset is null as is_price_filled,
        mc.ingestion_datetime
    from asset_calendar ac
    left join market_cleaned mc on ac.date_day = mc.market_date and ac.asset = mc.asset
),
last_day as (
    select 
        *,
        last_value(close) ignore nulls over (
            partition by asset order by date_day
            rows between 5 preceding and 1 preceding
        ) as last_day_close,
        last_value(ingestion_datetime) ignore nulls over (
            partition by asset order by date_day
            rows between 5 preceding and 1 preceding
        ) as last_day_ingestion_dt
    from asset_all_days
)
select 
    asset,
    asset_type,
    currency,
    provider,
    date_day,
    coalesce(open, last_day_close) as open,
    coalesce(low, last_day_close) as low,
    coalesce(high, last_day_close) as high,
    coalesce(close, last_day_close) as close,
    coalesce(volume, 0) as volume,
    coalesce(is_price_imputed, 0)::boolean as is_price_imputed,
    is_price_filled,
    coalesce(ingestion_datetime, last_day_ingestion_dt) as ingestion_datetime
from last_day