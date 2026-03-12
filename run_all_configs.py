#!/usr/bin/env python3
"""Terminal-based configuration orchestrator (power-user fallback).

This provides the same interactive setup flow as the web wizard but via
terminal prompts. Useful for users who prefer SSH access or when the
web wizard is unavailable.

The web-based setup wizard (webapp/) is the primary configuration method.
"""

import sys
import os
import json
import getpass

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from lib.paths import CONFIG_DIR, SECRETS_FILE, HOROSCOPE_SCHEDULE_FILE
from lib.constants import ZODIAC_SIGNS, CONTENT_TYPES, SCHEDULE_MINUTES


def configure_reddit():
    """Collect Reddit API credentials."""
    print("\n--- Reddit API Setup ---")
    print("Create an app at: https://www.reddit.com/prefs/apps/")
    print("Select 'script' as the app type.\n")

    client_id = input("Reddit Client ID: ").strip()
    client_secret = input("Reddit Client Secret: ").strip()
    user_agent = input("User Agent [ePaperFrame/1.0]: ").strip() or "ePaperFrame/1.0"

    return {
        "REDDIT_CLIENT_ID": client_id,
        "REDDIT_CLIENT_SECRET": client_secret,
        "REDDIT_USER_AGENT": user_agent,
    }


def configure_weather():
    """Collect OpenWeather API credentials."""
    print("\n--- OpenWeather API Setup ---")
    print("Get an API key at: https://openweathermap.org/api\n")

    api_key = input("OpenWeather API Key: ").strip()
    zip_code = input("Zip Code: ").strip()
    country_code = input("Country Code [US]: ").strip() or "US"

    return {
        "OPENWEATHER_API_KEY": api_key,
        "OPENWEATHER_ZIP": zip_code,
        "OPENWEATHER_COUNTRY": country_code,
    }


def configure_horoscope():
    """Collect API Ninjas key and horoscope schedule."""
    print("\n--- Horoscope Setup ---")
    print("Get an API key at: https://api-ninjas.com/\n")

    api_key = getpass.getpass("API Ninjas Key (hidden): ").strip()

    print("\nSchedule modes:")
    print("1. Rotation - cycle through selected signs")
    print("2. Hour Map - assign a specific sign to each hour")
    mode_choice = input("Choose mode [1]: ").strip()

    schedule = {}
    if mode_choice == "2":
        schedule["mode"] = "hour_map"
        hours = {}
        print(f"\nValid signs: {', '.join(ZODIAC_SIGNS)}")
        default = input("Default sign [scorpio]: ").strip().lower() or "scorpio"
        hours["default"] = default if default in ZODIAC_SIGNS else "scorpio"

        for h in range(24):
            sign = input(f"  Hour {h:02d} [{hours['default']}]: ").strip().lower()
            if sign and sign in ZODIAC_SIGNS:
                hours[str(h)] = sign
        schedule["hours"] = hours
    else:
        schedule["mode"] = "rotation"
        print(f"\nValid signs: {', '.join(ZODIAC_SIGNS)}")
        signs_input = input("Signs to rotate (comma-separated) [scorpio]: ").strip()
        signs = [s.strip().lower() for s in signs_input.split(",") if s.strip()]
        signs = [s for s in signs if s in ZODIAC_SIGNS] or ["scorpio"]
        schedule["signs"] = signs

    return api_key, schedule


def configure_schedule():
    """Collect display schedule."""
    print("\n--- Display Schedule ---")

    wake_time = input("Wake time (HH:MM) [07:00]: ").strip() or "07:00"
    sleep_time = input("Sleep time (HH:MM) [22:00]: ").strip() or "22:00"

    print("\nContent types:")
    for i, ct in enumerate(CONTENT_TYPES, 1):
        print(f"  {i}. {ct}")

    slots = {}
    for minute in SCHEDULE_MINUTES:
        choice = input(f"  Content at :{minute:02d} [1]: ").strip()
        try:
            idx = int(choice) - 1
            slots[str(minute)] = CONTENT_TYPES[idx]
        except (ValueError, IndexError):
            slots[str(minute)] = CONTENT_TYPES[0]

    return wake_time, sleep_time, slots


def main():
    print("=" * 50)
    print("ePaper Frame - Terminal Configuration")
    print("=" * 50)

    # Ensure config dir exists
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    # Import config manager (after path setup)
    from webapp.config_manager import (
        write_secrets,
        write_horoscope_schedule,
        write_schedule,
        generate_content_scripts,
        mark_setup_complete,
    )

    # Collect all configuration
    reddit_config = configure_reddit()
    weather_config = configure_weather()
    ninjas_key, horoscope_schedule = configure_horoscope()
    wake_time, sleep_time, slots = configure_schedule()

    # Write secrets
    secrets = {
        **reddit_config,
        **weather_config,
        "API_NINJAS_KEY": ninjas_key,
    }
    write_secrets(secrets)
    print("\nSecrets saved.")

    # Write horoscope schedule
    write_horoscope_schedule(horoscope_schedule)
    print("Horoscope schedule saved.")

    # Generate content scripts
    generate_content_scripts()
    print("Content scripts generated.")

    # Install crontab
    write_schedule(wake_time, sleep_time, slots)
    print("Crontab installed.")

    # Mark setup complete
    mark_setup_complete()
    print("\nSetup complete! Your ePaper Frame is ready.")
    print("Access settings at: http://epaper-frame.local")


if __name__ == "__main__":
    main()
