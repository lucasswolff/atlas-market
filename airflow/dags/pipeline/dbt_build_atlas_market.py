from datetime import datetime
from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Param 
from pipeline.assets import snowflake_market, snowflake_macro

with DAG(
    dag_id="dbt_build_atlas_market",
    start_date=datetime(2026, 12, 1),
    schedule=(snowflake_market & snowflake_macro),
    catchup=False,
    params={
        "full_refresh": Param(False, type="boolean", description="Runs a full refresh in the dbt models, instead of incremental"),
        "prod": Param(True, type="boolean", description="Write to prod database, instead of dev"),
    },
) as dag:

    dbt_build = BashOperator(
        task_id="dbt_build",
        cwd="/opt/airflow/dbt/atlas_market",
        bash_command=(
            "/home/airflow/dbt_venv/bin/dbt deps && "
            "/home/airflow/dbt_venv/bin/dbt build --target {{ 'prod' if params.prod else 'dev' }}"
            "{{ ' --full-refresh' if params.full_refresh else '' }}"
            "{{ ' --exclude-resource-type unit_test' if params.prod else '' }}"
        ),
        env={
            "DBT_PROFILES_DIR": "/opt/airflow/dbt_profiles",
            "DBT_TARGET_PATH": "/tmp/dbt_target",
            "DBT_LOG_PATH": "/tmp/dbt_logs",
        },
        append_env=True,
    )