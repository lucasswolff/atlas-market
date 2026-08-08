import logging
import os
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import requests
import argparse
import pandas as pd

# adicionar macro mapping nos dois (FRED e BCB)
# nos dados tem colunas level_0 e index, ver o que é isso 
# quebrar em 10 anos

SERIES_IDS = {
    "selic": 432, # returns daily time series
    "ipca": 433,  # returns monthly
}

DATA_PATH = Path("data/macro") 

DATA_START_DATE = '1985-01-01'

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados"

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

    if not df_hist.empty:
        min_start_date = df_hist['date'].min().strftime("%Y-%m-%d")

        start_date_series = (
            df_hist.groupby("serie_id")["date"].max()
            - pd.DateOffset(months=2)
        ).dt.to_period("M").dt.to_timestamp()
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for serie_id in series_ids:
        if serie_id not in start_date_dict:
            start_date_dict[serie_id] = min_start_date
   
    return start_date_dict


def main() -> None:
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

    series_ids_list = list(SERIES_IDS.values())

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each asset
    end_date = date.today().isoformat()
    start_date_dict = get_start_date_serie(series_ids_list)

    # loop through each serie and bring data. Concat with other results
    for serie_id in start_date_dict:
        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[serie_id] 

        start_date = '2020-01-01'

        logger.info(
                "Ingesting data from %s to %s. Serie: %s",
                start_date, end_date, serie_id,
        )

        bc_url = BASE_URL.format(series_id=serie_id)

        start_date_formated = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d/%m/%Y")
        end_date_formated = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d/%m/%Y")

        params = {
            "formato": "json",
            "dataInicial": start_date_formated,
            "dataFinal": end_date_formated,
        }

        try:
            response = requests.get(bc_url, params=params)
            response.raise_for_status()

            data = response.json()
            df = pd.DataFrame(data)

        except requests.RequestException:
            logger.exception("Failed to fetch BCB data")
            raise

        except (ValueError, KeyError):
            logger.exception("Invalid response received from BCB")
            raise

        df = df.reset_index()
        df.insert(0, 'serie_id', serie_id)

        df = df.reset_index().rename(columns={'data': 'date','valor' : 'value'})

        df = df.sort_values('date')

        # print(df) 

        df_concat = pd.concat([df_concat, df])

    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    # adjust date format
    df_concat['date'] = pd.to_datetime(df_concat['date'], format='%d/%m/%Y')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = date.today().isoformat() 

    return

    # save data
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()

