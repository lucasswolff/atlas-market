with macro as (
    select * from {{ ref('stg_macro') }}
),
fill_method as (
    select * from {{ ref('index_fill_null_method') }}
),
interpolation as (
    select
        *,
        last_value(series_value ignore nulls) over (
            partition by series_id order by series_date
            rows between unbounded preceding and 1 preceding) as prev_value,
        last_value(case when series_value is not null then series_date end ignore nulls) over (
            partition by series_id order by series_date
            rows between unbounded preceding and 1 preceding) as prev_date,
        first_value(series_value ignore nulls) over (
            partition by series_id order by series_date
            rows between 1 following and unbounded following) as next_value,
        first_value(case when series_value is not null then series_date end ignore nulls) over (
            partition by series_id order by series_date
            rows between 1 following and unbounded following) as next_date,
        prev_value + (next_value - prev_value) 
            * (datediff(day, prev_date, series_date)::float 
            / nullif(datediff(day, prev_date, next_date), 0)) as interpolated_value
    from macro
),
fill_null as (
    select 
        i.* exclude(series_value), 
        case 
            when series_value is null and fm.fill_method = 'forward' then prev_value
            when series_value is null and fm.fill_method = 'interpolate' then interpolated_value
            else series_value
        end as series_value_filled,
        case
            when series_value is distinct from series_value_filled then 1
            else 0
        end as is_series_value_imputed
    from interpolation i 
    left join fill_method fm on i.series_id = fm.series_id
)
select 
    series_id,
    series_name,
    series_type,
    market,
    provider,
    series_date,
    series_value_filled as series_value,
    is_series_value_imputed,
    ingestion_datetime
from fill_null