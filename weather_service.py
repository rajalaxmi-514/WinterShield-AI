
import requests


def get_aqi_details(lat, lon, api_key):
    url = "https://api.openweathermap.org/data/2.5/air_pollution"

    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()

    data = response.json()
    components = data["list"][0]["components"]

    pm25 = components.get("pm2_5", 0)

    # Approximate display category based on PM2.5
    if pm25 <= 12:
        label = "Good · Safe"
    elif pm25 <= 35.4:
        label = "Satisfactory"
    elif pm25 <= 55.4:
        label = "Moderate"
    elif pm25 <= 150.4:
        label = "Poor"
    elif pm25 <= 250.4:
        label = "Very Poor"
    else:
        label = "Severe"

    return {
        "aqi": round(pm25),
        "aqi_label": label,
        "pm2_5": pm25
    }


def get_cold_wave_forecast(city: str, api_key: str) -> dict:
    """
    Checks the next 24 hours of weather forecast.
    Uses project-specific cold-wave thresholds.
    """

    url = "https://api.openweathermap.org/data/2.5/forecast"

    params = {
        "q": city,
        "appid": api_key,
        "units": "metric",
        "cnt": 8
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()

    data = response.json()
    forecasts = data.get("list", [])

    if not forecasts:
        raise ValueError("Forecast data is unavailable")

    min_temp = min(
        item["main"]["temp"] for item in forecasts
    )

    min_feels_like = min(
        item["main"]["feels_like"] for item in forecasts
    )

    cold_periods = [
        item for item in forecasts
        if (
            item["main"]["temp"] <= 12.0
            or item["main"]["feels_like"] <= 10.0
        )
    ]

    upcoming_risk = len(cold_periods) > 0

    return {
        "forecast_available": True,
        "upcoming_cold_wave": upcoming_risk,
        "forecast_min_temp": round(min_temp, 1),
        "forecast_min_feels_like": round(min_feels_like, 1),
        "forecast_time": (
            cold_periods[0]["dt_txt"]
            if upcoming_risk else None
        )
    }


def get_weather(city, api_key=None):

    if api_key is None:
        import os
        from dotenv import load_dotenv

        load_dotenv()
        api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        raise ValueError("OpenWeather API key is missing")

    # Current weather
    url = "https://api.openweathermap.org/data/2.5/weather"

    params = {
        "q": city,
        "appid": api_key,
        "units": "metric"
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()

    data = response.json()

    temp_c = data["main"]["temp"]
    feels_like_c = data["main"]["feels_like"]
    humidity = data["main"]["humidity"]

    description = data["weather"][0]["description"]

    lat = data["coord"]["lat"]
    lon = data["coord"]["lon"]

    # AQI
    try:
        aqi_details = get_aqi_details(lat, lon, api_key)
    except Exception:
        aqi_details = {
            "aqi": 95,
            "aqi_label": "Moderate · Estimated",
            "pm2_5": None
        }

    # Current cold-wave risk
    is_cold_wave = (
        temp_c <= 12.0 or feels_like_c <= 10.0
    )

    # Forecast
    try:
        forecast = get_cold_wave_forecast(city, api_key)

    except Exception:
        forecast = {
            "forecast_available": False,
            "upcoming_cold_wave": False,
            "forecast_min_temp": None,
            "forecast_min_feels_like": None,
            "forecast_time": None
        }

    return {
        "city": city,
        "temp_c": round(temp_c, 2),
        "feels_like_c": round(feels_like_c, 2),
        "humidity": humidity,
        "description": description,
        "is_cold_wave": is_cold_wave,

        "aqi": aqi_details["aqi"],
        "aqi_label": aqi_details["aqi_label"],
        "pm2_5": aqi_details["pm2_5"],

        **forecast
    }
