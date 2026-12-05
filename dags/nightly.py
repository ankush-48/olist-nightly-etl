from datetime import datetime, timedelta, timezone
from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator

with DAG(
    "olist_nightly", schedule="0 2 * * *",
    start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
    catchup=False, max_active_runs=1,
) as dag:
    BashOperator(
        task_id="load_and_refresh_views",
        bash_command="python /opt/olist/pipeline.py",
        retries=2, retry_delay=timedelta(minutes=5),
    )
