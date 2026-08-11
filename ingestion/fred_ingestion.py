import logging
import os
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import requests
import argparse
import pandas as pd

# CPIAUCSL: US Consumer Price Index (US CPI)
# EFFR: Effective Federal Funds Rate. Daily and represents the effective overnight federal funds rate.
SERIES_IDS = ['CPIAUCSL','EFFR']

DATA_PATH = Path("data/macro") 
MACRO_MAPPING_FILE = Path("ingestion/macro_mapping.csv")

DATA_START_DATE = '1985-01-01'

fred_url = "https://api.stlouisfed.org/fred/series/observations"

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

    if not df_hist[df_hist['provider'] == 'FRED'].empty:
        df_hist = df_hist[df_hist['provider'] == 'FRED']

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
    df_macro = df_macro[df_macro['provider'] == 'FRED']

    load_dotenv()
    api_key = os.getenv("FRED_API_KEY")  

    # read arguments
    args = parse_args()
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
    start_date_dict = get_start_date_serie(series_ids_list)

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

    df_concat = pd.merge(df_concat, df_macro, on='series_id', how='left')

    # adjust date format
    df_concat['date'] = pd.to_datetime(df_concat['date'], format='%Y-%m-%d')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    # save data
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()

