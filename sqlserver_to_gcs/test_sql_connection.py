
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# SQL Server configuration
server = "localhost"
database = "udai_training"

# ODBC connection string
odbc_connection_string = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={server};"
    f"DATABASE={database};"
    "Trusted_Connection=yes;"
    "Encrypt=yes;"
    "TrustServerCertificate=yes;"
)

# Convert the ODBC connection string
# into a SQLAlchemy connection URL
connection_url = URL.create(
    "mssql+pyodbc",
    query={
        "odbc_connect": odbc_connection_string
    }
)

# Create SQLAlchemy engine
engine = create_engine(connection_url)

# Establish connection and execute SQL
with engine.connect() as connection:

    result = connection.execute(
        text("SELECT DB_NAME() AS database_name")
    )

    for row in result:
        print(row)

engine.dispose()