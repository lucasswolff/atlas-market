with market_filled as (
    select asset, currency, date_day, close, volume, is_price_filled
    from {{ ref('int_market_filled') }}
    where asset_type <> 'CURRENCY'
),
forex_rates as (
    select rate_date, currency_from, currency_to, forex_rate
    from {{ ref('int_forex_rates') }}
)
select 
    m.asset,
    m.date_day,
    m.currency as original_currency,
    max(m.close) as close,
    sum(case when f.currency_to = 'USD' then m.close*f.forex_rate end) as close_usd,
    sum(case when f.currency_to = 'BRL' then m.close*f.forex_rate end) as close_brl,
    sum(case when f.currency_to = 'EUR' then m.close*f.forex_rate end) as close_eur,
    sum(case when f.currency_to = 'GBP' then m.close*f.forex_rate end) as close_gbp,
    max(m.volume) as volume,
    max(m.is_price_filled) as is_price_filled,
    {{ dbt.current_timestamp() }} as loaded_at
from market_filled m
left join forex_rates f on m.date_day = f.rate_date and m.currency = f.currency_from
group by asset, original_currency, date_day