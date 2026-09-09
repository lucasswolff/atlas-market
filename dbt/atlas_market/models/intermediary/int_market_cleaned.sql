with market as (
    select * from {{ ref('stg_market') }}
),
currencies_fix as (
    select * from {{ ref('currency_normalization') }}
),
fill_nulls as (
    select 
        * exclude(open, low, high, close),
        coalesce(
            open,
            lag(close) over (partition by asset, market, provider, currency order by market_date)
        ) as open,
        coalesce(low, least(open, close)) as low,
        coalesce(high, greatest(open, close)) as high,
        coalesce(
            close,
            lead(open) over (partition by asset, market, provider, currency order by market_date)
        ) as close
    from market
),
normalize_currencies as (
    select 
        fn.asset,
        fn.asset_type,
        coalesce(cf.currency,fn.currency) as currency,
        fn.market,
        fn.provider,
        fn.market_date,
        fn.open * coalesce(cf.price_multiplier, 1) as open,
        fn.low * coalesce(cf.price_multiplier, 1) as low,
        fn.high * coalesce(cf.price_multiplier, 1) as high,
        fn.close * coalesce(cf.price_multiplier, 1) as close,
        fn.volume,
        fn.ingestion_datetime
    from fill_nulls fn 
    left join currencies_fix cf on fn.currency = cf.raw_currency
)
select * 
from normalize_currencies