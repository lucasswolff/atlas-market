import pandas as pd
from pathlib import Path


def get_start_date_asset(
        DATA_PATH: Path,
        DATA_START_DATE: str,
        provider_name: str,
        date_column: str,
        asset_column: str,
        assets: list,
        date_adjustment: callable
        ) -> dict: 

    """ Get min date for each asset """
    df_hist = pd.read_parquet(DATA_PATH)

    if not df_hist[df_hist['provider'] == provider_name].empty:
        df_hist = df_hist[df_hist['provider'] == provider_name]

        min_start_date = df_hist[date_column].min().strftime("%Y-%m-%d")

        df_hist = df_hist[df_hist[asset_column].isin(assets)]

        start_date_series = (
                df_hist.groupby(asset_column)[date_column]
                .max()
            )
        start_date_series = date_adjustment(start_date_series)
        
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for asset in assets:
        if asset not in start_date_dict:
            start_date_dict[asset] = min_start_date
   
    return start_date_dict