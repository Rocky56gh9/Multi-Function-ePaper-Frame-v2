#!/bin/bash
# ePaper Frame v2 - Pre-built Image Creation Script
#
# This script documents the steps to create a ready-to-flash Raspberry Pi
# OS image with everything pre-installed. Run on a Linux build machine
# with the Pi image mounted or via pi-gen.
#
# The resulting image boots directly into the captive portal setup wizard.
# Users just flash it to an SD card and power on.

set -e

echo "=== ePaper Frame v2 Image Builder ==="
echo "This is a reference script. Adapt for your build environment."
echo ""

# Step 1: Start from Raspberry Pi OS Lite (Legacy 32-bit Bullseye)
# Download from: https://www.raspberrypi.com/software/operating-systems/
echo "Step 1: Base image - Raspberry Pi OS Lite (Legacy Bullseye 32-bit)"

# Step 2: Enable SPI interface
echo "Step 2: Enable SPI"
# raspi-config nonint do_spi 0
# Or: echo "dtparam=spi=on" >> /boot/config.txt

# Step 3: Install system dependencies
echo "Step 3: System dependencies"
# apt-get update
# apt-get install -y git python3-pip python3-venv libopenjp2-7 libtiff5 \
#   libatlas-base-dev hostapd dnsmasq avahi-daemon

# Step 4: Clone Waveshare e-Paper library
echo "Step 4: Waveshare library"
# git clone https://github.com/waveshare/e-Paper.git /home/pi/e-Paper

# Step 5: Clone this repository
echo "Step 5: Project code"
# git clone https://github.com/Rocky56gh9/Multi-Function-ePaper-Frame-v2.git \
#   /home/pi/Multi-Function-ePaper-Frame-v2

# Step 6: Install Python dependencies
echo "Step 6: Python dependencies"
# cd /home/pi/Multi-Function-ePaper-Frame-v2
# pip3 install -r requirements.txt

# Step 7: Install systemd services
echo "Step 7: systemd services"
# cp system/epaper-setup.service /etc/systemd/system/
# cp system/epaper-web.service /etc/systemd/system/
# systemctl daemon-reload
# systemctl enable epaper-setup.service
# systemctl enable epaper-web.service

# Step 8: Install hostapd and dnsmasq configs
echo "Step 8: AP + captive portal config"
# cp system/hostapd.conf /etc/hostapd/hostapd.conf
# cp system/dnsmasq.conf /etc/dnsmasq.d/epaper-frame.conf

# Step 9: Disable auto-start for hostapd/dnsmasq (our service manages them)
echo "Step 9: Disable default hostapd/dnsmasq auto-start"
# systemctl disable hostapd
# systemctl disable dnsmasq

# Step 10: Configure mDNS hostname
echo "Step 10: Set hostname to epaper-frame"
# hostnamectl set-hostname epaper-frame
# systemctl enable avahi-daemon

# Step 11: Create required directories
echo "Step 11: Create directories"
# mkdir -p /home/pi/Multi-Function-ePaper-Frame-v2/{config,logs,scripts}
# chown -R pi:pi /home/pi/Multi-Function-ePaper-Frame-v2

# Step 12: Clean up and shrink image
echo "Step 12: Cleanup"
# apt-get clean
# rm -rf /var/cache/apt/archives/*
# Zero free space for compression: dd if=/dev/zero of=/zero bs=1M || true; rm /zero

echo ""
echo "Image build steps complete."
echo "Compress with: xz -9 epaper-frame-v2.img"
echo "Users flash with: Raspberry Pi Imager or dd"
