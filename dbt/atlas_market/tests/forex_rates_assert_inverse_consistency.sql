-- A->B * B->A must be 1 on every date
select
    a.rate_date,
    a.currency_from,
    a.currency_to,
    a.forex_rate,
    b.forex_rate as inverse_forex_rate,
    a.forex_rate * b.forex_rate as product
from {{ ref('int_forex_rates') }} a
join {{ ref('int_forex_rates') }} b
    on a.rate_date = b.rate_date
    and a.currency_from = b.currency_to
    and a.currency_to = b.currency_from
where abs(a.forex_rate * b.forex_rate - 1) > 0.000001
