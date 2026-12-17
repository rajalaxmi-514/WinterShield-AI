import os
import requests


def get_aqi_details(lat: float, lon: float, api_key: str) -> tuple[int, str, float]:
    url = "https://api.openweathermap.org/data/2.5/air_pollution"
    params = {"lat": lat, "lon": lon, "appid": api_key}
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    entry = data["list"][0]
    owm_aqi = entry["main"]["aqi"]  # 1=Good, 2=Fair, 3=Moderate, 4=Poor, 5=Very Poor
    pm2_5 = entry["components"].get("pm2_5", 0.0)

    # Approximate display AQI based on PM2.5 (simplified CPCB-style scale)
    if pm2_5 <= 30:
        display_aqi = int(pm2_5 * 1.6)
    elif pm2_5 <= 60:
        display_aqi = int(50 + (pm2_5 - 30) * 1.66)
    elif pm2_5 <= 90:
        display_aqi = int(100 + (pm2_5 - 60) * 3.33)
    elif pm2_5 <= 120:
        display_aqi = int(200 + (pm2_5 - 90) * 3.33)
    else:
        display_aqi = int(min(500, 300 + (pm2_5 - 120) * 1.5))

    labels = {
        1: "Good · Safe",
        2: "Fair · Low Risk",
        3: "Moderate · Caution",
        4: "Poor · High Asthma Risk",
        5: "Very Poor · Severe Risk",
    }
    return display_aqi, labels.get(owm_aqi, "Moderate"), round(pm2_5, 1)


def get_weather(city: str, api_key: str | None = None) -> dict:
    key = api_key or os.getenv("OPENWEATHER_API_KEY")
    if not key:
        raise ValueError("OPENWEATHER_API_KEY is missing in .env file")

    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": key, "units": "metric"}
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    temp_c = data["main"]["temp"]
    feels_like_c = data["main"]["feels_like"]
    humidity = data["main"]["humidity"]
    description = data["weather"][0]["description"]
    lat = data["coord"]["lat"]
    lon = data["coord"]["lon"]

    # Fetch live AQI using city coordinates
    try:
        aqi, aqi_label, pm2_5 = get_aqi_details(lat, lon, key)
    except Exception:
        aqi, aqi_label, pm2_5 = 95, "Moderate", 0.0

    # Cold-wave threshold for elderly wellness check
    is_cold_wave = temp_c <= 12.0 or feels_like_c <= 10.0

    return {
        "city": data.get("name", city),
        "temp_c": temp_c,
        "feels_like_c": feels_like_c,
        "humidity": humidity,
        "description": description,
        "is_cold_wave": is_cold_wave,
        "aqi": aqi,
        "aqi_label": aqi_label,
        "pm2_5": pm2_5,
    }