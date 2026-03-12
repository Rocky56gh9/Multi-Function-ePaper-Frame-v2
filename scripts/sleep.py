#!/usr/bin/env python3
"""Display sleep/standby image during off-hours."""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from PIL import Image

from lib.paths import IMAGES_DIR
from lib.constants import DISPLAY_WIDTH, DISPLAY_HEIGHT
from lib.logging_config import get_logger
from lib.hardware_check import preflight_check, ensure_waveshare_lib

logger = get_logger("sleep")


def main():
    if not preflight_check():
        return

    ensure_waveshare_lib()
    from waveshare_epd import epd7in5b_V2, epdconfig

    sleep_image_path = IMAGES_DIR / "sleep.bmp"

    try:
        epd = epd7in5b_V2.EPD()
        epd.init()
        epd.Clear()

        # Load and resize sleep image
        img = Image.open(sleep_image_path)
        img.thumbnail((DISPLAY_WIDTH, DISPLAY_HEIGHT), Image.LANCZOS)
        img = img.convert("1")  # Convert to 1-bit black and white

        # Center on blank canvas
        canvas = Image.new("1", (DISPLAY_WIDTH, DISPLAY_HEIGHT), 255)
        x = (DISPLAY_WIDTH - img.width) // 2
        y = (DISPLAY_HEIGHT - img.height) // 2
        canvas.paste(img, (x, y))

        # Display on both black and red channels
        epd.display(epd.getbuffer(canvas), epd.getbuffer(canvas))
        epd.sleep()
        logger.info("Sleep image displayed")
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error("Failed to display sleep image: %s", e)
    finally:
        try:
            epdconfig.module_exit()
        except Exception:
            pass


if __name__ == "__main__":
    main()
