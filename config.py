"""
config.py - Central configuration and URL validation for the Browser Automation AI Agent.
"""

import os
import re
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

# Target converter website (easily configurable)
TARGET_WEBSITE_URL: str = os.getenv("TARGET_WEBSITE_URL", "https://cnvmp3.com/")

# Local folder where downloaded songs will be saved
DOWNLOAD_FOLDER: Path = Path(os.getenv("DOWNLOAD_FOLDER", Path.cwd() / "downloads"))
DOWNLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

# Gemini API configuration
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Agent execution limits
MAX_STEPS: int = int(os.getenv("MAX_STEPS", "25"))
PAGE_LOAD_TIMEOUT_MS: int = int(os.getenv("PAGE_LOAD_TIMEOUT_MS", "30000"))
DOWNLOAD_TIMEOUT_MS: int = int(os.getenv("DOWNLOAD_TIMEOUT_MS", "60000"))

# Browser settings (visible by default for live demo)
HEADLESS: bool = os.getenv("HEADLESS", "false").lower() == "true"

# YouTube URL validation regex (supports youtube.com/watch?v=, youtu.be/, shorts/, music.youtube.com/)
YOUTUBE_URL_PATTERN = re.compile(
    r"^(https?://)?(www\.|m\.|music\.)?(youtube\.com/(watch\?v=|shorts/|embed/)|youtu\.be/)[\w-]{11}([?&].*)?$"
)


def is_valid_youtube_url(url: str) -> bool:
    """Validate whether the given string is a valid YouTube video URL."""
    if not url or not isinstance(url, str):
        return False
    return bool(YOUTUBE_URL_PATTERN.match(url.strip()))


def normalize_youtube_url(url: str) -> str:
    """Strip playlist/radio query params so converters receive a clean single-video URL."""
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})", url.strip())
    if match:
        return f"https://www.youtube.com/watch?v={match.group(1)}"
    return url.strip()


def sanitize_filename(filename: str) -> str:
    """Remove characters that are invalid in Windows/Linux filenames."""
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", filename)
    return cleaned.strip() or "downloaded_song.mp3"
