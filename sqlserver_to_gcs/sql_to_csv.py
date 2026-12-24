
import pandas as pd

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from pathlib import Path

# Step 1: Database connection
connection_url = URL.create(
    "mssql+pyodbc",
    query={
        "odbc_connect": (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            "SERVER=localhost;"
            "DATABASE=udai_training;"
            "Trusted_Connection=yes;"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
        )
    }
)

engine = create_engine(connection_url)

# Step 2: SQL query
query = """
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

# Step 3: Extract data into Pandas
with engine.connect() as connection:

    df = pd.read_sql_query(
        text(query),
        connection,
        coerce_float=False
    )

# Step 4: Display extracted records
print(df)

print("Total records:", len(df))
print("DataFrame shape:", df.shape)

# Step 5: Create output folder
Path("output").mkdir(exist_ok=True)

# Step 6: Convert DataFrame to CSV
csv_file = "output/employees.csv"

df.to_csv(
    csv_file,
    index=False,
    encoding="utf-8"
)

print("CSV file created:", csv_file)

engine.dispose()