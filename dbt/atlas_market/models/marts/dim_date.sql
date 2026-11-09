with date_spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="(select date_trunc(year, min(market_date)) from " ~ ref('int_market_cleaned') ~ ")",
        end_date="dateadd(year, 1, date_trunc(year, current_date))"
    ) }}
)
select 
    date_day::date as date_day,
    dayofweek(date_day) as weekday,
    {{ dbt_date.day_name('date_day', short=true) }} as weekday_short_name,
    {{ dbt_date.day_name('date_day', short=false) }} as weekday_long_name,
    month(date_day) as month_number,
    {{ dbt_date.month_name('date_day', short=true) }} as month_short_name,
    {{ dbt_date.month_name('date_day', short=false) }} as month_long_name
from date_spine




