"""Pre-flight hardware checks for SPI and GPIO access."""

import os
import sys
from lib.logging_config import get_logger
from lib.paths import WAVESHARE_LIB

logger = get_logger(__name__)


def check_spi_enabled():
    """Verify SPI interface is enabled. Returns True if ready."""
    spi_device = "/dev/spidev0.0"
    if not os.path.exists(spi_device):
        logger.error(
            "SPI is not enabled. Run 'sudo raspi-config' -> Interface Options "
            "-> SPI -> Enable, then reboot."
        )
        return False
    logger.debug("SPI device %s found", spi_device)
    return True


def check_gpio_access():
    """Verify GPIO memory is accessible. Returns True if ready."""
    gpio_mem = "/dev/gpiomem"
    if os.path.exists(gpio_mem) and os.access(gpio_mem, os.R_OK | os.W_OK):
        logger.debug("GPIO access confirmed via %s", gpio_mem)
        return True
    # Fallback: check if running as root (needed for /dev/mem)
    if os.geteuid() == 0:
        logger.debug("GPIO access via root privileges")
        return True
    logger.error(
        "Cannot access GPIO. Either run as root or ensure your user is in the "
        "'gpio' group: sudo usermod -aG gpio $USER"
    )
    return False


def ensure_waveshare_lib():
    """Add the Waveshare e-Paper library to sys.path if available."""
    lib_path = str(WAVESHARE_LIB)
    if os.path.exists(lib_path):
        if lib_path not in sys.path:
            sys.path.append(lib_path)
        logger.debug("Waveshare library found at %s", lib_path)
        return True
    logger.error(
        "Waveshare e-Paper library not found at %s. "
        "Run setup_project.sh to install it.",
        lib_path,
    )
    return False


def preflight_check():
    """Run all hardware checks. Returns True if all pass."""
    checks = [
        ("SPI", check_spi_enabled),
        ("GPIO", check_gpio_access),
        ("Waveshare library", ensure_waveshare_lib),
    ]
    all_ok = True
    for name, check_fn in checks:
        if not check_fn():
            logger.error("Pre-flight check FAILED: %s", name)
            all_ok = False
        else:
            logger.debug("Pre-flight check passed: %s", name)
    return all_ok
