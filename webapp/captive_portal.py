"""Captive portal management for initial device setup.

Manages hostapd (access point) and dnsmasq (DHCP + DNS redirect)
to create a captive portal that auto-opens the setup wizard on
connected devices.
"""

import os
import subprocess

from lib.logging_config import get_logger

logger = get_logger("captive_portal")

HOSTAPD_CONF = "/etc/hostapd/hostapd.conf"
DNSMASQ_CONF = "/etc/dnsmasq.d/epaper-frame.conf"
AP_IP = "192.168.4.1"


def _is_on_pi():
    """Check if running on a Raspberry Pi."""
    return os.path.exists("/proc/device-tree/model")


def _run(cmd, check=True):
    """Run a command with sudo, logging output."""
    try:
        result = subprocess.run(
            cmd if cmd[0] == "sudo" else ["sudo"] + cmd,
            capture_output=True, text=True, timeout=30,
        )
        if check and result.returncode != 0:
            logger.error("Command failed: %s\n%s", " ".join(cmd), result.stderr)
        return result.returncode == 0
    except Exception as e:
        logger.error("Command error: %s: %s", " ".join(cmd), e)
        return False


def start_ap_mode():
    """Start the access point for captive portal setup.

    Configures wlan0 with a static IP, starts hostapd and dnsmasq.
    """
    if not _is_on_pi():
        logger.warning("Not on Pi - AP mode unavailable. Wizard runs on localhost.")
        return True

    logger.info("Starting AP mode...")

    # Stop existing WiFi client
    _run(["sudo", "systemctl", "stop", "wpa_supplicant"], check=False)

    # Configure static IP on wlan0
    _run(["sudo", "ip", "addr", "flush", "dev", "wlan0"], check=False)
    _run(["sudo", "ip", "addr", "add", f"{AP_IP}/24", "dev", "wlan0"])
    _run(["sudo", "ip", "link", "set", "wlan0", "up"])

    # Start hostapd
    if not _run(["sudo", "systemctl", "start", "hostapd"]):
        logger.error("Failed to start hostapd")
        return False

    # Start dnsmasq
    if not _run(["sudo", "systemctl", "start", "dnsmasq"]):
        logger.error("Failed to start dnsmasq")
        return False

    logger.info("AP mode active: SSID=ePaper-Frame-Setup, IP=%s", AP_IP)
    return True


def stop_ap_mode():
    """Stop the access point and return to normal WiFi client mode."""
    if not _is_on_pi():
        logger.info("Dev mode: skipping AP stop")
        return True

    logger.info("Stopping AP mode...")

    _run(["sudo", "systemctl", "stop", "hostapd"], check=False)
    _run(["sudo", "systemctl", "stop", "dnsmasq"], check=False)
    _run(["sudo", "ip", "addr", "flush", "dev", "wlan0"], check=False)

    # Restart WiFi client
    _run(["sudo", "systemctl", "start", "wpa_supplicant"])

    logger.info("AP mode stopped, WiFi client restarted")
    return True


def is_ap_mode_active():
    """Check if hostapd is currently running."""
    if not _is_on_pi():
        return False
    try:
        result = subprocess.run(
            ["systemctl", "is-active", "hostapd"],
            capture_output=True, text=True, timeout=5,
        )
        return result.stdout.strip() == "active"
    except Exception:
        return False


def configure_hostapd(ssid="ePaper-Frame-Setup", channel=6):
    """Write hostapd configuration for the setup AP."""
    config = f"""# ePaper Frame Setup Access Point
interface=wlan0
driver=nl80211
ssid={ssid}
hw_mode=g
channel={channel}
wmm_enabled=0
macaddr_acl=0
auth_algs=1
wpa=0
"""
    try:
        if _is_on_pi():
            # Write via temp file + sudo mv
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=".conf", delete=False) as f:
                f.write(config)
                temp_path = f.name
            _run(["sudo", "cp", temp_path, HOSTAPD_CONF])
            os.unlink(temp_path)
        logger.info("hostapd configured: ssid=%s, channel=%d", ssid, channel)
        return True
    except Exception as e:
        logger.error("Could not configure hostapd: %s", e)
        return False


def configure_dnsmasq():
    """Write dnsmasq configuration for captive portal DHCP and DNS."""
    config = f"""# ePaper Frame Captive Portal
interface=wlan0
dhcp-range=192.168.4.2,192.168.4.20,255.255.255.0,24h
address=/#/{AP_IP}
no-resolv
no-poll
"""
    try:
        if _is_on_pi():
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=".conf", delete=False) as f:
                f.write(config)
                temp_path = f.name
            _run(["sudo", "cp", temp_path, DNSMASQ_CONF])
            os.unlink(temp_path)
        logger.info("dnsmasq configured for captive portal")
        return True
    except Exception as e:
        logger.error("Could not configure dnsmasq: %s", e)
        return False
