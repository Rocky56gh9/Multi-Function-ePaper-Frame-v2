#!/usr/bin/env python3
"""Display daily horoscope on the e-paper display.

Fetches horoscope data from API Ninjas, with caching and fallback.
Determines which zodiac sign to display based on horoscope_schedule.json.
"""

import sys
import os
import json
import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import requests
from lib.epaper_renderer import EPaperRenderer
from lib.paths import (
    SECRETS_FILE,
    HOROSCOPE_SCHEDULE_FILE,
    CONFIG_DIR,
    IMAGES_DIR,
)
from lib.constants import ZODIAC_SIGNS
from lib.logging_config import get_logger

logger = get_logger("horoscope")

CACHE_FILE = CONFIG_DIR / "horoscope_cache.json"
CACHE_MAX_AGE_DAYS = 30
API_NINJAS_URL = "https://api.api-ninjas.com/v1/horoscope"


def load_secrets():
    """Load API key from secrets file or environment."""
    api_key = os.environ.get("API_NINJAS_KEY")
    if api_key:
        return api_key
    try:
        secrets = json.loads(SECRETS_FILE.read_text())
        return secrets.get("API_NINJAS_KEY")
    except Exception as e:
        logger.error("Could not load API key: %s", e)
        return None


def load_schedule():
    """Load horoscope schedule configuration."""
    try:
        return json.loads(HOROSCOPE_SCHEDULE_FILE.read_text())
    except Exception as e:
        logger.error("Could not load horoscope schedule: %s", e)
        return {"mode": "rotation", "signs": ["scorpio"]}


def get_current_sign(schedule):
    """Determine which zodiac sign to display based on current hour and schedule."""
    current_hour = datetime.datetime.now().hour
    mode = schedule.get("mode", "rotation")

    if mode == "hour_map":
        hours = schedule.get("hours", {})
        sign = hours.get(str(current_hour), hours.get("default", "scorpio"))
        return sign if sign in ZODIAC_SIGNS else "scorpio"

    # Rotation mode: cycle through configured signs by hour
    signs = schedule.get("signs", ["scorpio"])
    valid_signs = [s for s in signs if s in ZODIAC_SIGNS] or ["scorpio"]
    return valid_signs[current_hour % len(valid_signs)]


def load_cache():
    """Load horoscope cache, pruning old entries."""
    if not CACHE_FILE.exists():
        return {}
    try:
        cache = json.loads(CACHE_FILE.read_text())
        cutoff = (
            datetime.datetime.now() - datetime.timedelta(days=CACHE_MAX_AGE_DAYS)
        ).isoformat()
        pruned = {k: v for k, v in cache.items() if v.get("date", "") >= cutoff[:10]}
        return pruned
    except Exception:
        return {}


def save_cache(cache):
    """Write horoscope cache to disk."""
    try:
        CACHE_FILE.write_text(json.dumps(cache, indent=2))
    except Exception as e:
        logger.warning("Could not save cache: %s", e)


def fetch_horoscope(api_key, sign):
    """Fetch today's horoscope from API Ninjas with retry."""
    for attempt in range(3):
        try:
            resp = requests.get(
                API_NINJAS_URL,
                params={"sign": sign},
                headers={"X-Api-Key": api_key},
                timeout=10,
            )
            if resp.status_code == 429:
                logger.warning("Rate limited, attempt %d/3", attempt + 1)
                import time
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            data = resp.json()
            return data.get("horoscope", "")
        except Exception as e:
            logger.error("API request failed (attempt %d): %s", attempt + 1, e)
    return None


def get_horoscope_cached(api_key, sign):
    """Get horoscope with cache and fallback to yesterday's."""
    today = datetime.date.today().isoformat()
    cache_key = f"{sign}_{today}"

    cache = load_cache()

    # Check today's cache
    if cache_key in cache:
        logger.info("Using cached horoscope for %s", sign)
        return cache[cache_key]["text"]

    # Fetch fresh
    text = fetch_horoscope(api_key, sign)
    if text:
        cache[cache_key] = {"text": text, "date": today}
        save_cache(cache)
        return text

    # Fallback to yesterday
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    yesterday_key = f"{sign}_{yesterday}"
    if yesterday_key in cache:
        logger.warning("Using yesterday's horoscope for %s", sign)
        return cache[yesterday_key]["text"]

    return None


def main():
    api_key = load_secrets()
    if not api_key:
        logger.error("No API key available. Exiting.")
        return

    schedule = load_schedule()
    sign = get_current_sign(schedule)
    logger.info("Displaying horoscope for: %s", sign)

    horoscope_text = get_horoscope_cached(api_key, sign)
    if not horoscope_text:
        logger.error("Could not get horoscope for %s. Exiting.", sign)
        return

    renderer = EPaperRenderer()
    if not renderer.init_display():
        return

    try:
        # Zodiac symbol image
        zodiac_image = IMAGES_DIR / f"{sign}.bmp"
        if zodiac_image.exists():
            renderer.draw_header(
                image_path=str(zodiac_image),
                title=f"{sign.title()} Horoscope",
                title_color="red",
            )
        else:
            renderer.draw_header(title=f"{sign.title()} Horoscope", title_color="red")

        renderer.draw_body_text(horoscope_text)
        renderer.draw_footer()
        renderer.render()
        renderer.record_health("horoscope")
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error("Rendering error: %s", e)
    finally:
        renderer.cleanup()


if __name__ == "__main__":
    main()
