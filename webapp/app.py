"""Flask application for ePaper Frame setup wizard and settings page.

Operates in two modes:
- Setup mode (no config/setup_complete.flag): serves captive portal wizard
- Normal mode (flag exists): serves settings page at epaper-frame.local
"""

import os
import sys
import json
import subprocess

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

from lib.paths import SETUP_COMPLETE_FLAG, CONFIG_DIR
from lib.constants import ZODIAC_SIGNS, CONTENT_TYPES, SCHEDULE_MINUTES
from lib.logging_config import get_logger

logger = get_logger("webapp")

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Lazy imports to avoid circular issues and allow mocking
_config_manager = None
_wifi_manager = None
_captive_portal = None


def get_config_manager():
    global _config_manager
    if _config_manager is None:
        from webapp import config_manager as cm
        _config_manager = cm
    return _config_manager


def get_wifi_manager():
    global _wifi_manager
    if _wifi_manager is None:
        from webapp import wifi_manager as wm
        _wifi_manager = wm
    return _wifi_manager


def get_captive_portal():
    global _captive_portal
    if _captive_portal is None:
        from webapp import captive_portal as cp
        _captive_portal = cp
    return _captive_portal


def is_setup_complete():
    return SETUP_COMPLETE_FLAG.exists()


# ---------------------------------------------------------------------------
# Captive Portal: redirect all unknown requests to wizard during setup
# ---------------------------------------------------------------------------

@app.before_request
def captive_portal_redirect():
    """During setup mode, redirect all non-wizard requests to the wizard."""
    if is_setup_complete():
        return None  # Normal mode, no redirect

    allowed_prefixes = ("/wizard", "/static", "/api")
    if not any(request.path.startswith(p) for p in allowed_prefixes):
        return redirect(url_for("wizard_welcome"))


# ---------------------------------------------------------------------------
# Root route
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if is_setup_complete():
        return redirect(url_for("settings_dashboard"))
    return redirect(url_for("wizard_welcome"))


# ---------------------------------------------------------------------------
# Setup Wizard Routes
# ---------------------------------------------------------------------------

@app.route("/wizard/welcome")
def wizard_welcome():
    return render_template("wizard/welcome.html")


@app.route("/wizard/wifi", methods=["GET", "POST"])
def wizard_wifi():
    wm = get_wifi_manager()

    if request.method == "POST":
        ssid = request.form.get("ssid", "").strip()
        password = request.form.get("password", "")
        country_code = request.form.get("country_code", "US")

        if not ssid or not password:
            return render_template(
                "wizard/wifi.html",
                error="SSID and password are required.",
                networks=wm.scan_networks(),
            )

        # Store WiFi config in session for later
        _store_wizard_data("wifi", {
            "ssid": ssid,
            "password": password,
            "country_code": country_code,
        })

        # Test connection
        success = wm.connect_to_network(ssid, password, country_code)
        if not success:
            return render_template(
                "wizard/wifi.html",
                error="Could not connect to that network. Check credentials and try again.",
                networks=wm.scan_networks(),
            )

        return redirect(url_for("wizard_reddit"))

    networks = wm.scan_networks()
    return render_template("wizard/wifi.html", networks=networks)


@app.route("/wizard/reddit", methods=["GET", "POST"])
def wizard_reddit():
    cm = get_config_manager()

    if request.method == "POST":
        client_id = request.form.get("client_id", "").strip()
        client_secret = request.form.get("client_secret", "").strip()
        user_agent = request.form.get("user_agent", "ePaperFrame/1.0").strip()

        if not client_id or not client_secret:
            return render_template(
                "wizard/reddit.html",
                error="Client ID and Secret are required.",
            )

        # Test credentials
        if cm.test_reddit_credentials(client_id, client_secret, user_agent):
            _store_wizard_data("reddit", {
                "client_id": client_id,
                "client_secret": client_secret,
                "user_agent": user_agent,
            })
            return render_template(
                "wizard/reddit.html",
                test_result="Successfully connected to Reddit!",
                proceed=True,
            )
        else:
            return render_template(
                "wizard/reddit.html",
                error="Could not authenticate with Reddit. Check your credentials.",
            )

    return render_template("wizard/reddit.html")


@app.route("/wizard/weather", methods=["GET", "POST"])
def wizard_weather():
    cm = get_config_manager()
    wifi_data = _get_wizard_data("wifi") or {}
    default_country = wifi_data.get("country_code", "US")

    if request.method == "POST":
        api_key = request.form.get("api_key", "").strip()
        zip_code = request.form.get("zip_code", "").strip()
        country_code = request.form.get("country_code", default_country).strip()

        if not api_key or not zip_code:
            return render_template(
                "wizard/weather.html",
                error="API key and zip code are required.",
                default_country=default_country,
            )

        result = cm.test_openweather_key(api_key, zip_code, country_code)
        if result:
            _store_wizard_data("weather", {
                "api_key": api_key,
                "zip_code": zip_code,
                "country_code": country_code,
            })
            return render_template(
                "wizard/weather.html",
                test_result=f"Found: {result['city']} \u2014 {result['temp']}\u00b0F, {result['description']}",
                default_country=country_code,
                proceed=True,
            )
        else:
            return render_template(
                "wizard/weather.html",
                error="Could not verify API key. Check your credentials and try again.",
                default_country=default_country,
            )

    return render_template("wizard/weather.html", default_country=default_country)


@app.route("/wizard/horoscope", methods=["GET", "POST"])
def wizard_horoscope():
    cm = get_config_manager()

    if request.method == "POST":
        api_key = request.form.get("api_key", "").strip()
        mode = request.form.get("mode", "rotation")

        if not api_key:
            return render_template(
                "wizard/horoscope.html",
                error="API key is required.",
                zodiac_signs=ZODIAC_SIGNS,
            )

        # Test API key
        result = cm.test_api_ninjas_key(api_key)
        if not result:
            return render_template(
                "wizard/horoscope.html",
                error="Could not verify API key.",
                zodiac_signs=ZODIAC_SIGNS,
            )

        # Parse schedule based on mode
        if mode == "rotation":
            signs = request.form.getlist("signs")
            if not signs:
                signs = ["scorpio"]
            schedule_data = {"mode": "rotation", "signs": signs}
        else:
            hours = {}
            for h in range(24):
                sign = request.form.get(f"hour_{h}", "")
                if sign and sign != "skip":
                    hours[str(h)] = sign
            default_sign = request.form.get("default_sign", "scorpio")
            hours["default"] = default_sign
            schedule_data = {"mode": "hour_map", "hours": hours}

        _store_wizard_data("horoscope", {
            "api_key": api_key,
            "schedule": schedule_data,
        })

        return render_template(
            "wizard/horoscope.html",
            test_result=f"Success! Here's a preview: {result[:100]}...",
            zodiac_signs=ZODIAC_SIGNS,
            proceed=True,
        )

    return render_template("wizard/horoscope.html", zodiac_signs=ZODIAC_SIGNS)


@app.route("/wizard/schedule", methods=["GET", "POST"])
def wizard_schedule():
    if request.method == "POST":
        wake_time = request.form.get("wake_time", "07:00")
        sleep_time = request.form.get("sleep_time", "22:00")
        slots = {}
        for minute in SCHEDULE_MINUTES:
            content = request.form.get(f"slot_{minute}", "dadjokes")
            slots[str(minute)] = content

        _store_wizard_data("schedule", {
            "wake_time": wake_time,
            "sleep_time": sleep_time,
            "slots": slots,
        })
        return redirect(url_for("wizard_review"))

    return render_template(
        "wizard/schedule.html",
        content_types=CONTENT_TYPES,
        schedule_minutes=SCHEDULE_MINUTES,
    )


@app.route("/wizard/review")
def wizard_review():
    """Show summary of all wizard data for confirmation."""
    wifi = _get_wizard_data("wifi") or {}
    reddit = _get_wizard_data("reddit") or {}
    weather = _get_wizard_data("weather") or {}
    horoscope = _get_wizard_data("horoscope") or {}
    schedule = _get_wizard_data("schedule") or {}

    return render_template(
        "wizard/review.html",
        wifi=wifi,
        reddit=reddit,
        weather=weather,
        horoscope=horoscope,
        schedule=schedule,
    )


@app.route("/wizard/complete", methods=["POST"])
def wizard_complete():
    """Apply all wizard settings and complete setup."""
    cm = get_config_manager()

    try:
        wifi = _get_wizard_data("wifi") or {}
        reddit = _get_wizard_data("reddit") or {}
        weather = _get_wizard_data("weather") or {}
        horoscope = _get_wizard_data("horoscope") or {}
        schedule = _get_wizard_data("schedule") or {}

        # Write secrets
        secrets = {
            "REDDIT_CLIENT_ID": reddit.get("client_id", ""),
            "REDDIT_CLIENT_SECRET": reddit.get("client_secret", ""),
            "REDDIT_USER_AGENT": reddit.get("user_agent", "ePaperFrame/1.0"),
            "OPENWEATHER_API_KEY": weather.get("api_key", ""),
            "OPENWEATHER_ZIP": weather.get("zip_code", ""),
            "OPENWEATHER_COUNTRY": weather.get("country_code", "US"),
            "API_NINJAS_KEY": horoscope.get("api_key", ""),
        }
        cm.write_secrets(secrets)

        # Write horoscope schedule
        cm.write_horoscope_schedule(horoscope.get("schedule", {"mode": "rotation", "signs": ["scorpio"]}))

        # Generate content scripts from templates
        cm.generate_content_scripts()

        # Install crontab
        cm.write_schedule(
            schedule.get("wake_time", "07:00"),
            schedule.get("sleep_time", "22:00"),
            schedule.get("slots", {"0": "dadjokes", "15": "showerthoughts", "30": "weatherstation", "45": "horoscope"}),
        )

        # Mark setup complete
        cm.mark_setup_complete()

        logger.info("Setup completed successfully!")

        # Stop AP mode and reboot
        try:
            cp = get_captive_portal()
            cp.stop_ap_mode()
        except Exception as e:
            logger.warning("Could not stop AP mode: %s", e)

        # Clear wizard data
        _clear_wizard_data()

        flash("Setup complete! Your device will restart now.", "success")

        # Schedule a reboot in 5 seconds
        try:
            subprocess.Popen(["sudo", "shutdown", "-r", "+0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.warning("Could not schedule reboot: %s", e)

        return render_template("wizard/welcome.html")  # Will show briefly before reboot

    except Exception as e:
        logger.error("Setup failed: %s", e)
        flash(f"Setup failed: {e}", "error")
        return redirect(url_for("wizard_review"))


# ---------------------------------------------------------------------------
# Settings Routes (Normal Mode)
# ---------------------------------------------------------------------------

@app.route("/settings")
def settings_dashboard():
    cm = get_config_manager()
    wm = get_wifi_manager()

    health = cm.read_health()
    connection = wm.get_current_connection()

    return render_template(
        "settings/dashboard.html",
        health=health,
        connection=connection,
        active_tab="dashboard",
    )


@app.route("/settings/wifi", methods=["GET", "POST"])
def settings_wifi():
    wm = get_wifi_manager()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "connect":
            ssid = request.form.get("ssid", "").strip()
            password = request.form.get("password", "")
            country_code = request.form.get("country_code", "US")
            if wm.connect_to_network(ssid, password, country_code):
                flash(f"Connected to {ssid}", "success")
            else:
                flash(f"Failed to connect to {ssid}", "error")

        elif action == "remove":
            ssid = request.form.get("ssid", "")
            if wm.remove_network(ssid):
                flash(f"Removed {ssid}", "success")
            else:
                flash("Cannot remove network (may be the last one)", "error")

        return redirect(url_for("settings_wifi"))

    return render_template(
        "settings/wifi.html",
        connection=wm.get_current_connection(),
        saved_networks=wm.get_saved_networks(),
        active_tab="wifi",
    )


@app.route("/settings/content", methods=["GET", "POST"])
def settings_content():
    cm = get_config_manager()

    if request.method == "POST":
        secrets = cm.read_secrets()

        # Update only provided fields
        for key in ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT",
                     "OPENWEATHER_API_KEY", "OPENWEATHER_ZIP", "OPENWEATHER_COUNTRY",
                     "API_NINJAS_KEY"]:
            value = request.form.get(key, "").strip()
            if value:
                secrets[key] = value

        cm.write_secrets(secrets)
        cm.generate_content_scripts()
        flash("Content sources updated", "success")
        return redirect(url_for("settings_content"))

    secrets = cm.read_secrets()
    # Mask secrets for display
    masked = {}
    for k, v in secrets.items():
        if v and len(v) > 4:
            masked[k] = "****" + v[-4:]
        else:
            masked[k] = "****" if v else "(not set)"

    return render_template(
        "settings/content.html",
        secrets=masked,
        active_tab="content",
    )


@app.route("/settings/horoscope", methods=["GET", "POST"])
def settings_horoscope():
    cm = get_config_manager()

    if request.method == "POST":
        mode = request.form.get("mode", "rotation")
        if mode == "rotation":
            signs = request.form.getlist("signs") or ["scorpio"]
            schedule = {"mode": "rotation", "signs": signs}
        else:
            hours = {}
            for h in range(24):
                sign = request.form.get(f"hour_{h}", "")
                if sign and sign != "skip":
                    hours[str(h)] = sign
            hours["default"] = request.form.get("default_sign", "scorpio")
            schedule = {"mode": "hour_map", "hours": hours}

        cm.write_horoscope_schedule(schedule)
        flash("Horoscope settings updated", "success")
        return redirect(url_for("settings_horoscope"))

    return render_template(
        "settings/horoscope.html",
        schedule=cm.read_horoscope_schedule(),
        zodiac_signs=ZODIAC_SIGNS,
        active_tab="horoscope",
    )


@app.route("/settings/schedule", methods=["GET", "POST"])
def settings_schedule():
    cm = get_config_manager()

    if request.method == "POST":
        wake_time = request.form.get("wake_time", "07:00")
        sleep_time = request.form.get("sleep_time", "22:00")
        slots = {}
        for minute in SCHEDULE_MINUTES:
            slots[str(minute)] = request.form.get(f"slot_{minute}", "dadjokes")

        cm.write_schedule(wake_time, sleep_time, slots)
        flash("Schedule updated", "success")
        return redirect(url_for("settings_schedule"))

    schedule = cm.read_schedule()
    return render_template(
        "settings/schedule.html",
        schedule=schedule,
        content_types=CONTENT_TYPES,
        schedule_minutes=SCHEDULE_MINUTES,
        active_tab="schedule",
    )


@app.route("/settings/system")
def settings_system():
    cm = get_config_manager()
    health = cm.read_health()

    # System info
    system_info = _get_system_info()

    # Last 50 log lines
    from lib.paths import LOGS_DIR
    log_file = LOGS_DIR / "epaper-frame.log"
    logs = ""
    if log_file.exists():
        lines = log_file.read_text().splitlines()
        logs = "\n".join(lines[-50:])

    return render_template(
        "settings/system.html",
        health=health,
        system_info=system_info,
        logs=logs,
        active_tab="system",
    )


@app.route("/settings/restart", methods=["POST"])
def settings_restart():
    try:
        subprocess.Popen(["sudo", "shutdown", "-r", "+0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        flash("Restarting device...", "success")
    except Exception as e:
        flash(f"Could not restart: {e}", "error")
    return redirect(url_for("settings_system"))


@app.route("/settings/reset-setup", methods=["POST"])
def settings_reset_setup():
    """Remove setup flag to re-enter wizard on next boot."""
    try:
        if SETUP_COMPLETE_FLAG.exists():
            SETUP_COMPLETE_FLAG.unlink()
        flash("Setup flag removed. Restarting into setup mode...", "success")
        subprocess.Popen(["sudo", "shutdown", "-r", "+0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        flash(f"Could not reset: {e}", "error")
    return redirect(url_for("settings_system"))


# ---------------------------------------------------------------------------
# API endpoints for AJAX validation in wizard
# ---------------------------------------------------------------------------

@app.route("/api/test/reddit", methods=["POST"])
def api_test_reddit():
    cm = get_config_manager()
    data = request.get_json()
    success = cm.test_reddit_credentials(
        data.get("client_id", ""),
        data.get("client_secret", ""),
        data.get("user_agent", "ePaperFrame/1.0"),
    )
    return jsonify({"success": success})


@app.route("/api/test/weather", methods=["POST"])
def api_test_weather():
    cm = get_config_manager()
    data = request.get_json()
    result = cm.test_openweather_key(
        data.get("api_key", ""),
        data.get("zip_code", ""),
        data.get("country_code", "US"),
    )
    if result:
        return jsonify({"success": True, **result})
    return jsonify({"success": False})


@app.route("/api/test/ninjas", methods=["POST"])
def api_test_ninjas():
    cm = get_config_manager()
    data = request.get_json()
    result = cm.test_api_ninjas_key(data.get("api_key", ""))
    return jsonify({"success": bool(result), "preview": result[:200] if result else ""})


@app.route("/api/wifi/scan")
def api_wifi_scan():
    wm = get_wifi_manager()
    return jsonify(wm.scan_networks())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Wizard data storage (in-memory, survives across requests within same process)
_wizard_data = {}


def _store_wizard_data(step, data):
    _wizard_data[step] = data


def _get_wizard_data(step):
    return _wizard_data.get(step)


def _clear_wizard_data():
    _wizard_data.clear()


def _get_system_info():
    """Gather system information for the settings page."""
    info = {
        "hostname": "epaper-frame",
        "ip_address": "unknown",
        "uptime": "unknown",
        "cpu_temp": "unknown",
        "disk_usage": "unknown",
    }

    try:
        result = subprocess.run(["hostname"], capture_output=True, text=True, timeout=5)
        info["hostname"] = result.stdout.strip()
    except Exception:
        pass

    try:
        result = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5)
        info["ip_address"] = result.stdout.strip().split()[0] if result.stdout.strip() else "unknown"
    except Exception:
        pass

    try:
        result = subprocess.run(["uptime", "-p"], capture_output=True, text=True, timeout=5)
        info["uptime"] = result.stdout.strip()
    except Exception:
        pass

    try:
        temp_file = "/sys/class/thermal/thermal_zone0/temp"
        if os.path.exists(temp_file):
            with open(temp_file) as f:
                temp_c = int(f.read().strip()) / 1000
                info["cpu_temp"] = f"{temp_c:.1f}\u00b0C / {temp_c * 9/5 + 32:.1f}\u00b0F"
    except Exception:
        pass

    try:
        result = subprocess.run(["df", "-h", "/"], capture_output=True, text=True, timeout=5)
        lines = result.stdout.strip().split("\n")
        if len(lines) > 1:
            parts = lines[1].split()
            info["disk_usage"] = f"{parts[2]} used / {parts[1]} total ({parts[4]})"
    except Exception:
        pass

    return info


# ---------------------------------------------------------------------------
# Entry point for development
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    app.run(host="0.0.0.0", port=80, debug=True)
