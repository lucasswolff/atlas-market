{{ config(severity='warn') }}

-- every asset should have a price (real or filled) on the latest trading day.
-- a null close there means the asset hasn't had data for more than the fill cap (5 trading days):
-- broken ingestion, renamed ticker or delisted asset
select asset, provider, date_day
from {{ ref('int_market_filled') }}
where date_day = (select max(date_day) from {{ ref('int_trading_calendar') }} where is_trading_day)
    and close is null
