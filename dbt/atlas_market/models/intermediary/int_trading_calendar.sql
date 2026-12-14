{{ config(materialized='table') }}

with date_spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="(select date_trunc(year, min(market_date)) from " ~ ref('int_market_cleaned') ~ ")",
        end_date="(select dateadd(day, 1, max(market_date)) from " ~ ref('int_market_cleaned') ~ ")"
    ) }}
)
select
    date_day::date as date_day,
    exists (select 1 from {{ ref('int_market_cleaned') }} where market_date = date_day) as is_trading_day
from date_spine
