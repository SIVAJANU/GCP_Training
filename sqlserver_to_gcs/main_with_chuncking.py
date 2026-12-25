
import logging
from pathlib import Path
from datetime import  datetime, timezone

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

current_time = datetime.now(timezone.utc)

date_folder = current_time.strftime("%Y-%m-%d")

timestamp = current_time.strftime("%Y%m%d_%H%M%S_%f")

GCS_OBJECT = (
    f"sqlserver_export/"
    f"load_date={date_folder}/"
    f"employees_{timestamp}.csv"
)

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

    query = text("""
        SELECT *
        FROM dbo.employees
        WHERE last_modified > :watermark
        ORDER BY last_modified, employee_id
    """)

    watermark = current_time - pd.Timedelta(days=1)

    with engine.connect() as connection:

        df = pd.read_sql_query(
            query,
            connection,
            params={
                "watermark": watermark
            }
        )
        logger.info(
                "Extracted %s records",
                len(df)
            )
    return df
# ==========================================
# 4. EXTRACT DATA FROM SQL SERVER in CHUNKS
# ==========================================

def extract_large_table(engine):

    output_file = Path(
        "output/employees_large.csv"
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    total_rows = 0

    with engine.connect() as connection:

        chunks = pd.read_sql_query(
            text(SQL_QUERY),
            connection,
            chunksize=100000,
            coerce_float=False
        )

        for index, chunk in enumerate(chunks):

            chunk.to_csv(
                output_file,
                mode="w" if index == 0 else "a",
                header=(index == 0),
                index=False,
                encoding="utf-8"
            )

            total_rows += len(chunk)

            print(
                f"Chunk {index + 1}: "
                f"{len(chunk)} records"
            )

    if total_rows == 0:
        raise ValueError("No records extracted")

    print("Total extracted:", total_rows)

    return output_file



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
        f'{GCS_OBJECT}'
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
