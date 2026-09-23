from datetime import datetime
from airflow import DAG
from airflow.sdk import Param
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from ingestion.assets import asset_info

with DAG(
    dag_id="copy_asset_info_into_snowflake",
    start_date=datetime(2026, 8, 1),
    schedule=(asset_info),
    catchup=False,
    template_searchpath="/opt/airflow/sql",
    params={
    "prod": Param(True, type="boolean", description="Copy prod stage into PROD db; uncheck for dev"),
    },
) as dag:

    create_asset_info_table = SQLExecuteQueryOperator(
        task_id="create_asset_info_table",
        conn_id="snowflake_connection_atlas",  
        sql="create_raw_asset_info_table.sql",
    )

    copy_asset_info = SQLExecuteQueryOperator(
        task_id="copy_asset_info",
        conn_id="snowflake_connection_atlas",
        sql="copy_into_raw_asset_info.sql",
    )

    create_asset_info_table >> copy_asset_info
