
from datetime import datetime, timezone

from airflow.sdk import dag, task


@dag(
    dag_id="udai_hello_world",
    start_date=datetime(
        2026, 1, 1, tzinfo=timezone.utc
    ),
    schedule=None,
    catchup=False,
    tags=["udai", "beginner"]
)
def hello_world_pipeline():

    @task
    def start():
        print("Pipeline started")

    @task
    def hello_world():
        print("Hello World from GCP Managed Airflow!")

    @task
    def finish():
        print("Pipeline completed successfully")

    start() >> hello_world() >> finish()


hello_world_pipeline()
