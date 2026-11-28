-- every pair must have a rate on every trading day, from its first rate_date to the last trading day
with rates as (
    select * from {{ ref('int_forex_rates') }}
),
trading_days as (
    select date_day
    from {{ ref('int_trading_calendar') }}
    where is_trading_day
),
pairs as (
    select currency_from, currency_to, min(rate_date) as first_rate_date
    from rates
    group by 1, 2
),
expected as (
    select p.currency_from, p.currency_to, td.date_day as rate_date
    from pairs p
    join trading_days td on td.date_day >= p.first_rate_date
)
select e.currency_from, e.currency_to, e.rate_date
from expected e
left join rates r
    on r.rate_date = e.rate_date
    and r.currency_from = e.currency_from
    and r.currency_to = e.currency_to
where r.rate_date is null
