import sys

from .src import twelve_data_ingestion, yahoo_ingestion, fred_ingestion, bcb_ingestion, asset_info_ingestion

pipelines = {
    "twelve_data": twelve_data_ingestion.main,
    "yahoo": yahoo_ingestion.main,
    "fred": fred_ingestion.main,
    "bcb": bcb_ingestion.main,
    "asset_info": asset_info_ingestion.main,
}

pipeline = sys.argv[1]
pipelines[pipeline](sys.argv[2:])