with market as (
    select * from {{ ref('int_market_cleaned') }}
),
currency_mapping as (
    select * from {{ ref('currency_mapping') }}
),
rates_direct_direction as (
    select 
        market_date as rate_date,
        c.currency_from,
        c.currency_to,
        close as forex_rate,
        is_price_imputed as is_rate_imputed,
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
        provider,
        ingestion_datetime
    from rates_direct_direction
),
rates_both_directions as (
    select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, provider, ingestion_datetime
    from rates_direct_direction
    union all
    select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, provider, ingestion_datetime 
    from rates_inverse_direction
),
rates_identify as (
    select distinct 
        rate_date, 
        currency_from,
        currency_from as currency_to,
        1 as forex_rate,
        0 as is_rate_imputed,
        max(provider) as provider,
        max(ingestion_datetime) as ingestion_datetime
    from rates_both_directions
    group by 1,2,3,4,5
)
select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, provider, ingestion_datetime
from rates_both_directions
union all
select rate_date, currency_from, currency_to, forex_rate, is_rate_imputed, provider, ingestion_datetime 
from rates_identify

