{{ config(severity='warn') }}

-- a non-USD pair (A->B) should be close to A->USD * USD->B on the same date.
-- providers close at slightly different times, so small gaps are expected - big ones usually mean a bad tick in one leg.
-- derived rows are A->USD * USD->B by construction, so they always pass.
with rates as (
    select * from {{ ref('int_forex_rates') }}
)
select
    ab.rate_date,
    ab.currency_from,
    ab.currency_to,
    ab.forex_rate,
    a_usd.forex_rate * usd_b.forex_rate as cross_rate,
    ab.forex_rate / (a_usd.forex_rate * usd_b.forex_rate) - 1 as pct_diff
from rates ab
join rates a_usd
    on a_usd.rate_date = ab.rate_date
    and a_usd.currency_from = ab.currency_from
    and a_usd.currency_to = 'USD'
join rates usd_b
    on usd_b.rate_date = ab.rate_date
    and usd_b.currency_from = 'USD'
    and usd_b.currency_to = ab.currency_to
where ab.currency_from not in (ab.currency_to, 'USD')
    and ab.currency_to <> 'USD'
    and abs(ab.forex_rate / (a_usd.forex_rate * usd_b.forex_rate) - 1) > 0.05
