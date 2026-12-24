
from google.cloud import storage

PROJECT_ID = "booming-tooling-475105-r1"
BUCKET_NAME = "iceberge_tables"

# Uses Application Default Credentials
client = storage.Client(project=PROJECT_ID)

bucket = client.bucket(BUCKET_NAME)

print("Connecting to GCS...")

# List a maximum of five objects
for blob in client.list_blobs(bucket, max_results=5):
    print(blob.name)

print("GCS connection successful")