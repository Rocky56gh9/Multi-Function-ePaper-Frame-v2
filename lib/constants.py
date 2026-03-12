"""Display constants and rendering parameters for Waveshare 7.5" tri-color e-paper."""

# Display dimensions (Waveshare 7.5" V2)
DISPLAY_WIDTH = 800
DISPLAY_HEIGHT = 480

# Font sizing
DEFAULT_FONT_SIZE = 38
MIN_FONT_SIZE = 12
FONT_SIZE_STEP = 2
LINE_SPACING = 5

# Layout regions (y-coordinates)
HEADER_HEIGHT = 80
FOOTER_HEIGHT = 40
CONTENT_TOP = HEADER_HEIGHT + 10
CONTENT_BOTTOM = DISPLAY_HEIGHT - FOOTER_HEIGHT - 10
CONTENT_LEFT = 20
CONTENT_RIGHT = DISPLAY_WIDTH - 20
CONTENT_WIDTH = CONTENT_RIGHT - CONTENT_LEFT
CONTENT_HEIGHT = CONTENT_BOTTOM - CONTENT_TOP

# Header image size (decorative corner images)
HEADER_IMAGE_SIZE = 70

# Zodiac signs
ZODIAC_SIGNS = [
    "aries", "taurus", "gemini", "cancer",
    "leo", "virgo", "libra", "scorpio",
    "sagittarius", "capricorn", "aquarius", "pisces",
]

# Content types for scheduling
CONTENT_TYPES = ["dadjokes", "showerthoughts", "weatherstation", "horoscope"]

# Cron schedule slot minutes
SCHEDULE_MINUTES = [0, 15, 30, 45]

# Health monitoring
HEALTH_STALE_THRESHOLD_HOURS = 2
