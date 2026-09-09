with macro as (
    select * from {{ source('raw','macro') }}
),
deduped as (
    select *
    from macro
    qualify row_number() over (partition by date, series_id order by ingestion_datetime desc) = 1
)
select 
    series_id::varchar as series_id,
    name::varchar as series_name,
    upper(type::varchar) as series_type,
    market::varchar as market,
    provider::varchar as provider,
    date::date as series_date,
    value::float as series_value,
    ingestion_datetime::timestamp_tz ingestion_datetime
from deduped