with market as (
    select * from {{ ref('int_market_cleaned') }}
),
currency_mapping as (
    select * from {{ ref('currency_mapping') }}
)
select 
    m.asset,
    provider,
    market_date as rate_date,
    c.currency_from,
    c.currency_to,
    close as forex_rate,
    is_price_imputed as is_rate_imputed,
    ingestion_datetime
from market m
join currency_mapping c on m.asset = c.asset
where asset_type = 'FOREX'