"""Ingest daily OHLC data for a list of stocks from Twelve Data into Parquet."""

import logging
import os
from datetime import date, timedelta
from pathlib import Path
from dotenv import load_dotenv
import argparse
from twelvedata import TDClient
from twelvedata.exceptions import BadRequestError

# fazer arquivo semelhante para commodities
# refatorar para stocks e commodities usarem um arquivo de twelve data ingestion
    # faz sentido, ou puxar tudo com a mesma chamada?
# parametro para fazer backfill de uma stock
    # se nao tem o parametro, usa a lista. Se tiver usa eles, talvez passar como "APPL, NVDIA, ...."
    # ou checar se symbol está nos dados e se nao estiver, faz o backfill
# mudar logica para conseguir trazer mais de 5000 linhas


# --- Configuration -----------------------------------------------------------
SYMBOLS_FILE = Path("ingestion/stocks_to_ingest.txt")
OUTPUT_PATH = Path("data/stocks")

START_DATE_BACKFILL = date(2026, 6, 1)        
END_DATE_BACKFILL  = date.today() # exclusive, will get yesterday's data

START_DATE_INCREMENTAL = date.today() - timedelta(days=1)
END_DATE_INCREMENTAL = date.today()

START_DATE_INCREMENTAL = date(2026, 7, 13) - timedelta(days=1)
END_DATE_INCREMENTAL = date(2026, 7, 13)  

INTERVAL = "1day"
TIMEZONE = "UTC"
MAX_OUTPUTSIZE = 5000 # Twelve Data's per-call maximum

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

def parse_args():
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


def main() -> None:
    load_dotenv()

    api_key = os.getenv("TWELVE_DATA_API_KEY")
    if not api_key:
        raise RuntimeError("TWELVE_DATA_API_KEY is not set. Check your .env file.")
    
    args = parse_args()
    if args.backfill:
        logger.info("Running in backfill mode.")
        START_DATE, END_DATE = START_DATE_BACKFILL, END_DATE_BACKFILL
    else:
        logger.info("Running incremental load.")
        START_DATE, END_DATE = START_DATE_INCREMENTAL, END_DATE_INCREMENTAL

    if not args.symbols:
        symbols = load_symbols(SYMBOLS_FILE)
    else: 
        symbols = args.symbols

    if not symbols:
        raise RuntimeError(f"No symbols found in {SYMBOLS_FILE}.")

    logger.info(
        "Ingesting data from %s to %s. Stocks: %s",
        START_DATE, END_DATE, ", ".join(symbols),
    )

    td = TDClient(apikey=api_key)
    ts = td.time_series(
        symbol=symbols,
        interval=INTERVAL,
        start_date=START_DATE.isoformat(),
        end_date=END_DATE.isoformat(),
        outputsize=MAX_OUTPUTSIZE,
        timezone=TIMEZONE,
    )
    
    try:
        df = ts.as_pandas()        

    except BadRequestError as exc:
        if "No data is available" in str(exc):
            logger.warning(
                "No data from %s to %s, likely a non-trading day. Skipping.",
                START_DATE, END_DATE
            )
            return
        raise

    if len(symbols) > 1:
        df = df.reset_index().rename(columns={'level_0': 'stock_symbol', 'level_1': 'market_date'})
    else:
        df = df.reset_index().rename(columns={'datetime': 'market_date'})
        df.insert(0, 'stock_symbol', symbols[0])
    
    df['ingestion_date'] = date.today()

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloaded %d rows. Saving to %s", len(df), OUTPUT_PATH)
    df.to_parquet(path=OUTPUT_PATH, partition_cols=['ingestion_date'])  # TODO: partition + incremental writes
    logger.info("Done.")

if __name__ == "__main__":
    main()