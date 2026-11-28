"""Configuration settings for Rover."""

import os
import platform
import shutil
import stat
from pathlib import Path

# Project paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DIST_DIR = PROJECT_ROOT / "dist"
FRONTEND_DIR = Path(os.environ.get("ROVER_FRONTEND_DIR", os.environ.get("MUSICKU_FRONTEND_DIR", PROJECT_ROOT / "frontend")))


def load_dotenv(env_path: Path):
    """Simple .env file parser to load environment variables without external dependencies."""
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    if key and key not in os.environ:
                        os.environ[key] = val
    except Exception:
        pass


# Load .env from project root if available
load_dotenv(PROJECT_ROOT / ".env")

PORT = int(os.environ.get("PORT", "2223"))

DATABASE_PATH = Path(
    os.environ.get(
        "ROVER_DATABASE",
        os.environ.get("MUSICKU_DATABASE", Path.home() / ".rover" / "rover.sqlite3")
    )
)

MAX_REQUEST_SIZE = 64 * 1024
CACHE_TTL_STREAM = 4 * 3600   # 4 hours
CACHE_TTL_SEARCH = 15 * 60    # 15 minutes


def get_ytdlp_binary_path() -> Path:
    """Auto-detect operating system and return the appropriate yt-dlp binary from dist/."""
    system = platform.system().lower()

    if "windows" in system:
        binary = DIST_DIR / "yt-dlp.exe"
    elif "linux" in system:
        binary = DIST_DIR / "yt-dlp_linux"
        # Ensure executable permissions on Linux VPS
        if binary.exists() and not os.access(binary, os.X_OK):
            try:
                binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass
    else:
        # Fallback for Darwin/macOS or other unices
        binary = DIST_DIR / "yt-dlp_linux"
        if not binary.exists():
            binary = DIST_DIR / "yt-dlp.exe"

    if binary.exists():
        return binary

    # Fallback to system-installed yt-dlp if dist binary not found
    system_ytdlp = shutil.which("yt-dlp")
    if system_ytdlp:
        return Path(system_ytdlp)

    return binary
