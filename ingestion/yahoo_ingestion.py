
import logging
from datetime import datetime, date, timedelta
from pathlib import Path
import argparse
import pandas as pd
import yfinance as yf

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

ASSETS_LIST_FILE = Path("ingestion/assets_to_ingest.csv")
DATA_PATH = Path("data/market")

DATA_START_DATE = '1985-01-01'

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

    if not df_hist[df_hist['provider'] == 'yfinance'].empty:
        df_hist = df_hist[df_hist['provider'] == 'yfinance']

        min_start_date = df_hist['market_date'].min().strftime("%Y-%m-%d")

        df_hist = df_hist[df_hist['asset'].isin(assets)]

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


def main() -> None:

    # get assets list
    df_assets = pd.read_csv(ASSETS_LIST_FILE) 
    df_assets = df_assets[df_assets['provider'] == 'yfinance']
    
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
    end_date = date.today().isoformat()
    start_date_dict = get_start_date_asset(assets)

    # loop through each asset and bring data. Concat with other results
    for asset in start_date_dict:
        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[asset] 

        logger.info(
            "Ingesting data from %s to %s. Stock: %s",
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

        if df.empty:
            logger.warning(
                "No data for %s from %s to %s. Skipping.",
                asset,
                start_date,
                end_date,
            )
            continue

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
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()