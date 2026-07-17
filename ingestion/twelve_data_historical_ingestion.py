"""Ingest daily OHLC data for a list of stocks from Twelve Data into Parquet."""

import logging
import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from twelvedata import TDClient

# fazer arquivo semelhante para commodities
# refatorar para stocks e commodities usarem um arquivo de twelve data ingestion
# fazer incremental
# parametro para fazer backfill de uma stock
# ver se ele ta trazendo a data de ontem (talvez nao seja inclusivo, entao mudar para só date.today())


# --- Configuration -----------------------------------------------------------
SYMBOLS_FILE = Path("ingestion/stocks_to_ingest.txt")
OUTPUT_PATH = Path("data/stocks")
START_DATE = date(2026, 6, 1)         # TODO: replace with last incremental date
END_DATE = date.today() # exclusive, will get yesterday's data
INTERVAL = "1day"
TIMEZONE = "UTC"
MAX_OUTPUTSIZE = 5000                  # Twelve Data's per-call maximum

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


def load_symbols(path: Path) -> list[str]:
    """Read tickers from a file, one per line, ignoring blank lines."""
    with path.open() as f:
        return [line.strip() for line in f if line.strip()]


def main() -> None:
    load_dotenv()

    api_key = os.getenv("TWELVE_DATA_API_KEY")
    if not api_key:
        raise RuntimeError("TWELVE_DATA_API_KEY is not set. Check your .env file.")

    symbols = load_symbols(SYMBOLS_FILE)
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
    df = ts.as_pandas()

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