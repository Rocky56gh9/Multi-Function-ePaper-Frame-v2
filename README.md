# Multi-Function ePaper Frame v2

A Raspberry Pi-powered e-paper display that cycles through dad jokes, shower thoughts, weather forecasts, and horoscopes on a Waveshare 7.5" tri-color display. Features a captive portal setup wizard — no terminal access required.

## What It Does

- **Dad Jokes** from r/dadjokes via Reddit API
- **Shower Thoughts** from r/Showerthoughts via Reddit API
- **Weather** with 5-day forecast via OpenWeather 3.0 API
- **Horoscopes** via API Ninjas (rotation or hourly schedule)
- **Sleep mode** displays a standby image during off-hours

Content rotates on a configurable 15-minute schedule between wake and sleep times.

## Hardware

- Raspberry Pi Zero WH or Zero 2 W
- [Waveshare 7.5" tri-color e-paper display (V2)](https://www.waveshare.com/7.5inch-e-paper-hat-b.htm) — 800x480, black + red
- SPI connection via GPIO header

## Setup

### Option A: Pre-built Image (Recommended)

1. Flash the pre-built image to an SD card using [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
2. Insert the SD card and power on
3. Connect to the **ePaper-Frame-Setup** WiFi network from your phone or laptop
4. The setup wizard opens automatically — follow the 7 steps:
   - Welcome & prerequisites
   - WiFi configuration (with live connection test)
   - Reddit API credentials (with live validation)
   - OpenWeather API key + location (with live validation)
   - Horoscope settings (with live validation)
   - Display schedule (wake/sleep times, content rotation)
   - Review & confirm
5. The device reboots, connects to your WiFi, and starts displaying content

### Option B: Manual Install

```bash
# Start from Raspberry Pi OS Lite (Legacy 32-bit Bullseye)
# Enable SPI via raspi-config

git clone https://github.com/Rocky56gh9/Multi-Function-ePaper-Frame-v2.git ~/Multi-Function-ePaper-Frame-v2
cd ~/Multi-Function-ePaper-Frame-v2
chmod +x setup_project.sh
./setup_project.sh
```

After installation, the setup wizard starts on next boot. Or configure via terminal:

```bash
python3 run_all_configs.py
```

## Settings Page

After setup, access settings at **http://epaper-frame.local** from any device on the same network.

| Tab | What You Can Do |
|-----|----------------|
| WiFi | Change network, view connection status |
| Content Sources | Update API keys with live test buttons |
| Horoscope | Change zodiac signs, switch rotation/hour-map mode |
| Schedule | Adjust wake/sleep times, reassign content slots |
| System | View device status, restart, view logs, re-enter setup mode |

## API Keys Required

You'll need free API keys from:

- **Reddit** — [Create an app](https://www.reddit.com/prefs/apps) (script type)
- **OpenWeather** — [Sign up](https://openweathermap.org/api) (free tier works)
- **API Ninjas** — [Sign up](https://api-ninjas.com/) (free tier works)

## Project Structure

```
├── lib/                    # Shared modules (renderer, paths, constants, logging, hardware)
├── webapp/                 # Flask web app (setup wizard + settings page)
│   ├── app.py              # Routes for wizard and settings
│   ├── config_manager.py   # Centralized config I/O
│   ├── wifi_manager.py     # WiFi scanning and connection
│   ├── captive_portal.py   # AP mode management
│   └── templates/          # Jinja2 HTML templates
├── templates/              # Display script templates (dadjokes, showerthoughts, weather)
├── scripts/                # Runtime scripts (horoscope_display, sleep)
├── config/                 # Runtime config files (gitignored except example)
├── images/                 # BMP assets for e-paper display
├── system/                 # systemd services, hostapd/dnsmasq configs
├── run_all_configs.py      # Terminal-based config (power-user fallback)
└── setup_project.sh        # System dependency installer
```

## How It Works

**First boot (Setup Mode):**
The Pi broadcasts its own WiFi network. A captive portal auto-opens on your phone/laptop with a step-by-step wizard. API credentials are validated live at each step.

**Normal operation:**
Cron jobs run display scripts every 15 minutes. Each script fetches content from its API, renders it on the e-paper display using the shared renderer, and records health status.

**Architecture decisions:**
- Flask serves both the setup wizard and settings page
- `config_manager.py` is the single source of truth for all config files
- `epaper_renderer.py` eliminates rendering code duplication across content scripts
- mDNS via avahi for `epaper-frame.local` hostname
- No authentication on settings (local network, single-user device)

## Differences from v1

This is a ground-up rewrite of [Multi-Function-ePaper-Frame](https://github.com/Rocky56gh9/Multi-Function-ePaper-Frame):

- Captive portal setup wizard (no terminal needed)
- Web-based settings page at `epaper-frame.local`
- Shared rendering module (was duplicated across 3 scripts)
- Centralized config management (was scattered across 6 config scripts)
- Named constants (no more magic numbers)
- Centralized logging with rotation
- SPI/GPIO pre-flight checks
- Health monitoring
- Pinned dependencies in `requirements.txt`
- Removed 12 legacy zodiac scripts (72KB dead code)

## License

MIT
