with market_filled as (
    select asset, currency, date_day, close, volume, is_price_filled
    from {{ ref('int_market_filled') }}
    where asset_type <> 'CURRENCY'
),
forex_rates as (
    select rate_date, currency_from, currency_to, forex_rate
    from {{ ref('int_forex_rates') }}
),
inflation_factors as (
    -- multiply a price from index_date by inflation_factor to get it in money of the latest index month
    select
        currency,
        index_date,
        max(index_date) over (partition by currency) as latest_index_date,
        last_value(price_level) over (
            partition by currency order by index_date
            rows between unbounded preceding and unbounded following) / price_level as inflation_factor
    from {{ ref('int_inflation_index') }}
),
market_converted as (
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
        max(m.is_price_filled) as is_price_filled
    from market_filled m
    left join forex_rates f on m.date_day = f.rate_date and m.currency = f.currency_from
    group by asset, original_currency, date_day
)
-- months after the latest index month match the latest month (factor 1): the price is already in today's money.
-- currencies without an inflation index (EUR, GBP) match nothing, so their real close is null
select
    mc.*,
    mc.close * fo.inflation_factor as close_real,
    mc.close_usd * fu.inflation_factor as close_usd_real,
    mc.close_brl * fb.inflation_factor as close_brl_real,
    {{ dbt.current_timestamp() }} as loaded_at
from market_converted mc
left join inflation_factors fo
    on fo.currency = mc.original_currency
    and fo.index_date = least(date_trunc('month', mc.date_day), fo.latest_index_date)
left join inflation_factors fu
    on fu.currency = 'USD'
    and fu.index_date = least(date_trunc('month', mc.date_day), fu.latest_index_date)
left join inflation_factors fb
    on fb.currency = 'BRL'
    and fb.index_date = least(date_trunc('month', mc.date_day), fb.latest_index_date)
