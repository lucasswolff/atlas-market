"""Ingest daily OHLC data for a list of stocks from Twelve Data into Parquet."""

import logging
import os
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import argparse
import pandas as pd
import sys
from twelvedata import TDClient
from twelvedata.exceptions import BadRequestError, TwelveDataError
from .utils.ingestion_utils import *

# --- Configuration -----------------------------------------------------------
ASSETS_LIST_FILE = Path("ingestion/config/assets_to_ingest.csv")
PROVIDER = 'twelve_data'

S3_BUCKET = 'atlas-market'
S3_OUTPUT_PREFIX = 'ingestion/market'

DATA_START_DATE = '1985-01-01'

INTERVAL = "1day"
TIMEZONE = "UTC"
MAX_OUTPUTSIZE = 5000 # Twelve Data's per-call maximum
MAX_API_CALLS_PER_MINUTE = 8 # Twelve Data resets on calendar minutes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

def parse_args(args):
    """ Read function arguments """
    parser = argparse.ArgumentParser()

    parser.add_argument(
            "--prod",
            action="store_true",
            help="Save files to prod/ prefix instead of dev/.",
    )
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
    return parser.parse_args(args)

def load_assets(df: pd.DataFrame) -> list[str]:
    """Read assets from a file"""
    return df['asset'].dropna().to_list()

def sleep_until_next_minute():
    """Sleep until 2s past the top of the next minute (buffer for clock skew)."""
    now = datetime.now()
    next_minute = (now + timedelta(minutes=1)).replace(second=2, microsecond=0)
    sleep_seconds = (next_minute - now).total_seconds()
    logger.info("Sleeping for %.2f seconds", sleep_seconds)
    time.sleep(sleep_seconds)


def sleep_api_call(max_api_calls_per_minute, datetime_minute, count_api_calls_minute):
    """ Sleep if max api calls limit per minute has been reached """
    if datetime_minute == datetime.now().minute:
        count_api_calls_minute += 1
    else:
        # the call that crossed the boundary is the first of the new minute
        count_api_calls_minute = 1
        datetime_minute = datetime.now().minute

    if count_api_calls_minute >= max_api_calls_per_minute:
        sleep_until_next_minute()

        count_api_calls_minute = 0
        datetime_minute = datetime.now().minute

    return datetime_minute, count_api_calls_minute


def load_twelve_data(td, asset, start_date, end_date_datetime, datetime_minute, count_api_calls_minute):
    """ Load data for an asset in chunks, respecting the api calls limit per minute """
    df_asset = pd.DataFrame()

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
            "Ingesting data from %s to %s. Ticker: %s",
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
            for attempt in range(3):
                try:
                    df = ts.as_pandas()
                    break
                except TwelveDataError as exc:
                    if '"code":429' not in str(exc) or attempt == 2:
                        raise
                    logger.warning("Rate limited (429), attempt %d/3. %s", attempt + 1, exc)
                    sleep_until_next_minute()
                    count_api_calls_minute = 0
                    datetime_minute = datetime.now().minute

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

        df_asset = pd.concat([df_asset, df])

        start_date_datetime_chunk = end_date_datetime_chunk

        datetime_minute, count_api_calls_minute = sleep_api_call(MAX_API_CALLS_PER_MINUTE, datetime_minute, count_api_calls_minute)

    return df_asset, datetime_minute, count_api_calls_minute


def main(args) -> None:
    # connect to Twelve Data
    load_dotenv()
    api_key = os.getenv("TWELVE_DATA_API_KEY")
    if not api_key:
        raise RuntimeError("TWELVE_DATA_API_KEY is not set. Check your .env file.")
    
    td = TDClient(apikey=api_key)

    # get assets list
    df_assets = pd.read_csv(ASSETS_LIST_FILE) 
    df_assets = df_assets[df_assets['provider'] == PROVIDER]
    
    # read arguments
    args = parse_args(args)

    if args.prod:
        logger.info("Saving to prod.")
        s3_prefix = 'prod/' + S3_OUTPUT_PREFIX
    else:
        logger.info("Saving to dev")
        s3_prefix = 'dev/' + S3_OUTPUT_PREFIX
        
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
        missing = sorted(set(assets) - set(assets_list))
        if missing:
            raise RuntimeError(
                f"Assets not configured for provider '{PROVIDER}': {', '.join(missing)}. "
                f"Check the provider column in {ASSETS_LIST_FILE}."
            )

    if not assets:
        raise RuntimeError(f"No assets found in {ASSETS_LIST_FILE}.")

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date_datetime = date.today()

    df_market = read_parquet_from_s3(bucket=S3_BUCKET, prefix=s3_prefix)

    start_date_dict = get_start_date_asset(
        df_market,
        DATA_START_DATE,
        provider_name=PROVIDER,
        date_column='market_date',
        asset_column='asset',
        assets=assets,
        date_adjustment=lambda dates: dates,
    )

    if df_market.empty:
        stored_closes = pd.Series(dtype=float)
    else:
        stored_closes = (df_market.sort_values('ingestion_datetime')
                    .drop_duplicates(['asset', 'market_date'], keep='last')
                    .set_index(['asset', 'market_date'])['close'])

    count_api_calls_minute = 0
    datetime_minute = datetime.now().minute

    # loop through each asset and bring data. Concat with other results
    for asset in start_date_dict:

        if backfill_ind:
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[asset]

        df, datetime_minute, count_api_calls_minute = load_twelve_data(
            td, asset, start_date, end_date_datetime, datetime_minute, count_api_calls_minute
        )

        if df.empty:
            logger.warning(
                "No data for %s from %s to %s. Skipping.",
                asset,
                start_date,
                end_date_datetime,
            )
            continue

        # check if provider rewrote history (e.g. stock split)
        # if rewrote, backfill ticker

        new_close = df['close'].get(pd.Timestamp(start_date))
        stored_close = stored_closes.get((asset, pd.Timestamp(start_date)))

        if not backfill_ind and not pd.isna(new_close) and not pd.isna(stored_close) and abs(new_close / stored_close - 1) > 0.01:
            logger.warning("History rewrite detected for %s on %s (stored %s, new %s), backfilling from %s",
                           asset, start_date, stored_close, new_close, DATA_START_DATE
            )
            df, datetime_minute, count_api_calls_minute = load_twelve_data(
                td, asset, DATA_START_DATE, end_date_datetime, datetime_minute, count_api_calls_minute
            )

        df = df.sort_values('datetime')
        df = df.reset_index().rename(columns={'datetime': 'market_date'})
        df.insert(0, 'asset', asset)

        df_concat = pd.concat([df_concat, df])

    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    df_concat = pd.merge(df_concat, df_assets, on='asset', how='left')

    # adjust date format
    df_concat['market_date'] = pd.to_datetime(df_concat['market_date'], format='%Y-%m-%d')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    # save data
    write_parquet_to_s3(df_concat, S3_BUCKET, s3_prefix, ['ingestion_date']) 
    logger.info("Done.")

if __name__ == "__main__":
    main(sys.argv[1:])