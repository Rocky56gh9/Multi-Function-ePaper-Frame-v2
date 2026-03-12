#!/usr/bin/env python3
"""Display a dad joke from Reddit on the e-paper display.

Generated from template by config_manager. Credentials below are
injected at setup time via string replacement.
"""

import sys
import os

# Add project root to path for lib/ imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import praw
from lib.epaper_renderer import EPaperRenderer
from lib.paths import IMAGES_DIR
from lib.logging_config import get_logger

logger = get_logger("dadjokes")

# Credentials (replaced by config_manager at setup time)
REDDIT_CLIENT_ID = "{client_id}"
REDDIT_CLIENT_SECRET = "{client_secret}"
REDDIT_USER_AGENT = "{user_agent}"


def fetch_top_post(subreddit, time_filter):
    """Fetch the top post from a subreddit with the given time filter."""
    try:
        return next(subreddit.top(time_filter=time_filter, limit=1))
    except StopIteration:
        return None


def get_joke():
    """Fetch a dad joke from Reddit with tiered fallback."""
    try:
        reddit = praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            user_agent=REDDIT_USER_AGENT,
        )
        subreddit = reddit.subreddit("dadjokes")

        for time_filter in ["hour", "day", "week", "month", "year", "all"]:
            post = fetch_top_post(subreddit, time_filter)
            if post:
                return f"{post.title}\n\n{post.selftext}" if post.selftext else post.title

        logger.warning("No posts found in any time filter")
        return None
    except Exception as e:
        logger.error("Failed to fetch dad joke: %s", e)
        return None


def main():
    joke = get_joke()
    if not joke:
        logger.error("Could not fetch a joke. Exiting.")
        return

    renderer = EPaperRenderer()
    if not renderer.init_display():
        return

    try:
        header_image = str(IMAGES_DIR / "laughingdad.bmp")
        renderer.draw_header(image_path=header_image, title="Dad Jokes", title_color="red")
        renderer.draw_body_text(joke)
        renderer.draw_footer()
        renderer.render()
        renderer.record_health("dadjokes")
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error("Rendering error: %s", e)
    finally:
        renderer.cleanup()


if __name__ == "__main__":
    main()
