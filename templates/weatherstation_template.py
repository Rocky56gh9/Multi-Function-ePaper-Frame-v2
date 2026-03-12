#!/usr/bin/env python3
"""Display weather data from OpenWeather on the e-paper display.

Generated from template by config_manager. Configuration values below
are injected at setup time via string replacement.
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import datetime
import requests
import pytz
from timezonefinder import TimezoneFinder
from PIL import ImageFont

from lib.epaper_renderer import EPaperRenderer, wrap_text, _calculate_text_size, auto_size_text
from lib.paths import FONT_PATH, FONT_BOLD_PATH
from lib.constants import DISPLAY_WIDTH, CONTENT_LEFT, CONTENT_WIDTH
from lib.logging_config import get_logger

logger = get_logger("weatherstation")

# Configuration (replaced by config_manager at setup time)
OPENWEATHER_API_KEY = "{api_key}"
ZIP_CODE = "{zip_code}"
COUNTRY_CODE = "{country_code}"

OPENWEATHER_URL = "https://api.openweathermap.org/data/3.0/onecall"
GEOCODE_URL = "http://api.openweathermap.org/geo/1.0/zip"


def get_coordinates():
    """Get lat/lon from zip code."""
    try:
        resp = requests.get(
            GEOCODE_URL,
            params={"zip": f"{ZIP_CODE},{COUNTRY_CODE}", "appid": OPENWEATHER_API_KEY},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["lat"], data["lon"], data.get("name", "")
    except Exception as e:
        logger.error("Geocoding failed: %s", e)
        return None, None, ""


def get_weather(lat, lon):
    """Fetch current weather and daily forecast."""
    try:
        resp = requests.get(
            OPENWEATHER_URL,
            params={
                "lat": lat,
                "lon": lon,
                "appid": OPENWEATHER_API_KEY,
                "units": "imperial",
                "exclude": "minutely,hourly,alerts",
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error("Weather API failed: %s", e)
        return None


def get_local_timezone(lat, lon):
    """Determine timezone from coordinates."""
    tf = TimezoneFinder()
    tz_name = tf.timezone_at(lat=lat, lng=lon)
    return pytz.timezone(tz_name) if tz_name else pytz.UTC


def main():
    lat, lon, city_name = get_coordinates()
    if lat is None:
        logger.error("Could not get coordinates. Exiting.")
        return

    weather = get_weather(lat, lon)
    if not weather:
        logger.error("Could not get weather data. Exiting.")
        return

    local_tz = get_local_timezone(lat, lon)
    current = weather.get("current", {})
    daily = weather.get("daily", [])[:5]

    # Format current conditions
    temp = round(current.get("temp", 0))
    description = current.get("weather", [{}])[0].get("description", "").title()

    # Sunrise/sunset
    sunrise_utc = datetime.datetime.fromtimestamp(current.get("sunrise", 0), tz=pytz.UTC)
    sunset_utc = datetime.datetime.fromtimestamp(current.get("sunset", 0), tz=pytz.UTC)
    sunrise_local = sunrise_utc.astimezone(local_tz).strftime("%-I:%M %p")
    sunset_local = sunset_utc.astimezone(local_tz).strftime("%-I:%M %p")

    renderer = EPaperRenderer()
    if not renderer.init_display():
        return

    try:
        # Title
        title_font = ImageFont.truetype(FONT_BOLD_PATH, 24)
        title = f"{city_name} Weather"
        tw, th = _calculate_text_size(title, title_font)
        renderer.red_draw.text(
            ((DISPLAY_WIDTH - tw) // 2, 10), title, font=title_font, fill=0
        )

        # Current conditions
        current_font = ImageFont.truetype(FONT_BOLD_PATH, 36)
        current_text = f"{temp}\u00b0F - {description}"
        cw, ch = _calculate_text_size(current_text, current_font)
        renderer.black_draw.text(
            ((DISPLAY_WIDTH - cw) // 2, 45), current_text, font=current_font, fill=0
        )

        # Sunrise/Sunset
        sun_font = ImageFont.truetype(FONT_PATH, 16)
        sun_text = f"Sunrise: {sunrise_local}  |  Sunset: {sunset_local}"
        sw, sh = _calculate_text_size(sun_text, sun_font)
        renderer.black_draw.text(
            ((DISPLAY_WIDTH - sw) // 2, 90), sun_text, font=sun_font, fill=0
        )

        # Divider line
        renderer.black_draw.line([(20, 115), (DISPLAY_WIDTH - 20, 115)], fill=0, width=1)

        # 5-day forecast
        y = 125
        forecast_font = ImageFont.truetype(FONT_PATH, 18)
        day_font = ImageFont.truetype(FONT_BOLD_PATH, 18)

        for day_data in daily:
            dt = datetime.datetime.fromtimestamp(day_data["dt"], tz=local_tz)
            day_name = dt.strftime("%A")
            high = round(day_data["temp"]["max"])
            low = round(day_data["temp"]["min"])
            desc = day_data["weather"][0]["description"].title()

            # Day name in bold
            renderer.black_draw.text((CONTENT_LEFT, y), day_name, font=day_font, fill=0)
            # Temps and description
            detail = f"  {high}\u00b0/{low}\u00b0 - {desc}"
            dn_w, _ = _calculate_text_size(day_name, day_font)
            renderer.black_draw.text(
                (CONTENT_LEFT + dn_w, y), detail, font=forecast_font, fill=0
            )
            y += 30

            if y > 420:
                break

        # Footer with date
        renderer.draw_footer()
        renderer.render()
        renderer.record_health("weatherstation")
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error("Rendering error: %s", e)
    finally:
        renderer.cleanup()


if __name__ == "__main__":
    main()
