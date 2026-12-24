
import logging
from pathlib import Path

import pandas as pd

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from google.cloud import storage


# ==========================================
# 1. CONFIGURATION
# ==========================================

SQL_SERVER = "localhost"
SQL_DATABASE = "udai_training"

GCP_PROJECT = "booming-tooling-475105-r1"
GCS_BUCKET = "iceberge_tables"

LOCAL_FILE = Path("output/employees.csv")

GCS_OBJECT = "sqlserver_export/employees.csv"

SQL_QUERY = """
SELECT
    employee_id,
    employee_name,
    department,
    salary,
    joining_date,
    city
FROM dbo.employees
ORDER BY employee_id
"""


# ==========================================
# 2. LOGGING CONFIGURATION
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================
# 3. CREATE SQL SERVER CONNECTION
# ==========================================

def create_sql_engine():

    odbc_string = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )

    connection_url = URL.create(
        "mssql+pyodbc",
        query={
            "odbc_connect": odbc_string
        }
    )

    engine = create_engine(
        connection_url,
        pool_pre_ping=True
    )

    return engine


# ==========================================
# 4. EXTRACT DATA FROM SQL SERVER
# ==========================================

def extract_data(engine):

    logger.info("Extracting data from SQL Server")

    with engine.connect() as connection:

        df = pd.read_sql_query(
            text(SQL_QUERY),
            connection,
            coerce_float=False
        )

    logger.info(
        "Extracted %s records",
        len(df)
    )

    return df


# ==========================================
# 5. VALIDATE DATA
# ==========================================

def validate_data(df):

    logger.info("Validating extracted data")

    if df.empty:
        raise ValueError(
            "Source query returned zero records"
        )

    if df["employee_id"].isna().any():
        raise ValueError(
            "NULL employee IDs found"
        )

    if df["employee_id"].duplicated().any():
        raise ValueError(
            "Duplicate employee IDs found"
        )

    logger.info("Data validation successful")


# ==========================================
# 6. CONVERT DATAFRAME TO CSV
# ==========================================

def create_csv(df):

    LOCAL_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        LOCAL_FILE,
        index=False,
        encoding="utf-8"
    )

    logger.info(
        "CSV created: %s",
        LOCAL_FILE
    )

    logger.info(
        "File size: %s bytes",
        LOCAL_FILE.stat().st_size
    )

    return LOCAL_FILE

#------------------------------------------------
# Upload directly to GCS without saving to local file
#------------------------------------------------

def upload_directly_to_gcs(df):

    # Returns CSV data as a string
    csv_data = df.to_csv(index=False)

    client = storage.Client(
        project="booming-tooling-475105-r1"
    )

    bucket = client.bucket("iceberge_tables")

    blob = bucket.blob(
        "sqlserver_export/employees_direct.csv"
    )
    gcs_uri = (
            f"gs://{GCS_BUCKET}/{GCS_OBJECT}"
        )    
    blob.upload_from_string(
        csv_data.encode("utf-8"),
        content_type="text/csv"
    )

    return f"Direct upload completed {gcs_uri} and name of the file uploaded {blob.name}"

# ==========================================
# 7. UPLOAD CSV TO GOOGLE CLOUD STORAGE
# ==========================================

def upload_to_gcs(file_path):

    client = storage.Client(
        project=GCP_PROJECT
    )

    bucket = client.bucket(GCS_BUCKET)

    blob = bucket.blob(GCS_OBJECT)

    blob.upload_from_filename(
        str(file_path),
        content_type="text/csv"
    )

    gcs_uri = (
        f"gs://{GCS_BUCKET}/{GCS_OBJECT}"
    )

    logger.info(
        "File uploaded: %s",
        gcs_uri
    )

    return gcs_uri


# ==========================================
# 8. MAIN PIPELINE
# ==========================================

def main():

    engine = None

    try:

        logger.info("Pipeline started")

        engine = create_sql_engine()

        df = extract_data(engine)

        validate_data(df)

        #csv_file = create_csv(df)

        gcs_uri = upload_directly_to_gcs(df)

        logger.info(
            "Total records processed: %s",
            len(df)
        )

        logger.info(
            "Destination: %s",
            gcs_uri
        )

        logger.info(
            "Pipeline completed successfully"
        )

    except Exception:

        logger.exception("Pipeline failed")

        # Return a failure status to the caller
        raise

    finally:

        if engine is not None:
            engine.dispose()

            logger.info(
                "Database resources released"
            )


if __name__ == "__main__":

    main()
