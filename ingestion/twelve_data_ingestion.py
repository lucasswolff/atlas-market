"""Ingest daily OHLC data for a list of stocks from Twelve Data into Parquet."""

import logging
import os
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import argparse
import pandas as pd
from twelvedata import TDClient
from twelvedata.exceptions import BadRequestError

# mudar logica para conseguir trazer mais de 5000 linhas
    # quebrei um loops de n_chunks
    # ver com a melhor forma de difinir start_date e end_date em cada chamada
    # talvez denifir isso antes do loop (e.g. loop1: 2005-01-01  + 5000, loop2...)
# fazer arquivo semelhante para commodities?
    # acho que nao precisa, mas como vou flaggar se é stock ou commoditie?
    # duas opções: mapping (dbt seed) ou dois arquivos diferentes
# do jeito que está, se usarmos --symbols sem adicionar no txt ele começa a puxar os dados no incremental
    # adicionar esse symbol na lista ou levantar um erro?
# pedir pro claude code avaliar, buscar falhas, sugerir melhorias 


# --- Configuration -----------------------------------------------------------
SYMBOLS_FILE = Path("ingestion/stocks_to_ingest.txt")
DATA_PATH = Path("data/stocks")

DATA_START_DATE = '2005-01-01'

INTERVAL = "1day"
TIMEZONE = "UTC"
MAX_OUTPUTSIZE = 5000 # Twelve Data's per-call maximum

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
        "--symbols",
        nargs="+",
        metavar="SYMBOL",
        help="Backfill these specific symbols instead of reading stocks_to_ingest.txt "
             "(e.g. --backfill --symbols AAPL MSFT). Use with --backfill.",
    )
    return parser.parse_args()

def load_symbols(path: Path) -> list[str]:
    """Read tickers from a file, one per line, ignoring blank lines."""
    with path.open() as f:
        return [line.strip() for line in f if line.strip()]

def get_start_date_symbol(symbols: list) -> dict: 
    """ Get min date for each symbol """
    df_hist = pd.read_parquet(DATA_PATH)

    if not df_hist.empty:
        min_start_date = df_hist['market_date'].min().strftime("%Y-%m-%d")

        start_date_series = df_hist.groupby('stock_symbol')['market_date'].max() + timedelta(days=1)
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for symbol in symbols:
        if symbol not in start_date_dict:
            start_date_dict[symbol] = min_start_date
   
    return start_date_dict

def main() -> None:
    # connect to Twelve Data
    load_dotenv()
    api_key = os.getenv("TWELVE_DATA_API_KEY")
    if not api_key:
        raise RuntimeError("TWELVE_DATA_API_KEY is not set. Check your .env file.")
    
    td = TDClient(apikey=api_key)
    
    # read arguments
    args = parse_args()
    if args.backfill:
        logger.info("Running in backfill mode.")
        backfill_ind = True
    else:
        logger.info("Running incremental load.")
        backfill_ind = False

    if not args.symbols:
        symbols = load_symbols(SYMBOLS_FILE)
    else: 
        symbols = args.symbols

    if not symbols:
        raise RuntimeError(f"No symbols found in {SYMBOLS_FILE}.")

    # empty dataframe
    df_concat = pd.DataFrame()

    # parameters for api. start_date is the min data of each symbol
    end_date_datetime = date.today()
    start_date_dict = get_start_date_symbol(symbols)

    # loop through each symbol and bring data. Concat with other results
    for symbol in start_date_dict:
        if backfill_ind: 
            start_date = DATA_START_DATE
        else:
            start_date = start_date_dict[symbol]

        # split the api calls in calls with outputsize <= 5000 (Twelve data limit)
        # using the calendar days is a naive approach, because in a year we don't have data for holidays and weekends
        # but we stay on the safe side, given it would be harder and prone to error to account for holidays in different countries

        start_date_datetime = date.fromisoformat(start_date)
        days_diff = (end_date_datetime - start_date_datetime).days

        n_chunks = days_diff // MAX_OUTPUTSIZE + 1

        start_date_datetime_chunk = start_date_datetime

        for chunk in range(0,n_chunks):

            end_date_datetime_chunk = start_date_datetime_chunk + timedelta(days=MAX_OUTPUTSIZE)

            end_date_datetime_chunk = min(end_date_datetime_chunk, end_date_datetime)
            
            logger.info(
                "Ingesting data from %s to %s. Stock: %s",
                start_date_datetime_chunk, end_date_datetime_chunk, symbol,
            )

            ts = td.time_series(
                symbol=symbol,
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
                        "No data for %s from %s to %s, likely a non-trading day. Skipping.",
                        symbol, start_date_datetime_chunk, end_date_datetime_chunk
                    )
                    continue
                raise

            df = df.sort_values('market_date')
            df = df.reset_index().rename(columns={'datetime': 'market_date'})
            df.insert(0, 'stock_symbol', symbol)

            df_concat = pd.concat([df_concat, df])

            start_date_datetime_chunk = end_date_datetime_chunk


    if df_concat.empty:
        logger.warning("No data to be inserted")
        return

    # adjust date format
    df_concat['market_date'] = pd.to_datetime(df_concat['market_date'], format='%Y-%d-%m')
    df_concat['ingestion_datetime'] = datetime.now()
    df_concat['ingestion_date'] = pd.to_datetime(date.today())

    # save data
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df_concat), DATA_PATH)
    df_concat.to_parquet(path=DATA_PATH, partition_cols=['ingestion_date'])  
    logger.info("Done.")

if __name__ == "__main__":
    main()