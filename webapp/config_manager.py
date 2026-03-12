"""Centralized configuration I/O for the ePaper Frame.

Single source of truth for reading/writing all config files:
secrets.json, horoscope_schedule.json, health.json, crontab, and
generated scripts from templates.
"""

import json
import os
import subprocess
import tempfile

from lib.paths import (
    BASE_DIR,
    CONFIG_DIR,
    SECRETS_FILE,
    HOROSCOPE_SCHEDULE_FILE,
    HEALTH_FILE,
    SETUP_COMPLETE_FLAG,
    TEMPLATES_DIR,
    SCRIPTS_DIR,
)
from lib.logging_config import get_logger

logger = get_logger("config_manager")


# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------

def read_secrets():
    """Read API credentials from secrets.json."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not SECRETS_FILE.exists():
        return {}
    try:
        return json.loads(SECRETS_FILE.read_text())
    except Exception as e:
        logger.error("Could not read secrets: %s", e)
        return {}


def write_secrets(data):
    """Write API credentials to secrets.json with restrictive permissions."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        SECRETS_FILE.write_text(json.dumps(data, indent=2))
        os.chmod(SECRETS_FILE, 0o600)
        logger.info("Secrets written to %s", SECRETS_FILE)
    except Exception as e:
        logger.error("Could not write secrets: %s", e)
        raise


def test_reddit_credentials(client_id, client_secret, user_agent):
    """Test Reddit API credentials. Returns True on success."""
    try:
        import praw
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
        )
        # Try to access a subreddit to verify auth
        reddit.subreddit("test").hot(limit=1)
        for _ in reddit.subreddit("test").hot(limit=1):
            pass
        logger.info("Reddit credentials verified")
        return True
    except Exception as e:
        logger.error("Reddit auth failed: %s", e)
        return False


def test_openweather_key(api_key, zip_code, country_code):
    """Test OpenWeather API key. Returns dict with city/temp on success, None on failure."""
    try:
        import requests
        # Geocode first
        geo_resp = requests.get(
            "http://api.openweathermap.org/geo/1.0/zip",
            params={"zip": f"{zip_code},{country_code}", "appid": api_key},
            timeout=10,
        )
        geo_resp.raise_for_status()
        geo = geo_resp.json()

        # Get current weather
        weather_resp = requests.get(
            "https://api.openweathermap.org/data/3.0/onecall",
            params={
                "lat": geo["lat"],
                "lon": geo["lon"],
                "appid": api_key,
                "units": "imperial",
                "exclude": "minutely,hourly,daily,alerts",
            },
            timeout=10,
        )
        weather_resp.raise_for_status()
        weather = weather_resp.json()

        result = {
            "city": geo.get("name", "Unknown"),
            "temp": round(weather["current"]["temp"]),
            "description": weather["current"]["weather"][0]["description"].title(),
        }
        logger.info("OpenWeather verified: %s", result)
        return result
    except Exception as e:
        logger.error("OpenWeather test failed: %s", e)
        return None


def test_api_ninjas_key(api_key, sign="aries"):
    """Test API Ninjas key. Returns horoscope text on success, None on failure."""
    try:
        import requests
        resp = requests.get(
            "https://api.api-ninjas.com/v1/horoscope",
            params={"sign": sign},
            headers={"X-Api-Key": api_key},
            timeout=10,
        )
        resp.raise_for_status()
        text = resp.json().get("horoscope", "")
        logger.info("API Ninjas verified")
        return text
    except Exception as e:
        logger.error("API Ninjas test failed: %s", e)
        return None


# ---------------------------------------------------------------------------
# Horoscope Schedule
# ---------------------------------------------------------------------------

def read_horoscope_schedule():
    """Read horoscope schedule configuration."""
    if not HOROSCOPE_SCHEDULE_FILE.exists():
        return {"mode": "rotation", "signs": ["scorpio"]}
    try:
        return json.loads(HOROSCOPE_SCHEDULE_FILE.read_text())
    except Exception as e:
        logger.error("Could not read horoscope schedule: %s", e)
        return {"mode": "rotation", "signs": ["scorpio"]}


def write_horoscope_schedule(data):
    """Write horoscope schedule configuration."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        HOROSCOPE_SCHEDULE_FILE.write_text(json.dumps(data, indent=2))
        logger.info("Horoscope schedule written")
    except Exception as e:
        logger.error("Could not write horoscope schedule: %s", e)
        raise


# ---------------------------------------------------------------------------
# Display Schedule / Crontab
# ---------------------------------------------------------------------------

# Map content type names to script filenames
SCRIPT_MAP = {
    "dadjokes": "dadjokes.py",
    "showerthoughts": "showerthoughts.py",
    "weatherstation": "weatherstation.py",
    "horoscope": "horoscope_display.py",
}


def read_schedule():
    """Read current display schedule. Returns dict with wake/sleep times and slots."""
    schedule_file = CONFIG_DIR / "schedule.json"
    if schedule_file.exists():
        try:
            return json.loads(schedule_file.read_text())
        except Exception:
            pass
    return {
        "wake_time": "07:00",
        "sleep_time": "22:00",
        "slots": {"0": "dadjokes", "15": "showerthoughts", "30": "weatherstation", "45": "horoscope"},
    }


def write_schedule(wake_time, sleep_time, slots):
    """Generate and install crontab for display schedule.

    Args:
        wake_time: "HH:MM" format (24-hour)
        sleep_time: "HH:MM" format (24-hour)
        slots: dict mapping minute string ("0","15","30","45") to content type
    """
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    # Save schedule for reading later
    schedule_data = {
        "wake_time": wake_time,
        "sleep_time": sleep_time,
        "slots": slots,
    }
    (CONFIG_DIR / "schedule.json").write_text(json.dumps(schedule_data, indent=2))

    # Parse times
    start_hour = int(wake_time.split(":")[0])
    sleep_hour = int(sleep_time.split(":")[0])

    # Build crontab entries
    lines = [
        "# ePaper Frame display schedule",
        "# Auto-generated by config_manager. Do not edit manually.",
        "",
    ]

    python_path = "/usr/bin/python3"

    for hour in range(start_hour, sleep_hour):
        for minute_str, content_type in slots.items():
            minute = int(minute_str)
            script_name = SCRIPT_MAP.get(content_type)
            if not script_name:
                continue
            script_path = SCRIPTS_DIR / script_name
            lines.append(f"{minute} {hour} * * * {python_path} {script_path}")

    # Sleep script at sleep time
    sleep_script = SCRIPTS_DIR / "sleep.py"
    lines.append(f"0 {sleep_hour} * * * {python_path} {sleep_script}")
    lines.append("")

    # Write and install crontab
    crontab_content = "\n".join(lines)
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".crontab", delete=False) as f:
            f.write(crontab_content)
            temp_path = f.name

        subprocess.run(["crontab", temp_path], check=True, timeout=10)
        os.unlink(temp_path)
        logger.info("Crontab installed: %d content jobs + sleep", len(slots) * (sleep_hour - start_hour))
    except Exception as e:
        logger.error("Could not install crontab: %s", e)
        raise


# ---------------------------------------------------------------------------
# Script Generation
# ---------------------------------------------------------------------------

def generate_content_scripts():
    """Generate runtime scripts from templates with injected credentials."""
    secrets = read_secrets()
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

    # Dad jokes
    _generate_script(
        TEMPLATES_DIR / "dadjokes_template.py",
        SCRIPTS_DIR / "dadjokes.py",
        {
            "{client_id}": secrets.get("REDDIT_CLIENT_ID", ""),
            "{client_secret}": secrets.get("REDDIT_CLIENT_SECRET", ""),
            "{user_agent}": secrets.get("REDDIT_USER_AGENT", "ePaperFrame/1.0"),
        },
    )

    # Shower thoughts
    _generate_script(
        TEMPLATES_DIR / "showerthoughts_template.py",
        SCRIPTS_DIR / "showerthoughts.py",
        {
            "{client_id}": secrets.get("REDDIT_CLIENT_ID", ""),
            "{client_secret}": secrets.get("REDDIT_CLIENT_SECRET", ""),
            "{user_agent}": secrets.get("REDDIT_USER_AGENT", "ePaperFrame/1.0"),
        },
    )

    # Weather station
    _generate_script(
        TEMPLATES_DIR / "weatherstation_template.py",
        SCRIPTS_DIR / "weatherstation.py",
        {
            "{api_key}": secrets.get("OPENWEATHER_API_KEY", ""),
            "{zip_code}": secrets.get("OPENWEATHER_ZIP", ""),
            "{country_code}": secrets.get("OPENWEATHER_COUNTRY", "US"),
        },
    )

    logger.info("Content scripts generated from templates")


def _generate_script(template_path, output_path, replacements):
    """Generate a script from a template with string replacements."""
    try:
        content = template_path.read_text()
        for placeholder, value in replacements.items():
            content = content.replace(placeholder, value)
        output_path.write_text(content)
        os.chmod(output_path, 0o755)
        logger.debug("Generated %s from %s", output_path.name, template_path.name)
    except Exception as e:
        logger.error("Could not generate %s: %s", output_path.name, e)
        raise


# ---------------------------------------------------------------------------
# Setup Completion
# ---------------------------------------------------------------------------

def mark_setup_complete():
    """Create the setup complete flag file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SETUP_COMPLETE_FLAG.write_text("setup completed\n")
    logger.info("Setup marked as complete")


def is_setup_complete():
    """Check if initial setup has been completed."""
    return SETUP_COMPLETE_FLAG.exists()


# ---------------------------------------------------------------------------
# Health Monitoring
# ---------------------------------------------------------------------------

def read_health():
    """Read health status for all content scripts."""
    if not HEALTH_FILE.exists():
        return {}
    try:
        return json.loads(HEALTH_FILE.read_text())
    except Exception:
        return {}


def record_health(script_name):
    """Record a successful update for a content script."""
    import datetime
    health = read_health()
    health[script_name] = {
        "last_success": datetime.datetime.now().isoformat(),
        "status": "ok",
    }
    try:
        HEALTH_FILE.write_text(json.dumps(health, indent=2))
    except Exception as e:
        logger.warning("Could not write health file: %s", e)
