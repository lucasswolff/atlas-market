{{ config(severity='warn') }}

-- forex rarely moves more than 20% in a day - a jump usually means a bad tick or a mis-scaled quote (e.g. GBp vs GBP)
with changes as (
    select
        rate_date,
        currency_from,
        currency_to,
        forex_rate,
        lag(forex_rate) over (partition by currency_from, currency_to order by rate_date) as previous_forex_rate
    from {{ ref('int_forex_rates') }}
)
select
    rate_date,
    currency_from,
    currency_to,
    previous_forex_rate,
    forex_rate,
    forex_rate / previous_forex_rate - 1 as pct_change
from changes
where abs(forex_rate / previous_forex_rate - 1) > 0.2
