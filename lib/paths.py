"""Centralized path resolution. All file paths derive from BASE_DIR."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

CONFIG_DIR = BASE_DIR / "config"
SCRIPTS_DIR = BASE_DIR / "scripts"
TEMPLATES_DIR = BASE_DIR / "templates"
IMAGES_DIR = BASE_DIR / "images"
LOGS_DIR = BASE_DIR / "logs"
WEBAPP_DIR = BASE_DIR / "webapp"
SYSTEM_DIR = BASE_DIR / "system"

# Runtime config files
SECRETS_FILE = CONFIG_DIR / "secrets.json"
HOROSCOPE_SCHEDULE_FILE = CONFIG_DIR / "horoscope_schedule.json"
HEALTH_FILE = CONFIG_DIR / "health.json"
SETUP_COMPLETE_FLAG = CONFIG_DIR / "setup_complete.flag"

# Waveshare e-Paper library path (standard install location on Pi)
WAVESHARE_LIB = Path.home() / "e-Paper" / "RaspberryPi_JetsonNano" / "python" / "lib"

# Font path (DejaVu Sans, standard on Raspberry Pi OS)
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
