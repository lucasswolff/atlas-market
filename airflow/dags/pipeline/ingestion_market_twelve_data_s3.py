from datetime import datetime, timedelta
from airflow import DAG
from airflow.models import Variable
from airflow.sdk import Param 
from airflow.providers.amazon.aws.operators.ecs import EcsRunTaskOperator
from pipeline.assets import market_twelve_data

TASK_SUBNETS = Variable.get("atlas_task_subnets", deserialize_json=True)
TASK_SECURITY_GROUP = [Variable.get("atlas_task_security_group")]

with DAG(
    dag_id="ingestion_market_twelve_data_s3",
    start_date=datetime(2026, 8, 1),
    schedule="0 10 * * 2-6",
    catchup=False,
    render_template_as_native_obj=True, 
    params={
        "backfill": Param(False, type="boolean", description="Full history instead of incremental"),
        "assets": Param(None, type=["null","string"], description="Space separated stock codes, empty = all"),
        "prod": Param(True, type="boolean", description="Write to prod/ S3 prefix instead of dev/"),
    },
) as dag:

    run_ecs_task_market = EcsRunTaskOperator(
        task_id="run_ecs_ingestion",
        retries=2, # API outages usually last minutes; retry the whole Fargate task later
        retry_delay=timedelta(minutes=10),
        aws_conn_id="aws_default",
        cluster="atlas-market", 
        task_definition="atlas-market-ingestion",
        launch_type="FARGATE",
        network_configuration={
            "awsvpcConfiguration": {
                "subnets": TASK_SUBNETS,
                "securityGroups": TASK_SECURITY_GROUP,
                "assignPublicIp": "ENABLED", 
            }
        },
        overrides={
            "containerOverrides": [
                {
                    "name": "ingestion",
                    "command": "{{ ['twelve_data'] + (['--prod'] if params.prod else []) + (['--backfill'] if params.backfill else []) + (['--assets'] + params.assets.split() if params.assets else []) }}",
                },
            ],
        },
        outlets=[market_twelve_data],
        reattach=True, # Prevents duplicating tasks if Airflow worker restarts
        wait_for_completion=True,
        awslogs_group="/ecs/atlas-market-ingestion",
        awslogs_stream_prefix="ecs/ingestion",  
        awslogs_region="us-east-1",
    )




