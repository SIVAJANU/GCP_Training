
from google.cloud import storage

# GCP configuration
PROJECT_ID = "booming-tooling-475105-r1"
BUCKET_NAME = "iceberge_tables"

# Source file on Windows
LOCAL_FILE = "output/employees.csv"

# Destination object in GCS
GCS_FILE = "sqlserver_export/employees.csv"

# Step 1: Create GCS client
client = storage.Client(
    project=PROJECT_ID
)

# Step 2: Reference the bucket
bucket = client.bucket(BUCKET_NAME)

# Step 3: Reference the destination object
blob = bucket.blob(GCS_FILE)

# Step 4: Upload the local CSV file
blob.upload_from_filename(
    LOCAL_FILE,
    content_type="text/csv"
)

# Step 5: Display success message
print("File uploaded successfully")

print(
    f"gs://{BUCKET_NAME}/{GCS_FILE}"
)