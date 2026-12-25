from datetime import datetime, timezone

current_time = datetime.now(timezone.utc)

date_folder = current_time.strftime("%Y-%m-%d")

timestamp = current_time.strftime("%Y%m%d_%H%M%S_%f")

GCS_OBJECT = (
    f"sqlserver_export/"
    f"load_date={date_folder}/"
    f"employees_{timestamp}.csv"
)

print(f"GCS_OBJECT: {GCS_OBJECT}")