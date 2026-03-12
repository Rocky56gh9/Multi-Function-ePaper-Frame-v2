#!/bin/bash
# ePaper Frame v2 - Setup Script
# Installs all dependencies and configures the system.
# For fresh Raspberry Pi OS installations. The pre-built image
# includes all of this already.

set -e

LOG_FILE="/var/log/epaper-frame-setup.log"
INSTALL_DIR="$HOME/Multi-Function-ePaper-Frame-v2"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

check_network() {
    log "Checking network connectivity..."
    for i in 1 2 3; do
        if ping -c 1 google.com &>/dev/null; then
            log "Network OK"
            return 0
        fi
        log "Network check attempt $i/3 failed, retrying in 5s..."
        sleep 5
    done
    log "ERROR: No network connectivity"
    exit 1
}

install_with_retry() {
    local package=$1
    for i in 1 2 3; do
        if sudo apt-get install -y "$package" 2>>"$LOG_FILE"; then
            return 0
        fi
        log "Retry $i/3 for $package..."
        sleep $((i * 5))
    done
    log "WARNING: Could not install $package"
    return 1
}

log "=== ePaper Frame v2 Setup ==="

check_network

# System dependencies
log "Installing system dependencies..."
sudo apt-get update
for pkg in git python3-pip python3-venv libopenjp2-7 libtiff5 libatlas-base-dev \
           hostapd dnsmasq avahi-daemon; do
    install_with_retry "$pkg"
done

# Enable SPI
log "Enabling SPI interface..."
sudo raspi-config nonint do_spi 0 2>/dev/null || log "Could not enable SPI via raspi-config"

# Clone Waveshare library
if [ ! -d "$HOME/e-Paper" ]; then
    log "Cloning Waveshare e-Paper library..."
    git clone https://github.com/waveshare/e-Paper.git "$HOME/e-Paper"
else
    log "Waveshare library already exists, pulling latest..."
    cd "$HOME/e-Paper" && git pull
fi

# Python dependencies
log "Installing Python dependencies..."
cd "$INSTALL_DIR"
pip3 install -r requirements.txt

# System services
log "Installing systemd services..."
sudo cp system/epaper-setup.service /etc/systemd/system/
sudo cp system/epaper-web.service /etc/systemd/system/
sudo cp system/hostapd.conf /etc/hostapd/hostapd.conf
sudo cp system/dnsmasq.conf /etc/dnsmasq.d/epaper-frame.conf

# Disable hostapd/dnsmasq auto-start (managed by our service)
sudo systemctl disable hostapd 2>/dev/null || true
sudo systemctl disable dnsmasq 2>/dev/null || true
sudo systemctl stop hostapd 2>/dev/null || true
sudo systemctl stop dnsmasq 2>/dev/null || true

# Enable our services
sudo systemctl daemon-reload
sudo systemctl enable epaper-setup.service
sudo systemctl enable epaper-web.service

# Set hostname
log "Setting hostname to epaper-frame..."
sudo hostnamectl set-hostname epaper-frame 2>/dev/null || \
    echo "epaper-frame" | sudo tee /etc/hostname

# Enable avahi for mDNS (epaper-frame.local)
sudo systemctl enable avahi-daemon
sudo systemctl start avahi-daemon

# Create required directories
mkdir -p "$INSTALL_DIR/config"
mkdir -p "$INSTALL_DIR/logs"
mkdir -p "$INSTALL_DIR/scripts"

log "=== Setup complete! ==="
log "Reboot to start the setup wizard, or run: python3 run_all_configs.py"
echo ""
echo "Setup complete! Reboot your Pi to start the setup wizard."
echo "  sudo reboot"
echo ""
echo "Or configure via terminal:"
echo "  python3 run_all_configs.py"
