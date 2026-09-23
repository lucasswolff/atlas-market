import logging
import os
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import requests
import argparse
import pandas as pd
import sys
from .utils.ingestion_utils import *

# CPIAUCSL: US Consumer Price Index (US CPI)
# EFFR: Effective Federal Funds Rate. Daily and represents the effective overnight federal funds rate.
SERIES_IDS = ['CPIAUCSL','EFFR']

MACRO_MAPPING_FILE = Path("ingestion/config/macro_mapping.csv")

S3_BUCKET = 'atlas-market'
S3_OUTPUT_PREFIX = 'ingestion/macro'

DATA_START_DATE = '1985-01-01'

fred_url = "https://api.stlouisfed.org/fred/series/observations"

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
    return parser.parse_args(args)

def main(args) -> None:

    # get assets list
    df_macro_mapping = pd.read_csv(MACRO_MAPPING_FILE) 
    df_macro_mapping = df_macro_mapping[df_macro_mapping['provider'] == 'FRED']

    load_dotenv()
    api_key = os.getenv("FRED_API_KEY")  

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

    series_ids_list = SERIES_IDS

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date = date.today().isoformat()

    df_macro = read_parquet_from_s3(bucket=S3_BUCKET, prefix=s3_prefix)

    start_date_dict = get_start_date_asset(
            df_macro,
            DATA_START_DATE,
            provider_name='FRED',
            date_column='date',
            asset_column='series_id',
            assets=series_ids_list,
            date_adjustment=lambda dates: (dates - pd.DateOffset(months=2)).dt.to_period("M").dt.to_timestamp(),
    )

    # loop through each serie and bring data. Concat with other results
    for series_id in start_date_dict:
        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[series_id] 

        logger.info(
                "Ingesting data from %s to %s. Serie: %s",
                start_date, end_date, series_id,
        )

        params = {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": start_date
        }

        try:
            response = requests.get(fred_url, params=params)
            response.raise_for_status()

            data = response.json()
            df = pd.DataFrame(data["observations"])

        except requests.RequestException:
            logger.exception("Failed to fetch FRED data")
            raise

        except (ValueError, KeyError):
            logger.exception("Invalid response received from FRED")
            raise

        df = df.reset_index()
        df.insert(0, 'series_id', series_id)

        df = df[['series_id','date','value']]

        df = df.sort_values('date')

        df_concat = pd.concat([df_concat, df])

    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    df_concat = pd.merge(df_concat, df_macro_mapping, on='series_id', how='left')

    # adjust date format
    df_concat['date'] = pd.to_datetime(df_concat['date'], format='%Y-%m-%d')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    # save data
    write_parquet_to_s3(df_concat, S3_BUCKET, s3_prefix, ['ingestion_date']) 
    logger.info("Done.")

if __name__ == "__main__":
    main(sys.argv[1:])

