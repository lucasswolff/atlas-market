from datetime import datetime
from airflow import DAG
from airflow.sdk import Param
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from ingestion.assets import market_yahoo, market_twelve_data


# ler o que o Claudinho falou, entender pq fazer assim ou se da pra fazer com um trigger

with DAG(
    dag_id="copy_market_into_snowflake",
    start_date=datetime(2026, 8, 1),
    schedule=[market_yahoo, market_twelve_data],
    catchup=False,
    template_searchpath="/opt/airflow/sql",
    params={
    "prod": Param(True, type="boolean", description="Copy prod stage into PROD db; uncheck for dev"),
    },
) as dag:

    create_market_table = SQLExecuteQueryOperator(
        task_id="create_market_table",
        conn_id="snowflake_connection_atlas",  
        sql="create_raw_market_table.sql",
    )

    copy_market = SQLExecuteQueryOperator(
        task_id="copy_market_into_raw",
        conn_id="snowflake_connection_atlas",
        sql="copy_into_raw_market.sql",
    )

    create_market_table >> copy_market
