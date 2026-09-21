with index_mapping as (
    select * from {{ ref('inflation_index_mapping') }}
),
factors as (
    select
        series_id,
        series_date,
        case series_type
            when 'PERCENTAGE' then exp(sum(ln(1 + series_value/100)) over (
                     partition by series_id order by series_date
                     rows between unbounded preceding and current row))
            when 'INDEX' then series_value
        end as price_level
    from {{ ref('int_macro_cleaned') }}
    where series_id in ('433', 'CPIAUCSL')
),
index_cals as (
    select
        series_id,
        series_date as index_date,
        price_level,
        100 * price_level / 
            max(case when series_date = '{{ var("price_index_base_date") }}' then price_level end)
                over (partition by series_id) as price_index
    from factors
)
select 
    ic.series_id,
    im.index_name,
    im.currency,
    ic.index_date,
    ic.price_level,
    ic.price_index
from index_cals ic 
join index_mapping im on ic.series_id = im.series_id