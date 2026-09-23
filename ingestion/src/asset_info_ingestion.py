import logging
from datetime import datetime,date,timedelta
from pathlib import Path
import argparse
import pandas as pd
import yfinance as yf
import re
from .utils.ingestion_utils import *

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

ASSETS_LIST_FILE = Path("ingestion/config/assets_to_ingest.csv")
PROVIDER = 'yfinance'

S3_BUCKET = 'atlas-market'
S3_OUTPUT_PREFIX = 'ingestion/asset_info'
 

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
    return parser.parse_args(args)

def load_assets(df: pd.DataFrame) -> list[str]:
    """Read assets from a file"""
    return df['asset'].dropna().to_list()

def to_snake(name):
    s = re.sub(r'(.)([A-Z][a-z]+)', r'\1_\2', name)      # split before CamelWord
    s = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', s)        # split lower/digit → Upper
    return s.lower()

def main(args) -> None:
    args = parse_args(args)

    if args.prod:
        logger.info("Saving to prod.")
        s3_prefix = 'prod/' + S3_OUTPUT_PREFIX
    else:
        logger.info("Saving to dev")
        s3_prefix = 'dev/' + S3_OUTPUT_PREFIX

    # get assets list
    df_assets = pd.read_csv(ASSETS_LIST_FILE) 

    fields = ['symbol','quoteType','exchange','fullExchangeName','shortName','longName','country','sector',
          'industry','longBusinessSummary','sharesOutstanding','currency','financialCurrency',
          'lastSplitFactor','lastSplitDate']

    assets = df_assets['asset'].to_list()

    logger.info("Ingesting info data for assets")
    
    try: 
        rows = [yf.Ticker(t).info for t in assets]
        df = pd.DataFrame(rows).reindex(columns=fields)


    except Exception:
        logger.exception("Failed to download")
        raise

    # turn camel case into snake_case
    df.columns = [to_snake(c) for c in df.columns]
    df['ingestion_datetime'] = datetime.now()
    df['ingestion_date'] = date.today().isoformat() 
    
    df.to_csv('ingestion/test.csv', index=False) # change to parquet

    # save data
    write_parquet_to_s3(df, S3_BUCKET, s3_prefix, ['ingestion_date'])
    logger.info("Done.")

if __name__ == "__main__":
    main()