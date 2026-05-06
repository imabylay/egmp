import requests
from datetime import datetime, timedelta, timezone


def get_current_weather(city: str, api_key: str) -> dict:
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": city,
        "appid": api_key,
        "units": "metric",
        "lang": "en"
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    timezone_offset = data.get("timezone", 0)

    now_utc = datetime.now(timezone.utc)
    local_dt = now_utc + timedelta(seconds=timezone_offset)
    local_time = local_dt.strftime("%Y-%m-%d %H:%M")

    sunrise_ts = data["sys"]["sunrise"]
    sunset_ts = data["sys"]["sunset"]
    now_ts = int(now_utc.timestamp())

    is_daylight = sunrise_ts <= now_ts <= sunset_ts

    hour = local_dt.hour
    if not is_daylight:
        time_of_day = "night"
    elif 5 <= hour < 12:
        time_of_day = "morning"
    elif 12 <= hour < 18:
        time_of_day = "day"
    else:
        time_of_day = "evening"

    return {
        "city": city,
        "weather_main": data["weather"][0]["main"],
        "weather_description": data["weather"][0]["description"],
        "temperature": data["main"]["temp"],
        "local_time": local_time,
        "time_of_day": time_of_day,
        "clouds": data.get("clouds", {}).get("all", 0),
        "wind_speed": data.get("wind", {}).get("speed", 0)
    }