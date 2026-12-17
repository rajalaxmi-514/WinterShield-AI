from datetime import datetime, timezone
import os
import boto3


def get_table():
  region = os.getenv("AWS_REGION", "ap-south-1")
  table_name = os.getenv("DYNAMODB_TABLE_NAME", "WinterShieldAlerts")
  dynamodb = boto3.resource("dynamodb", region_name=region)
  return dynamodb.Table(table_name)


def save_wellness_log(
    user_id: str, weather_info: dict, wellness_status: str
) -> dict:
  table = get_table()
  item = {
      "user_id": user_id,
      "timestamp": datetime.now(timezone.utc).isoformat(),
      "city": weather_info["city"],
      "temp_c": str(weather_info["temp_c"]),
      "feels_like_c": str(weather_info["feels_like_c"]),
      "is_cold_wave": weather_info["is_cold_wave"],
      "wellness_status": wellness_status,
  }
  table.put_item(Item=item)
  return item


def get_all_wellness_logs() -> list[dict]:
  table = get_table()
  response = table.scan()
  items = response.get("Items", [])
  items.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
  return items