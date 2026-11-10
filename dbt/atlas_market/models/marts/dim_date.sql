with date_spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="(select date_trunc(year, min(market_date)) from " ~ ref('int_market_cleaned') ~ ")",
        end_date="dateadd(year, 1, date_trunc(year, " ~ dbt_date.today() ~ "))"
    ) }}
),

dates as (
    select
        date_day::date as date_day,
        {{ dbt_date.today() }} as today
    from date_spine
)

select
    date_day,
    dayofweekiso(date_day) as weekday_number,
    {{ dbt_date.day_name('date_day', short=true) }} as weekday_short_name,
    {{ dbt_date.day_name('date_day', short=false) }} as weekday_long_name,
    month(date_day) as month_number,
    {{ dbt_date.month_name('date_day', short=true) }} as month_short_name,
    {{ dbt_date.month_name('date_day', short=false) }} as month_long_name,
    quarter(date_day) as quarter_number,
    year(date_day) as year_number,
    to_char(date_day, 'YYYY-MM') as year_month,
    yearofweekiso(date_day) as iso_year,
    weekiso(date_day) as iso_week_of_year,

    dayofweekiso(date_day) in (6, 7) as is_weekend,
    date_day = last_day(date_day, month) as is_month_end,
    date_day = last_day(date_day, quarter) as is_quarter_end,
    date_day = last_day(date_day, year) as is_year_end,

    date_trunc(month, date_day) = date_trunc(month, today) as is_current_month,
    date_day between date_trunc(year, today) and today as is_ytd,
    datediff(day, date_day, today) as days_ago,

    exists (select 1 from {{ ref('int_market_cleaned') }} where market_date = date_day) as is_trading_day,

    date_day = max(case when is_trading_day then date_day end) over (partition by year_number, month_number) as is_last_trading_day_of_month,
    date_day = max(case when is_trading_day then date_day end) over (partition by year_number, quarter_number) as is_last_trading_day_of_quarter,
    date_day = max(case when is_trading_day then date_day end) over (partition by year_number) as is_last_trading_day_of_year,
from dates
