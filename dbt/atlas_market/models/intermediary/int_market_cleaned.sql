with market as (
    select * from {{ ref('stg_market') }}
),
currencies_fix as (
    select * from {{ ref('currency_normalization') }}
),
fill_nulls_open_close as (
    select 
        * exclude(open, close),
        case 
            when open is null or open <= 0 then lag(close) over (partition by asset order by market_date)
            else open 
        end as open,
        case 
            when close is null or close <= 0 then lead(open) over (partition by asset order by market_date)
            else close 
        end as close,
    from market
),
fill_nulls_low_high as (
    select 
        * exclude(low, high),
        case 
            when low is null or low <= 0 then least_ignore_nulls(open, close)
            else low
        end as low,
        case
            when high is null or high <= 0 then greatest_ignore_nulls(open, close)
            else high 
        end as high
    from fill_nulls_open_close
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
    from fill_nulls_low_high fn 
    left join currencies_fix cf on fn.currency = cf.raw_currency
)
select * 
from normalize_currencies