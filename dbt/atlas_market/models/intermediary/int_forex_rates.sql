with market as (
    select * from {{ ref('int_market_filled') }}
),
currency_mapping as (
    select * from {{ ref('currency_mapping') }}
),
trading_calendar as (
    select date_day 
    from {{ ref('int_trading_calendar') }}
    where is_trading_day
),
rates_direct_direction as (
    select
        date_day as rate_date,
        c.currency_from,
        c.currency_to,
        close as forex_rate,
        is_price_imputed as is_rate_imputed,
        is_price_filled as is_rate_filled,
        provider,
        ingestion_datetime
    from market m
    join currency_mapping c on m.asset = c.asset
    where asset_type = 'CURRENCY'
),
rates_inverse_direction as (
    select 
        rate_date,
        currency_to as currency_from,
        currency_from as currency_to,
        1/forex_rate as forex_rate,
        is_rate_imputed,
        is_rate_filled,
        provider,
        ingestion_datetime
    from rates_direct_direction
),
rates_both_directions as (
    select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, is_rate_filled, provider, ingestion_datetime
    from rates_direct_direction
    union all
    select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, is_rate_filled, provider, ingestion_datetime 
    from rates_inverse_direction
),
rates_derived as (
    select 
        a.rate_date, 
        a.currency_from, 
        b.currency_to, 
        a.forex_rate * b.forex_rate as forex_rate, 
        a.is_rate_imputed or b.is_rate_imputed as is_rate_imputed,
        a.is_rate_filled or b.is_rate_filled as is_rate_filled,
        a.provider,
        greatest(a.ingestion_datetime, b.ingestion_datetime) as ingestion_datetime
    from rates_both_directions a
    join rates_both_directions b on a.rate_date = b.rate_date and a.currency_from <> b.currency_to
    where a.currency_to = 'USD' and b.currency_from = 'USD'
),
rates_derived_filtered as (
    select d.*
    from rates_derived d
    left join rates_both_directions b on d.rate_date = b.rate_date and d.currency_to = b.currency_to and d.currency_from = b.currency_from
    where b.rate_date is null -- anti-join
),
currencies as (
    select currency_from, max(provider) as provider, max(ingestion_datetime) as ingestion_datetime
    from rates_both_directions
    group by 1
), 
rates_identity as (
    select 
        tc.date_day as rate_date,
        ar.currency_from,
        ar.currency_from as currency_to,
        1 as forex_rate,
        0::boolean as is_rate_imputed,
        0::boolean as is_rate_filled,
        provider,
        ingestion_datetime
    from currencies ar
    cross join trading_calendar tc 
)
select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, is_rate_filled, provider, ingestion_datetime
from rates_both_directions
union all
select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, is_rate_filled, provider, ingestion_datetime
from rates_derived_filtered
union all
select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, is_rate_filled, provider, ingestion_datetime 
from rates_identity

