from pathlib import Path
import logging
import pandas as pd
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

def write_file_to_s3(local_file_path, bucket_name, s3_object_key):
    # Initialize the S3 client
    s3_client = boto3.client('s3')

    try:
        s3_client.upload_file(local_file_path, bucket_name, s3_object_key)
        logger.info(
            "Uploaded %s to s3://%s/%s",
            local_file_path, bucket_name, s3_object_key,
        )
    except:
        logger.exception(
            "Failed to upload %s to s3://%s/%s",
            local_file_path, bucket_name, s3_object_key,
        )
        raise

def write_parquet_to_s3(
        df: pd.DataFrame, 
        bucket_name: str, 
        prefix: str, 
        partition_cols: list[str],
    ) -> None:

    s3_path = f"s3://{bucket_name}/{prefix.rstrip('/')}/"

    try:
        df.to_parquet(
                path=s3_path,
                engine="pyarrow",
                partition_cols=partition_cols,
                index=False,
        )
        logger.info(
            "Uploaded df to %s",
            s3_path
        )
    except:
        logger.exception(
            "Uploaded df to %s",
            s3_path
        )
        raise

def read_file_from_s3(bucket_name, s3_object_key):

    s3_client = boto3.client('s3')
    
    try:
        response = s3_client.get_object(
            Bucket=bucket_name,
            Key=s3_object_key,
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "NoSuchKey":
            return None
        raise   

    return response

def read_parquet_from_s3(bucket: str, prefix: str) -> pd.DataFrame:

    s3_path = f"s3://{bucket}/{prefix.rstrip('/')}/"

    try:
        return pd.read_parquet(s3_path)
    
    except FileNotFoundError:
        return pd.DataFrame()
    


def get_start_date_asset(
        df: pd.DataFrame,
        DATA_START_DATE: str,
        provider_name: str,
        date_column: str,
        asset_column: str,
        assets: list,
        date_adjustment: callable
        ) -> dict: 

    """ Get min date for each asset """
    df_hist = df

    if not df_hist.empty and not df_hist[df_hist['provider'] == provider_name].empty:
        df_hist = df_hist[df_hist['provider'] == provider_name]

        min_start_date = df_hist[date_column].min().strftime("%Y-%m-%d")

        df_hist = df_hist[df_hist[asset_column].isin(assets)]

        start_date_series = (
                df_hist.groupby(asset_column)[date_column]
                .max()
            )
        start_date_series = date_adjustment(start_date_series)
        
        start_date_series = start_date_series.dt.strftime("%Y-%m-%d")
        start_date_dict = start_date_series.to_dict()

    else: 
        start_date_dict = {}
        min_start_date = DATA_START_DATE

    for asset in assets:
        if asset not in start_date_dict:
            start_date_dict[asset] = min_start_date
   
    return start_date_dict