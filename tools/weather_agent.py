import datetime
import requests
from typing import Dict, Any, Tuple
from config.settings import DEFAULT_CITY, DEFAULT_LAT, DEFAULT_LON
from core.logger import ara_logger

WMO_CODE_MAP = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    80: "Rain Showers",
    95: "Thunderstorm"
}

class WeatherAgent:
    """Retrieves live meteorological metrics using Open-Meteo API."""

    def __init__(self, city: str = DEFAULT_CITY, lat: float = DEFAULT_LAT, lon: float = DEFAULT_LON):
        self.city = city
        self.lat = lat
        self.lon = lon
        self.last_weather: Dict[str, Any] = {}

    def get_weather(self, city_name: str = None) -> Tuple[bool, Dict[str, Any]]:
        """Fetch real-time weather metrics."""
        city = city_name or self.city
        ara_logger.info(f"Querying live weather for: {city}")
        
        # Geocode if custom city requested
        lat, lon = self.lat, self.lon
        if city_name and city_name.lower() != self.city.lower():
            try:
                geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city_name}&count=1&language=en&format=json"
                geo_res = requests.get(geo_url, timeout=4)
                if geo_res.status_code == 200:
                    results = geo_res.json().get("results")
                    if results:
                        lat = results[0]["latitude"]
                        lon = results[0]["longitude"]
                        city = results[0]["name"]
            except Exception as e:
                ara_logger.debug(f"Geocoding error for {city_name}: {e}")

        try:
            url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,weather_code"
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                data = res.json()
                current = data.get("current", {})
                temp = round(current.get("temperature_2m", 25.0))
                humidity = round(current.get("relative_humidity_2m", 50.0))
                code = current.get("weather_code", 3)
                condition = WMO_CODE_MAP.get(code, "Overcast")

                weather_info = {
                    "temperature": f"{temp}°C",
                    "temp_val": temp,
                    "condition": condition,
                    "humidity": f"{humidity}%",
                    "location": city,
                    "last_updated": datetime.datetime.now().strftime("%I:%M %p")
                }
                self.last_weather = weather_info
                return True, weather_info
        except Exception as e:
            ara_logger.warning(f"Live weather fetch failed: {e}")

        # Fallback if network offline
        if self.last_weather:
            return True, self.last_weather

        fallback = {
            "temperature": "26°C",
            "temp_val": 26,
            "condition": "Overcast",
            "humidity": "55%",
            "location": city,
            "last_updated": "Cached"
        }
        return False, fallback

weather_agent = WeatherAgent()
