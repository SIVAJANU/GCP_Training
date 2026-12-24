
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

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

query = """
SELECT *
FROM dbo.employees
ORDER BY employee_id
"""

with engine.connect() as connection:

    result = connection.execute(text(query))

    for row in result:
        print(row)

engine.dispose()