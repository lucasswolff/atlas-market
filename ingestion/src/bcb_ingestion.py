import logging
import os
from datetime import datetime, date, timedelta
import time
from pathlib import Path
from dotenv import load_dotenv
import requests
import argparse
import pandas as pd
import sys
from .utils.ingestion_utils import *

SERIES_IDS = {
    "selic": 432, # returns daily time series
    "ipca": 433,  # returns monthly
}

MACRO_MAPPING_FILE = Path("ingestion/config/macro_mapping.csv")

S3_BUCKET = 'atlas-market'
S3_OUTPUT_PREFIX = 'ingestion/macro'

DATA_START_DATE = '2000-01-01'

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados"

MAX_RETRIES = 3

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
    df_macro_mapping = df_macro_mapping[df_macro_mapping['provider'] == 'BCB']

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

    # str to match series_id as saved in parquet, otherwise the incremental lookup never matches
    series_ids_list = [str(s) for s in SERIES_IDS.values()]

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date = datetime.today()

    df_macro = read_parquet_from_s3(bucket=S3_BUCKET, prefix=s3_prefix)

    start_date_dict = get_start_date_asset(
        df_macro,
        DATA_START_DATE,
        provider_name='BCB',
        date_column='date',
        asset_column='series_id',
        assets=series_ids_list,
        date_adjustment=lambda dates: (dates - pd.DateOffset(months=2)).dt.to_period("M").dt.to_timestamp(),
    )

    # loop through each serie and bring data. Concat with other results
    for series_id in start_date_dict:
        bc_url = BASE_URL.format(series_id=series_id)

        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[series_id] 

        start_date = datetime.strptime(start_date, "%Y-%m-%d")
        end_date_chunk = start_date

        while end_date_chunk < end_date:
            end_date_chunk = min(end_date_chunk + timedelta(days=365 * 9), end_date)

            start_date_formated = start_date.strftime("%d/%m/%Y")
            end_date_chunk_formated = end_date_chunk.strftime("%d/%m/%Y")

            logger.info(
                    "Ingesting data from %s to %s. Serie: %s",
                    start_date, end_date_chunk, series_id,
            )

            start_date_formated = start_date.strftime("%d/%m/%Y")
            end_date_chunk_formated = end_date_chunk.strftime("%d/%m/%Y")

            params = {
                "formato": "json",
                "dataInicial": start_date_formated,
                "dataFinal": end_date_chunk_formated,
            }

            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    response = requests.get(bc_url, params=params, timeout=60)
                    response.raise_for_status()

                    data = response.json()
                    df = pd.DataFrame(data)

                    break

                except (requests.RequestException, ValueError) as e:
                    if attempt == MAX_RETRIES:
                        raise
                    wait = 2 ** attempt  # 2s, 4s, 8s...
                    logger.warning("Attempt %d failed (%s), retrying in %ds", attempt, e, wait)
                    time.sleep(wait)

            df = df.rename(columns={'data': 'date','valor' : 'value'})
            df.insert(0, 'series_id', series_id)

            df['date'] = pd.to_datetime(df["date"], format="%d/%m/%Y")

            df = df.sort_values('date')

            df_concat = pd.concat([df_concat, df])

            start_date = end_date_chunk + timedelta(days=1)

    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    df_concat["series_id"] = df_concat["series_id"].astype(str)

    df_concat = pd.merge(df_concat, df_macro_mapping, on='series_id', how='left')

    # adjust date format
    df_concat['date'] = pd.to_datetime(df_concat['date'], format='%d/%m/%Y')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    # save data
    write_parquet_to_s3(df_concat, S3_BUCKET, s3_prefix, ['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main(sys.argv[1:])

