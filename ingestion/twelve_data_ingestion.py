"""Ingest daily OHLC data for a list of stocks from Twelve Data into Parquet."""

import logging
import os
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import argparse
import pandas as pd
from twelvedata import TDClient
from twelvedata.exceptions import BadRequestError

# criar um arquivo de yahoo, ele vai usar o .csv, puxando pelo provider


# --- Configuration -----------------------------------------------------------
ASSETS_LIST_FILE = Path("ingestion/assets_to_ingest.csv")
DATA_PATH = Path("data/assets_time_series")

DATA_START_DATE = '1985-01-01'

INTERVAL = "1day"
TIMEZONE = "UTC"
MAX_OUTPUTSIZE = 5000 # Twelve Data's per-call maximum
MAX_API_CALLS_PER_MINUTE = 8

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

def parse_args():
    """ Read function arguments """
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--backfill",
        action="store_true",
        help="Run a full backfill instead of an incremental load.",
    )
    parser.add_argument(
        "--assets",
        nargs="+",
        metavar="ASSET",
        help="Backfill these specific assets instead of reading assets_to_ingest.csv"
             "(e.g. --backfill --assets AAPL MSFT). Use with --backfill.",
    )
    return parser.parse_args()

def load_assets(df: pd.DataFrame) -> list[str]:
    """Read assets from a file"""
    return df['asset'].dropna().to_list()

def get_start_date_asset(assets: list) -> dict: 
    """ Get min date for each asset """
    df_hist = pd.read_parquet(DATA_PATH)

    if not df_hist.empty:
        min_start_date = df_hist['market_date'].min().strftime("%Y-%m-%d")

        df_hist = df_hist[df_hist['assets'].isin(assets)]

        start_date_series = df_hist.groupby('asset')['market_date'].max() + timedelta(days=1)
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for asset in assets:
        if asset not in start_date_dict:
            start_date_dict[asset] = min_start_date
   
    return start_date_dict

def sleep_api_call(max_api_calls_per_minute, datetime_minute, count_api_calls_minute):
    """ Sleep if max api calls limit per minute has been reached """
    if datetime_minute == datetime.now().minute:
        count_api_calls_minute += 1
    else:
        print('aqui no else')
        count_api_calls_minute = 0
        datetime_minute = datetime.now().minute

    if count_api_calls_minute >= max_api_calls_per_minute:
        now = datetime.now()
        next_minute = (now + timedelta(minutes=1)).replace(second=0, microsecond=0)
        sleep_seconds = (next_minute - now).total_seconds()

        print(f"Sleeping for {sleep_seconds:.2f} seconds") # remover
        time.sleep(sleep_seconds)

        count_api_calls_minute = 0
        datetime_minute = datetime.now().minute

    return datetime_minute, count_api_calls_minute


def main() -> None:
    # connect to Twelve Data
    load_dotenv()
    api_key = os.getenv("TWELVE_DATA_API_KEY")
    if not api_key:
        raise RuntimeError("TWELVE_DATA_API_KEY is not set. Check your .env file.")
    
    td = TDClient(apikey=api_key)

    # get assets list
    df_assets = pd.read_csv(ASSETS_LIST_FILE) 
    df_assets = df_assets[df_assets['provider'] == 'twelve_data']
    
    # read arguments
    args = parse_args()
    if args.backfill:
        logger.info("Running in backfill mode.")
        backfill_ind = True
    else:
        logger.info("Running incremental load.")
        backfill_ind = False

    assets_list = load_assets(df_assets)

    if not args.assets:
        assets = assets_list
    else: 
        assets = args.assets

        if not set(assets).issubset(assets_list):
            raise RuntimeError(f"Passed assets not found in {ASSETS_LIST_FILE}. Please add to the list along with its asset type")

    if not assets:
        raise RuntimeError(f"No assets found in {ASSETS_LIST_FILE}.")

    df_assets_filtered = df_assets[df_assets["asset"].isin(assets)]

    if df_assets_filtered['asset_type'].isna().sum() > 0:
        raise RuntimeError(f"Please fill the asset_type column in {ASSETS_LIST_FILE}")

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date_datetime = date.today()
    start_date_dict = get_start_date_asset(assets)

    count_api_calls_minute = 0
    datetime_minute = datetime.now().minute

    # loop through each asset and bring data. Concat with other results
    for asset in start_date_dict:
        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[asset]

        # split the api calls in calls with outputsize <= 5000 (Twelve data limit)
        # using the calendar days is a naive approach, because in a year we don't have data for holidays and weekends
        # but we stay on the safe side, given it would be harder and prone to error to account for holidays in different countries

        start_date_datetime = date.fromisoformat(start_date)
        days_diff = (end_date_datetime - start_date_datetime).days

        n_chunks = days_diff // MAX_OUTPUTSIZE + 1

        start_date_datetime_chunk = start_date_datetime

        for _ in range(0,n_chunks):

            end_date_datetime_chunk = start_date_datetime_chunk + timedelta(days=MAX_OUTPUTSIZE)

            end_date_datetime_chunk = min(end_date_datetime_chunk, end_date_datetime)
            
            logger.info(
                "Ingesting data from %s to %s. Stock: %s",
                start_date_datetime_chunk, end_date_datetime_chunk, asset,
            )

            ts = td.time_series(
                symbol=asset,
                interval=INTERVAL,
                start_date=start_date_datetime_chunk,
                end_date=end_date_datetime_chunk.isoformat(),
                outputsize=MAX_OUTPUTSIZE,
                timezone=TIMEZONE,
            )
            
            try:
                df = ts.as_pandas()        

            except BadRequestError as exc:
                if "No data is available" in str(exc):
                    logger.warning(
                        "No data for %s from %s to %s. Skipping.",
                        asset, start_date_datetime_chunk, end_date_datetime_chunk
                    )
                    start_date_datetime_chunk = end_date_datetime_chunk
                    datetime_minute, count_api_calls_minute = sleep_api_call(MAX_API_CALLS_PER_MINUTE, datetime_minute, count_api_calls_minute)
                    continue
                raise

            df = df.sort_values('datetime')
            df = df.reset_index().rename(columns={'datetime': 'market_date'})
            df.insert(0, 'asset', asset)

            df_concat = pd.concat([df_concat, df])

            start_date_datetime_chunk = end_date_datetime_chunk

            datetime_minute, count_api_calls_minute = sleep_api_call(MAX_API_CALLS_PER_MINUTE, datetime_minute, count_api_calls_minute)

    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    df_concat = pd.merge(df_concat, df_assets, on='asset', how='left')

    # adjust date format
    df_concat['market_date'] = pd.to_datetime(df_concat['market_date'], format='%Y-%m-%d')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    print(df_concat)

    # save data
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()