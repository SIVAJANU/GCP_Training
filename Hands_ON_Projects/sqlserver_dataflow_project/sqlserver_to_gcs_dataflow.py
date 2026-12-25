
import csv
import io
import json
import logging

from datetime import datetime, timedelta, timezone

import apache_beam as beam

from apache_beam.options.pipeline_options import (
    PipelineOptions,
    SetupOptions
)


# =============================================
# 1. CUSTOM PIPELINE OPTIONS
# =============================================

class SQLServerOptions(PipelineOptions):

    @classmethod
    def _add_argparse_args(cls, parser):

        parser.add_argument(
            "--secret_id",
            required=True
        )

        parser.add_argument(
            "--output_path",
            required=True
        )

        parser.add_argument(
            "--load_type",
            choices=["full", "incremental"],
            default="full"
        )

        parser.add_argument(
            "--chunk_size",
            type=int,
            default=100000
        )

        parser.add_argument(
            "--window_start",
            default=None
        )

        parser.add_argument(
            "--window_end",
            default=None
        )


# =============================================
# 2. EXTRACT SQL SERVER DATA
# =============================================

class ReadSQLServer(beam.DoFn):

    def __init__(
        self,
        secret_id,
        load_type,
        chunk_size,
        window_start,
        window_end
    ):

        self.secret_id = secret_id
        self.load_type = load_type
        self.chunk_size = chunk_size
        self.window_start = window_start
        self.window_end = window_end


    def setup(self):

        from google.cloud import secretmanager

        from sqlalchemy import create_engine
        from sqlalchemy.engine import URL

        # Read SQL Server credentials securely
        client = secretmanager.SecretManagerServiceClient()

        response = client.access_secret_version(
            request={"name": self.secret_id}
        )

        config = json.loads(
            response.payload.data.decode("utf-8")
        )

        # SQL Server connection using SQL Authentication
        connection_url = URL.create(
            drivername="mssql+pymssql",
            username=config["username"],
            password=config["password"],
            host=config["host"],
            port=int(config.get("port", 1433)),
            database=config["database"]
        )

        self.engine = create_engine(
            connection_url,
            pool_pre_ping=True
        )


    def process(self, element):

        from sqlalchemy import text

        # Explicit columns prevent schema drift
        query = """
        SELECT
            employee_id,
            employee_name,
            department,
            salary,
            joining_date,
            city,
            last_modified
        FROM dbo.employees
        ORDER BY employee_id"""

        params = {}

        if self.load_type == "incremental":

            if not self.window_start or not self.window_end:
                raise ValueError(
                    "Incremental load requires both window boundaries"
                )

            query += """
                WHERE last_modified > :window_start
                  AND last_modified <= :window_end
            """

            params = {
                "window_start": datetime.fromisoformat(
                    self.window_start
                ).astimezone(timezone.utc).replace(tzinfo=None),

                "window_end": datetime.fromisoformat(
                    self.window_end
                ).astimezone(timezone.utc).replace(tzinfo=None)
            }

        query += " ORDER BY employee_id"

        total_rows = 0

        with self.engine.connect() as connection:

            result = connection.execute(
                text(query),
                params
            )

            # Read records in manageable chunks
            while True:

                rows = result.fetchmany(
                    self.chunk_size
                )

                if not rows:
                    break

                logging.info(
                    "Extracted chunk: %s records",
                    len(rows)
                )

                for row in rows:

                    record = dict(row._mapping)

                    if record["employee_id"] is None:
                        raise ValueError(
                            "NULL employee_id found"
                        )

                    total_rows += 1

                    yield record

        logging.info(
            "Total extracted records: %s",
            total_rows
        )


    def teardown(self):

        if hasattr(self, "engine"):
            self.engine.dispose()


# =============================================
# 3. CONVERT EACH RECORD TO CSV
# =============================================

def convert_to_csv(record):

    buffer = io.StringIO()

    writer = csv.writer(
        buffer,
        lineterminator="\n"
    )

    writer.writerow([
        record["employee_id"],
        record["employee_name"],
        record["department"],
        record["salary"],
        record["joining_date"],
        record["city"],
        record["last_modified"]
    ])

    return buffer.getvalue().removesuffix("\n")


# =============================================
# 4. BUILD APACHE BEAM PIPELINE
# =============================================

def run():

    pipeline_options = PipelineOptions()

    custom_options = pipeline_options.view_as(
        SQLServerOptions
    )

    pipeline_options.view_as(
        SetupOptions
    ).save_main_session = True

    csv_header = (
        "employee_id,"
        "employee_name,"
        "department,"
        "salary,"
        "joining_date,"
        "city,"
        "last_modified"
    )

    pipeline = beam.Pipeline(
        options=pipeline_options
    )

    (
        pipeline

        | "Start Pipeline" >> beam.Create([None])

        | "Read SQL Server" >> beam.ParDo(
            ReadSQLServer(
                secret_id=custom_options.secret_id,
                load_type=custom_options.load_type,
                chunk_size=custom_options.chunk_size,
                window_start=custom_options.window_start,
                window_end=custom_options.window_end
            )
        )

        | "Convert To CSV" >> beam.Map(
            convert_to_csv
        )

        | "Write CSV To GCS" >> beam.io.WriteToText(
            file_path_prefix=custom_options.output_path,
            file_name_suffix=".csv",
            header=csv_header,
            num_shards=1,
            shard_name_template=""
        )
    )

    # Submit the Dataflow job.
    # Airflow will monitor job completion.
    pipeline.run()


if __name__ == "__main__":

    logging.getLogger().setLevel(logging.INFO)

    run()
