"""Centralized logging configuration with rotating file handler."""

import logging
from logging.handlers import RotatingFileHandler
from lib.paths import LOGS_DIR


def get_logger(name):
    """Get a logger that writes to the shared log file with rotation.

    Usage:
        from lib.logging_config import get_logger
        logger = get_logger(__name__)
        logger.info("Display updated successfully")
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "epaper-frame.log"

    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)

        # Rotating file handler: 1MB per file, keep 5 backups
        file_handler = RotatingFileHandler(
            log_file, maxBytes=1_000_000, backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)

        # Console handler for interactive use
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        formatter = logging.Formatter(
            "%(asctime)s %(name)s %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    return logger
