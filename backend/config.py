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
    """Auto-detect operating system and return the appropriate yt-dlp binary.
    Prioritizes ShiroBotDcv4/scripts, environment variable YTDLP_PATH, and local dist/.
    """
    system = platform.system().lower()
    binary_name = "yt-dlp.exe" if "windows" in system else "yt-dlp_linux"
    fallback_unix_name = "yt-dlp"

    candidates = []

    # 1. Check explicit environment variable YTDLP_PATH
    env_path = os.environ.get("YTDLP_PATH")
    if env_path:
        candidates.append(Path(env_path))

    # 2. Check ShiroBotDcv4 directory if provided via env SHIRO_BOT_DIR
    bot_dir_env = os.environ.get("SHIRO_BOT_DIR")
    if bot_dir_env:
        bot_scripts = Path(bot_dir_env) / "scripts"
        candidates.append(bot_scripts / binary_name)
        candidates.append(bot_scripts / fallback_unix_name)

    # 3. Check ShiroBotDcv4 scripts directory relative to rover-music
    # When rover-music is inside ShiroBotDcv4 on VPS:
    candidates.append(PROJECT_ROOT.parent / "scripts" / binary_name)
    candidates.append(PROJECT_ROOT.parent / "scripts" / fallback_unix_name)
    # When rover-music is sibling to ShiroBotDcv4:
    candidates.append(PROJECT_ROOT.parent / "ShiroBotDcv4" / "scripts" / binary_name)
    candidates.append(PROJECT_ROOT.parent / "ShiroBotDcv4" / "scripts" / fallback_unix_name)
    # Local hardcoded path if exists:
    candidates.append(Path(r"C:\Users\shiro\Downloads\ShiroBotDcv4\scripts") / binary_name)

    # 4. Check local dist/ folder in rover-music (kept without deletion)
    candidates.append(DIST_DIR / binary_name)
    if "linux" in system or "darwin" in system:
        candidates.append(DIST_DIR / fallback_unix_name)

    # Search candidates
    for candidate in candidates:
        if candidate and candidate.exists() and candidate.is_file():
            if "windows" not in system:
                try:
                    if not os.access(candidate, os.X_OK):
                        candidate.chmod(candidate.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass
            return candidate

    # 5. Fallback to system-installed yt-dlp in PATH
    system_ytdlp = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
    if system_ytdlp:
        return Path(system_ytdlp)

    return DIST_DIR / binary_name
