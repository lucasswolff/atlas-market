with market as (
    select * from {{ ref('stg_market') }}
),
currencies_fix as (
    select * from {{ ref('currency_normalization') }}
),
fill_nulls_open_close as (
    select 
        *,
        case 
            when open is null or open <= 0 then lag(close) over (partition by asset order by market_date)
            else open 
        end as open_filled,
        case 
            when close is null or close <= 0 then lead(open) over (partition by asset order by market_date)
            else close 
        end as close_filled
    from market
),
fill_nulls_low_high as (
    select 
        *,
        case 
            when low is null or low <= 0 then least_ignore_nulls(open_filled, close_filled)
            else low
        end as low_filled,
        case
            when high is null or high <= 0 then greatest_ignore_nulls(open_filled, close_filled)
            else high 
        end as high_filled
    from fill_nulls_open_close
),
is_imputed as (
    select 
        *,
        case 
            when open is distinct from open_filled then 1  -- is distinct from treat NULL=NULL as TRUE 
            when low is distinct from low_filled then 1
            when high is distinct from high_filled then 1
            when close is distinct from close_filled then 1 
            else 0
        end as is_price_imputed
    from fill_nulls_low_high
),
fill_null as (
    select 
        * exclude(open, low, high, close),
        open_filled as open,
        low_filled as low,
        high_filled as high,
        close_filled as close
    from is_imputed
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
        is_price_imputed,
        fn.ingestion_datetime
    from fill_null fn 
    left join currencies_fix cf on fn.currency = cf.raw_currency
)
select * 
from normalize_currencies