from datetime import datetime
from airflow import DAG
from airflow.sdk import Param
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from pipeline.assets import macro_fred, macro_bcb, snowflake_macro

with DAG(
    dag_id="copy_macro_into_snowflake",
    start_date=datetime(2026, 8, 1),
    schedule=(macro_fred | macro_bcb),
    catchup=False,
    template_searchpath="/opt/airflow/sql",
    params={
    "prod": Param(True, type="boolean", description="Copy prod stage into PROD db; uncheck for dev"),
    },
) as dag:

    create_macro_table = SQLExecuteQueryOperator(
        task_id="create_macro_table",
        conn_id="snowflake_connection_atlas",  
        sql="create_raw_macro_table.sql",
    )

    copy_macro = SQLExecuteQueryOperator(
        task_id="copy_macro_into_raw",
        conn_id="snowflake_connection_atlas",
        sql="copy_into_raw_macro.sql",
        outlets=[snowflake_macro]
    )

    create_macro_table >> copy_macro
