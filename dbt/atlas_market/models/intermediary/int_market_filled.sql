{{ config(materialized='incremental', unique_key=['asset','date_day'], incremental_strategy='merge') }}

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
rewrite_window as (
{% if is_incremental() %}
    select
        a.asset,
        a.asset_type,
        a.currency,
        a.provider,
        a.min_asset_date,
        dateadd(day, -7, least(coalesce(c.changed_from, t.max_date), t.max_date)) as rewrite_from
    from assets a
    cross join (select max(date_day) as max_date from {{ this }}) t
    left join (
        select asset, min(market_date) as changed_from
        from market_cleaned
        where ingestion_datetime > (select max(ingestion_datetime) from {{ this }})
        group by asset
    ) c on a.asset = c.asset
{% else %}
    select
        asset,
        asset_type,
        currency,
        provider,
        min_asset_date,
        min_asset_date as rewrite_from
    from assets
{% endif %}
),
asset_calendar as (
    select asset, asset_type, currency, provider, date_day, rewrite_from
    from trading_calendar
    cross join rewrite_window
    where date_day >= min_asset_date
        and date_day >= dateadd(day, -20, rewrite_from)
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
        mc.ingestion_datetime,
        ac.rewrite_from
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
where date_day >= rewrite_from