import os
import requests
from dotenv import load_dotenv

load_dotenv()


# OpenWeather API Key
def get_api_key():
    api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        raise ValueError("OpenWeather API key is missing. Check your .env file.")

    return api_key


# 1. Indian City Auto-Suggestions


# 1. Indian City Search Dropdown

def search_indian_cities(query="", api_key=None):

    query = query.strip().lower() if query else ""

    indian_cities = [
        ("Hyderabad", "Telangana"),
        ("Warangal", "Telangana"),
        ("Karimnagar", "Telangana"),
        ("Nizamabad", "Telangana"),
        ("Khammam", "Telangana"),
        ("Vijayawada", "Andhra Pradesh"),
        ("Visakhapatnam", "Andhra Pradesh"),
        ("Guntur", "Andhra Pradesh"),
        ("Tirupati", "Andhra Pradesh"),
        ("Nellore", "Andhra Pradesh"),
        ("Bengaluru", "Karnataka"),
        ("Mysuru", "Karnataka"),
        ("Mangaluru", "Karnataka"),
        ("Chennai", "Tamil Nadu"),
        ("Coimbatore", "Tamil Nadu"),
        ("Madurai", "Tamil Nadu"),
        ("Mumbai", "Maharashtra"),
        ("Pune", "Maharashtra"),
        ("Nagpur", "Maharashtra"),
        ("Nashik", "Maharashtra"),
        ("Delhi", "Delhi"),
        ("New Delhi", "Delhi"),
        ("Kolkata", "West Bengal"),
        ("Siliguri", "West Bengal"),
        ("Ahmedabad", "Gujarat"),
        ("Surat", "Gujarat"),
        ("Vadodara", "Gujarat"),
        ("Jaipur", "Rajasthan"),
        ("Jodhpur", "Rajasthan"),
        ("Udaipur", "Rajasthan"),
        ("Lucknow", "Uttar Pradesh"),
        ("Kanpur", "Uttar Pradesh"),
        ("Varanasi", "Uttar Pradesh"),
        ("Agra", "Uttar Pradesh"),
        ("Noida", "Uttar Pradesh"),
        ("Gurugram", "Haryana"),
        ("Faridabad", "Haryana"),
        ("Chandigarh", "Chandigarh"),
        ("Bhopal", "Madhya Pradesh"),
        ("Indore", "Madhya Pradesh"),
        ("Patna", "Bihar"),
        ("Ranchi", "Jharkhand"),
        ("Bhubaneswar", "Odisha"),
        ("Cuttack", "Odisha"),
        ("Raipur", "Chhattisgarh"),
        ("Dehradun", "Uttarakhand"),
        ("Shimla", "Himachal Pradesh"),
        ("Srinagar", "Jammu and Kashmir"),
        ("Kochi", "Kerala"),
        ("Thiruvananthapuram", "Kerala"),
        ("Kozhikode", "Kerala"),
        ("Panaji", "Goa"),
        ("Guwahati", "Assam"),
        ("Shillong", "Meghalaya"),
        ("Imphal", "Manipur"),
        ("Agartala", "Tripura")
    ]

    matching_cities = []

    for name, state in indian_cities:

        city_name = name.lower()
        state_name = state.lower()

        if (
            not query
            or query in city_name
            or query in state_name
        ):

            matching_cities.append({
                "name": name,
                "state": state,
                "country": "India",
                "lat": None,
                "lon": None,
                "label": f"{name}, {state}, India"
            })

    return matching_cities

# 2. AQI Details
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


# 3. Cold Wave Forecast
def get_cold_wave_forecast(city, api_key):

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


# 4. Current Weather + AQI + Forecast
def get_weather(city, api_key=None):

    if api_key is None:
        api_key = get_api_key()

    if not api_key:
        raise ValueError("OpenWeather API key is missing")

    # Current Weather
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

    # Current Cold-Wave Risk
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
