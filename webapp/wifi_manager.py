"""WiFi management for setup wizard and settings page.

Handles network scanning, connection testing, and wpa_supplicant configuration.
Falls back to mock data when not running on a Raspberry Pi (development mode).
"""

import os
import re
import subprocess
import shutil

from lib.logging_config import get_logger

logger = get_logger("wifi_manager")

WPA_CONF = "/etc/wpa_supplicant/wpa_supplicant.conf"
WPA_BACKUP = "/etc/wpa_supplicant/wpa_supplicant.conf.bak"


def _is_on_pi():
    """Check if running on a Raspberry Pi."""
    return os.path.exists("/proc/device-tree/model")


def scan_networks():
    """Scan for available WiFi networks. Returns list of dicts."""
    if not _is_on_pi():
        logger.info("Not on Pi, returning mock scan results")
        return [
            {"ssid": "MockNetwork-2.4G", "signal": -45, "security": "WPA2"},
            {"ssid": "MockNetwork-5G", "signal": -60, "security": "WPA2"},
        ]

    try:
        result = subprocess.run(
            ["sudo", "iwlist", "wlan0", "scan"],
            capture_output=True, text=True, timeout=30,
        )
        networks = []
        current = {}
        for line in result.stdout.split("\n"):
            line = line.strip()
            if "ESSID:" in line:
                ssid = line.split('ESSID:"')[1].rstrip('"') if 'ESSID:"' in line else ""
                if ssid:
                    current["ssid"] = ssid
            elif "Signal level=" in line:
                match = re.search(r"Signal level=(-?\d+)", line)
                if match:
                    current["signal"] = int(match.group(1))
            elif "Encryption key:" in line:
                current["security"] = "WPA2" if "on" in line else "Open"
            elif line.startswith("Cell ") and current.get("ssid"):
                networks.append(current)
                current = {}

        if current.get("ssid"):
            networks.append(current)

        # Deduplicate by SSID, keeping strongest signal
        seen = {}
        for net in networks:
            ssid = net["ssid"]
            if ssid not in seen or net.get("signal", -100) > seen[ssid].get("signal", -100):
                seen[ssid] = net
        return sorted(seen.values(), key=lambda x: x.get("signal", -100), reverse=True)

    except Exception as e:
        logger.error("WiFi scan failed: %s", e)
        return []


def get_current_connection():
    """Get current WiFi connection info."""
    if not _is_on_pi():
        return {"ssid": "MockNetwork", "ip_address": "192.168.1.100", "signal": -42}

    info = {"ssid": None, "ip_address": None, "signal": None}
    try:
        result = subprocess.run(["iwgetid", "-r"], capture_output=True, text=True, timeout=5)
        info["ssid"] = result.stdout.strip() or None
    except Exception:
        pass

    try:
        result = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5)
        ips = result.stdout.strip().split()
        info["ip_address"] = ips[0] if ips else None
    except Exception:
        pass

    try:
        result = subprocess.run(
            ["iwconfig", "wlan0"], capture_output=True, text=True, timeout=5,
        )
        match = re.search(r"Signal level=(-?\d+)", result.stdout)
        if match:
            info["signal"] = int(match.group(1))
    except Exception:
        pass

    return info


def connect_to_network(ssid, password, country_code="US"):
    """Connect to a WiFi network. Creates backup and restores on failure."""
    if not _is_on_pi():
        logger.info("Dev mode: simulating connection to %s", ssid)
        return True

    # Backup current config
    if os.path.exists(WPA_CONF):
        shutil.copy2(WPA_CONF, WPA_BACKUP)
        logger.info("Backed up wpa_supplicant.conf")

    try:
        # Generate hashed passphrase
        result = subprocess.run(
            ["wpa_passphrase", ssid, password],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            logger.error("wpa_passphrase failed: %s", result.stderr)
            return False

        # Remove the plaintext password comment line
        network_block = "\n".join(
            line for line in result.stdout.split("\n")
            if not line.strip().startswith("#psk=")
        )

        # Build wpa_supplicant.conf
        conf_content = f"""ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1
country={country_code}

{network_block}
"""
        # Preserve any USB gadget mode entries from existing config
        if os.path.exists(WPA_BACKUP):
            with open(WPA_BACKUP) as f:
                old_content = f.read()
            # Look for non-WiFi network blocks (USB gadget, etc.)
            # These typically don't have an ssid line
            for block in re.findall(r'network=\{[^}]+\}', old_content, re.DOTALL):
                if 'ssid=' not in block:
                    conf_content += f"\n{block}\n"

        # Write new config
        with open(WPA_CONF, "w") as f:
            f.write(conf_content)

        # Restart networking
        subprocess.run(["sudo", "wpa_cli", "-i", "wlan0", "reconfigure"],
                       capture_output=True, timeout=10)

        # Wait for connection (up to 30 seconds)
        import time
        for i in range(15):
            time.sleep(2)
            conn = get_current_connection()
            if conn.get("ssid") == ssid and conn.get("ip_address"):
                logger.info("Connected to %s at %s", ssid, conn["ip_address"])
                return True

        # Connection failed, restore backup
        logger.error("Connection to %s timed out", ssid)
        if os.path.exists(WPA_BACKUP):
            shutil.copy2(WPA_BACKUP, WPA_CONF)
            subprocess.run(["sudo", "wpa_cli", "-i", "wlan0", "reconfigure"],
                           capture_output=True, timeout=10)
        return False

    except Exception as e:
        logger.error("Connection failed: %s", e)
        if os.path.exists(WPA_BACKUP):
            shutil.copy2(WPA_BACKUP, WPA_CONF)
        return False


def get_saved_networks():
    """List SSIDs from wpa_supplicant.conf."""
    if not _is_on_pi():
        return ["MockNetwork-2.4G"]

    try:
        with open(WPA_CONF) as f:
            content = f.read()
        return re.findall(r'ssid="([^"]+)"', content)
    except Exception:
        return []


def remove_network(ssid):
    """Remove a network from wpa_supplicant.conf. Refuses to remove last one."""
    networks = get_saved_networks()
    if len(networks) <= 1:
        logger.warning("Cannot remove last network")
        return False

    if not _is_on_pi():
        return True

    try:
        with open(WPA_CONF) as f:
            content = f.read()

        # Remove the network block containing this SSID
        pattern = rf'network=\{{[^}}]*ssid="{re.escape(ssid)}"[^}}]*\}}'
        new_content = re.sub(pattern, "", content, flags=re.DOTALL)

        shutil.copy2(WPA_CONF, WPA_BACKUP)
        with open(WPA_CONF, "w") as f:
            f.write(new_content)

        subprocess.run(["sudo", "wpa_cli", "-i", "wlan0", "reconfigure"],
                       capture_output=True, timeout=10)
        logger.info("Removed network: %s", ssid)
        return True
    except Exception as e:
        logger.error("Failed to remove network: %s", e)
        return False
