
from datetime import datetime, timezone

from airflow import DAG

from airflow.providers.apache.beam.operators.beam import (
    BeamRunPythonPipelineOperator
)

from airflow.providers.google.cloud.operators.dataflow import (
    DataflowConfiguration
)

from airflow.providers.google.cloud.sensors.gcs import (
    GCSObjectExistenceSensor
)

from airflow.providers.google.cloud.operators.bigquery import (
    BigQueryInsertJobOperator
)


# =============================================
# 1. CONFIGURATION
# =============================================

PROJECT_ID = "booming-tooling-475105-r1"

REGION = "us-central1"

BUCKET = "iceberge_tables"

GCP_CONN_ID = "google_cloud_default"

WORKER_SA = (
    "dataflow-sqlserver-sa@"
    "booming-tooling-475105-r1.iam.gserviceaccount.com"
)

SECRET_ID = (
    f"projects/{PROJECT_ID}/"
    "secrets/sqlserver-credentials/versions/latest"
)

PYTHON_FILE = (
    f"gs://{BUCKET}/dataflow/scripts/"
    "sqlserver_to_gcs_dataflow.py"
)

# Use the same output filename when retrying a DAG run
OUTPUT_OBJECT = (
    "sqlserver_export/"
    "load_date={{ ds }}/"
    "employees_{{ ts_nodash }}"
)

OUTPUT_PATH = (
    f"gs://{BUCKET}/" + OUTPUT_OBJECT
)

EXTERNAL_TABLE = (
    f"{PROJECT_ID}.iceberge_tables."
    "sqlserver_employees_ext"
)


# =============================================
# 2. DEFINE DAG
# =============================================

with DAG(

    dag_id="sqlserver_to_gcs_dataflow",

    description=(
        "Extract SQL Server data using Dataflow "
        "and validate through BigQuery"
    ),

    start_date=datetime(
        2026, 1, 1,
        tzinfo=timezone.utc
    ),

    schedule= "0 2 * * *", # runs daily at 2 AM

    catchup=False,

    max_active_runs=1,

    default_args={
        "owner": "udai",
        "retries": 0
    },

    tags=[
        "udai",
        "sqlserver",
        "dataflow",
        "gcs",
        "bigquery"
    ]

) as dag:


    # =========================================
    # TASK 1: RUN DATAFLOW PIPELINE
    # =========================================

    run_dataflow = BeamRunPythonPipelineOperator(

        task_id="run_sqlserver_dataflow",

        runner="DataflowRunner",

        py_file=PYTHON_FILE,

        py_requirements=[
            "apache-beam[gcp]",
            "SQLAlchemy",
            "pymssql",
            "google-cloud-secret-manager"
        ],

        py_system_site_packages=False,

        gcp_conn_id=GCP_CONN_ID,

        pipeline_options={

            "project": PROJECT_ID,

            "region": REGION,

            "staging_location": (
                f"gs://{BUCKET}/dataflow/staging/"
            ),

            "temp_location": (
                f"gs://{BUCKET}/dataflow/temp/"
            ),

            "service_account_email": WORKER_SA,

            "num_workers": 1,

            "max_num_workers": 1,

            "autoscaling_algorithm": "NONE",

            "machine_type": "n1-standard-1",

            "save_main_session": True,

            "secret_id": SECRET_ID,

            "output_path": OUTPUT_PATH,

            "load_type": "incremental",

            "chunk_size": 100000
        },

        dataflow_config=DataflowConfiguration(

            job_name="sqlserver-to-gcs",

            project_id=PROJECT_ID,

            location=REGION,

            gcp_conn_id=GCP_CONN_ID,

            append_job_name=True,

            wait_until_finished=True
        )
    )


    # =========================================
    # TASK 2: VERIFY CSV FILE EXISTS
    # =========================================

    check_gcs_file = GCSObjectExistenceSensor(

        task_id="check_gcs_csv_file",

        bucket=BUCKET,

        object=OUTPUT_OBJECT + ".csv",

        google_cloud_conn_id=GCP_CONN_ID,

        poke_interval=30,

        timeout=300,

        mode="reschedule"
    )


    # =========================================
    # TASK 3: VALIDATE BIGQUERY EXTERNAL TABLE
    # =========================================

    validate_bigquery = BigQueryInsertJobOperator(

        task_id="validate_bigquery_external_table",

        project_id=PROJECT_ID,

        location=REGION,

        gcp_conn_id=GCP_CONN_ID,

        configuration={

            "query": {

                "query": """
                    ASSERT (
                        SELECT COUNT(*) > 0
                        FROM `""" + EXTERNAL_TABLE + """`
                        WHERE load_date = DATE '{{ ds }}'
                          AND _FILE_NAME = '""" + OUTPUT_PATH + """.csv'
                    )
                    AS 'No records found in the generated CSV';
                """,

                "useLegacySql": False
            }
        }
    )


    # =========================================
    # 3. TASK DEPENDENCIES
    # =========================================

    run_dataflow >> check_gcs_file >> validate_bigquery
