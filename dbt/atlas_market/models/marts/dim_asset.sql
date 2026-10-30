with snp_asset as (
    select * from {{ ref('snp_asset_info') }}
)
select
    asset,
    asset_type,
    exchange,
    exchange_name,
    asset_short_name,
    asset_long_name,
    country,
    sector,
    industry,
    currency,
    financial_currency,
    last_split_factor,
    last_split_date,
    business_summary,
    dbt_valid_from as valid_from
from snp_asset
where dbt_valid_to is null