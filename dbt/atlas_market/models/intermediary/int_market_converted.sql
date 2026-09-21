with market as (
    select * from {{ ref('int_market_cleaned') }}
),
forex_rates  as (
    select * from {{ ref('int_forex_rates') }}
),
market_forex_join as (
    select 
        m.asset,
        m.asset_type,
        m.market,
        m.provider,
        m.market_date,
        m.currency as original_currency,
        coalesce(fx.currency_to, m.currency) as currency,
        case when fx.currency_to is null then 1 else forex_rate end as forex_rate,
        m.open,
        m.low,
        m.high,
        m.close,
        m.volume,
        m.ingestion_datetime
    from market m 
    left join forex_rates fx on m.market_date = fx.rate_date and m.currency = fx.currency_from
    where m.asset_type <> 'FOREX'
)
select 
    asset,
    asset_type,
    market,
    provider,
    market_date,
    original_currency,
    currency,
    forex_rate,
    open,
    low,
    high,
    close,
    open * forex_rate as open_converted,
    low * forex_rate as low_converted,
    high * forex_rate as high_converted,
    close * forex_rate as close_converted, 
    volume,
    ingestion_datetime
from market_forex_join
