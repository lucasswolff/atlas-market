import logging
import os
from datetime import datetime, date, timedelta
import time
from pathlib import Path
from dotenv import load_dotenv
import requests
import argparse
import pandas as pd

# refatorar codigo, tem coisa tipo get_start_date_serie que estou fazendo em todos os arquivos

SERIES_IDS = {
    "selic": 432, # returns daily time series
    "ipca": 433,  # returns monthly
}

DATA_PATH = Path("data/macro")
MACRO_MAPPING_FILE = Path("ingestion/macro_mapping.csv")

DATA_START_DATE = '2000-01-01'

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados"

MAX_RETRIES = 3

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
    return parser.parse_args()


def get_start_date_serie(series_ids: list) -> dict: 
    """ Get min date for each asset """
    df_hist = pd.read_parquet(DATA_PATH)
    
    if not df_hist[df_hist['provider'] == 'BCB'].empty:
        df_hist = df_hist[df_hist['provider'] == 'BCB']

        min_start_date = df_hist['date'].min().strftime("%Y-%m-%d")

        start_date_series = (
            df_hist.groupby("series_id")["date"].max()
            - pd.DateOffset(months=2)
        ).dt.to_period("M").dt.to_timestamp()
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for series_id in series_ids:
        if series_id not in start_date_dict:
            start_date_dict[series_id] = min_start_date
   
    return start_date_dict


def main() -> None:
    # get assets list
    df_macro = pd.read_csv(MACRO_MAPPING_FILE) 
    df_macro = df_macro[df_macro['provider'] == 'BCB']

    # read arguments
    args = parse_args()
    if args.backfill:
        logger.info("Running in backfill mode.")
        backfill_ind = True
    else:
        logger.info("Running incremental load.")
        backfill_ind = False

    series_ids_list = list(SERIES_IDS.values())

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date = datetime.today()
    start_date_dict = get_start_date_serie(series_ids_list)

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

    df_concat = pd.merge(df_concat, df_macro, on='series_id', how='left')

    # adjust date format
    df_concat['date'] = pd.to_datetime(df_concat['date'], format='%d/%m/%Y')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    # save data
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()

