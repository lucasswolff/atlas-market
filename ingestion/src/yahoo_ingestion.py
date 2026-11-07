import logging
from datetime import datetime, date
from pathlib import Path
import argparse
import pandas as pd
import sys
import yfinance as yf
from .utils.ingestion_utils import *

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

ASSETS_LIST_FILE = Path("ingestion/config/assets_to_ingest.csv")
PROVIDER = 'yfinance'

S3_BUCKET = 'atlas-market'
S3_OUTPUT_PREFIX = 'ingestion/market'

DATA_START_DATE = '1985-01-01'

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

def load_yfinance_data(asset, start_date, end_date):
    logger.info(
                "Ingesting data from %s to %s. Ticker: %s",
                start_date, end_date, asset,
    )
    
    try: 
        df = yf.download(
            tickers=asset,
            start=start_date,
            end=end_date,
            progress=False,
            auto_adjust=False,
        )
    except Exception:
        logger.exception("Failed to download %s", asset)
        raise

    return df

def main(args) -> None:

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
    end_date = date.today().isoformat()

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


    # loop through each asset and bring data. Concat with other results
    for asset in start_date_dict:

        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[asset] 

        df = load_yfinance_data(asset, start_date, end_date)

        if df.empty:
            logger.warning(
                "No data for %s from %s to %s. Skipping.",
                asset,
                start_date,
                end_date,
            )
            continue

        # check if provider rewrote history (e.g. stock split)
        # if rewrote, backfill ticker
        
        new_close = df[("Close", asset)].get(pd.Timestamp(start_date))
        stored_close = stored_closes.get((asset, pd.Timestamp(start_date)))

        if not backfill_ind and not pd.isna(new_close) and not pd.isna(stored_close) and abs(new_close / stored_close - 1) > 0.01:
            logger.warning("History rewrite detected for %s on %s (stored %s, new %s), backfilling from %s", 
                           asset, start_date, stored_close, new_close, DATA_START_DATE
            )
            df = load_yfinance_data(asset, DATA_START_DATE, end_date)

        df.columns = df.columns.droplevel(1)
        df.columns.name = None
        
        df = df.reset_index().rename(columns={
                                     'Date' : 'market_date',
                                     'Open' : 'open',
                                     'Close': 'close',
                                     'Low'  : 'low',
                                     'High': 'high',
                                     'Volume': 'volume'
                                    })
        df.insert(0, 'asset', asset)
        
        df = df[['asset','market_date','open','high','low','close','volume']]
        df["market_date"] = df["market_date"].astype("datetime64[us]")

        df = df.sort_values('market_date')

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