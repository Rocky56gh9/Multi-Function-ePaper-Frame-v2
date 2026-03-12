"""Shared e-paper display rendering for Waveshare 7.5" tri-color display.

Extracts common rendering logic (font sizing, text wrapping, image compositing,
display init/cleanup) that was previously duplicated across every content script.

Usage:
    from lib.epaper_renderer import EPaperRenderer

    renderer = EPaperRenderer()
    renderer.init_display()
    renderer.draw_header(header_image_path="images/laughingdad.bmp")
    renderer.draw_body_text(text="Why did the scarecrow win an award?...", title="Dad Jokes")
    renderer.draw_footer()
    renderer.render()
"""

import datetime
import sys
import json

from PIL import Image, ImageDraw, ImageFont

from lib.paths import FONT_PATH, FONT_BOLD_PATH, IMAGES_DIR, HEALTH_FILE, WAVESHARE_LIB
from lib.constants import (
    DISPLAY_WIDTH,
    DISPLAY_HEIGHT,
    DEFAULT_FONT_SIZE,
    MIN_FONT_SIZE,
    FONT_SIZE_STEP,
    LINE_SPACING,
    HEADER_HEIGHT,
    FOOTER_HEIGHT,
    CONTENT_TOP,
    CONTENT_BOTTOM,
    CONTENT_LEFT,
    CONTENT_WIDTH,
    CONTENT_HEIGHT,
    HEADER_IMAGE_SIZE,
)
from lib.logging_config import get_logger
from lib.hardware_check import preflight_check, ensure_waveshare_lib

logger = get_logger(__name__)


def _calculate_text_size(text, font):
    """Calculate the pixel dimensions of rendered text."""
    dummy_image = Image.new("1", (1, 1))
    draw = ImageDraw.Draw(dummy_image)
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def wrap_text(text, font, max_width):
    """Wrap text to fit within max_width pixels."""
    words = text.split()
    lines = []
    current_line = ""
    for word in words:
        test_line = current_line + word
        line_width, _ = _calculate_text_size(test_line, font)
        if line_width <= max_width:
            current_line = test_line + " "
        else:
            if current_line:
                lines.append(current_line.strip())
            current_line = word + " "
    if current_line.strip():
        lines.append(current_line.strip())
    return lines


def auto_size_text(text, max_width, max_height, max_font_size=DEFAULT_FONT_SIZE):
    """Find the largest font size that fits the text in the given area.

    Returns (font, lines) tuple.
    """
    font_size = min(DEFAULT_FONT_SIZE, max_font_size)
    font = None
    lines = []
    while font_size >= MIN_FONT_SIZE:
        font = ImageFont.truetype(FONT_PATH, font_size)
        lines = wrap_text(text, font, max_width)
        total_height = sum(
            _calculate_text_size(line, font)[1] for line in lines
        ) + len(lines) * LINE_SPACING
        if total_height <= max_height:
            break
        font_size -= FONT_SIZE_STEP

    if font is None:
        font = ImageFont.truetype(FONT_PATH, MIN_FONT_SIZE)
        lines = wrap_text(text, font, max_width)

    return font, lines


class EPaperRenderer:
    """High-level renderer for the Waveshare 7.5" tri-color e-paper display."""

    def __init__(self):
        self.epd = None
        self.black_image = Image.new("1", (DISPLAY_WIDTH, DISPLAY_HEIGHT), 255)
        self.red_image = Image.new("1", (DISPLAY_WIDTH, DISPLAY_HEIGHT), 255)
        self.black_draw = ImageDraw.Draw(self.black_image)
        self.red_draw = ImageDraw.Draw(self.red_image)

    def init_display(self):
        """Initialize the e-paper display hardware.

        Runs preflight checks and initializes the Waveshare driver.
        Returns True on success, False on failure.
        """
        if not preflight_check():
            return False

        try:
            ensure_waveshare_lib()
            from waveshare_epd import epd7in5b_V2

            self.epd = epd7in5b_V2.EPD()
            self.epd.init()
            self.epd.Clear()
            logger.info("E-paper display initialized")
            return True
        except Exception as e:
            logger.error("Failed to initialize e-paper display: %s", e)
            return False

    def draw_header(self, image_path=None, title=None, title_color="red"):
        """Draw decorative header with optional corner images and title.

        Args:
            image_path: Path to BMP image for corner decorations (mirrored left/right)
            title: Optional title text to display in the header
            title_color: "red" or "black" for the title text
        """
        if image_path:
            try:
                header_img = Image.open(image_path).resize(
                    (HEADER_IMAGE_SIZE, HEADER_IMAGE_SIZE)
                )
                # Left corner
                self.black_image.paste(header_img, (5, 5))
                # Right corner (mirrored)
                mirrored = header_img.transpose(Image.FLIP_LEFT_RIGHT)
                self.black_image.paste(
                    mirrored, (DISPLAY_WIDTH - HEADER_IMAGE_SIZE - 5, 5)
                )
            except Exception as e:
                logger.warning("Could not load header image %s: %s", image_path, e)

        if title:
            title_font = ImageFont.truetype(FONT_BOLD_PATH, 28)
            title_width, title_height = _calculate_text_size(title, title_font)
            title_x = (DISPLAY_WIDTH - title_width) // 2
            title_y = (HEADER_HEIGHT - title_height) // 2

            draw = self.red_draw if title_color == "red" else self.black_draw
            draw.text((title_x, title_y), title, font=title_font, fill=0)

    def draw_body_text(self, text, y_start=None, max_font_size=DEFAULT_FONT_SIZE):
        """Draw the main content text with auto-sizing.

        Args:
            text: The text content to display
            y_start: Starting Y position (defaults to CONTENT_TOP)
            max_font_size: Maximum font size to try
        """
        if y_start is None:
            y_start = CONTENT_TOP

        available_height = CONTENT_BOTTOM - y_start
        font, lines = auto_size_text(text, CONTENT_WIDTH, available_height, max_font_size)

        y = y_start
        for line in lines:
            line_width, line_height = _calculate_text_size(line, font)
            x = CONTENT_LEFT + (CONTENT_WIDTH - line_width) // 2
            self.black_draw.text((x, y), line, font=font, fill=0)
            y += line_height + LINE_SPACING

    def draw_footer(self, text=None):
        """Draw footer with date (default) or custom text.

        Args:
            text: Custom footer text. If None, displays current date.
        """
        if text is None:
            text = datetime.datetime.now().strftime("%A, %B %d, %Y")

        footer_font = ImageFont.truetype(FONT_PATH, 18)
        text_width, text_height = _calculate_text_size(text, footer_font)
        x = (DISPLAY_WIDTH - text_width) // 2
        y = DISPLAY_HEIGHT - FOOTER_HEIGHT + (FOOTER_HEIGHT - text_height) // 2

        self.red_draw.text((x, y), text, font=footer_font, fill=0)

    def draw_image_centered(self, image_path, y_start=None, max_width=None, max_height=None):
        """Draw a centered image in the content area.

        Args:
            image_path: Path to image file
            y_start: Y position (defaults to CONTENT_TOP)
            max_width: Maximum width (defaults to CONTENT_WIDTH)
            max_height: Maximum height (defaults to CONTENT_HEIGHT)
        """
        if y_start is None:
            y_start = CONTENT_TOP
        if max_width is None:
            max_width = CONTENT_WIDTH
        if max_height is None:
            max_height = CONTENT_BOTTOM - y_start

        try:
            img = Image.open(image_path)
            img.thumbnail((max_width, max_height), Image.LANCZOS)
            x = (DISPLAY_WIDTH - img.width) // 2
            self.black_image.paste(img, (x, y_start))
        except Exception as e:
            logger.error("Could not load image %s: %s", image_path, e)

    def render(self):
        """Send the composed image to the e-paper display and put it to sleep."""
        if self.epd is None:
            logger.error("Display not initialized. Call init_display() first.")
            return False

        try:
            self.epd.display(
                self.epd.getbuffer(self.black_image),
                self.epd.getbuffer(self.red_image),
            )
            logger.info("Display updated successfully")
            return True
        except Exception as e:
            logger.error("Failed to render to display: %s", e)
            return False
        finally:
            try:
                self.epd.sleep()
                logger.debug("Display entered sleep mode")
            except Exception:
                pass

    def cleanup(self):
        """Clean up display resources."""
        if self.epd:
            try:
                from waveshare_epd import epdconfig
                epdconfig.module_exit()
                logger.debug("Display module cleaned up")
            except Exception:
                pass

    def record_health(self, script_name):
        """Record a successful render for health monitoring."""
        try:
            health = {}
            if HEALTH_FILE.exists():
                health = json.loads(HEALTH_FILE.read_text())

            health[script_name] = {
                "last_success": datetime.datetime.now().isoformat(),
                "status": "ok",
            }
            HEALTH_FILE.write_text(json.dumps(health, indent=2))
        except Exception as e:
            logger.warning("Could not write health file: %s", e)
