"""yt-dlp integration for searching, discovering, and extracting audio streams using OS auto-detected binaries."""

import hashlib
import json
import os
import platform
import random
import re
import shutil
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

from .config import CACHE_TTL_SEARCH, CACHE_TTL_STREAM, get_ytdlp_binary_path
from .db import save_tracks

# Thread-safe in-memory caches
_cache_lock = threading.Lock()
_search_cache = {}  # query -> (timestamp, results)
_stream_cache = {}  # video_id -> (url, headers, expire_at, ext, filesize)
_discover_cache = {"timestamp": 0, "tracks": []}

PALETTES = [
    ("#f6d365", "#fda085"),
    ("#84fab0", "#8fd3f4"),
    ("#a18cd1", "#fbc2eb"),
    ("#ffecd2", "#fcb69f"),
    ("#a1c4fd", "#c2e9fb"),
    ("#d4fc79", "#96e6a1"),
    ("#fbc2eb", "#a6c1ee"),
    ("#fdfbfb", "#ebedee"),
    ("#f8d49d", "#f5b5c5"),
    ("#667eea", "#764ba2"),
    ("#f093fb", "#f5576c"),
    ("#4facfe", "#00f2fe"),
    ("#43e97b", "#38f9d7"),
    ("#fa709a", "#fee140"),
]

DISCOVER_QUERIES = [
    "lagu pop indonesia terbaru",
    "akustik santai indonesia",
    "indie folk indonesia populer",
    "top hits trending music",
    "chill acoustic session hits",
    "lagu viral indonesia"
]


def get_gradient_for_id(track_id):
    """Deterministically pick a gradient for a track ID."""
    idx = int(hashlib.md5(str(track_id).encode()).hexdigest(), 16) % len(PALETTES)
    return PALETTES[idx]


def has_node_runtime():
    """Check if node executable is available in PATH."""
    return shutil.which("node") is not None


VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")


def is_valid_youtube_id(video_id):
    return bool(video_id and VIDEO_ID_PATTERN.match(str(video_id)))


def search_music(query, limit=20, database_path=None):
    """Search for music tracks on YouTube using OS auto-detected yt-dlp binary with python fallback."""
    query = (query or "").strip()
    if not query:
        return []

    limit = max(1, min(limit, 30))
    cache_key = f"{query.lower()}::{limit}"

    with _cache_lock:
        if cache_key in _search_cache:
            cached_time, results = _search_cache[cache_key]
            if time.time() - cached_time < CACHE_TTL_SEARCH:
                return results

    binary = get_ytdlp_binary_path()
    tracks = []

    # 1. Try with the auto-detected standalone binary (dist/yt-dlp.exe or dist/yt-dlp_linux)
    if binary and binary.exists():
        try:
            cmd = [
                str(binary),
                "--dump-json",
                "--flat-playlist",
                "--default-search", "ytsearch",
                "--no-playlist",
                "--no-warnings",
                "--no-update",
                f"ytsearch{limit}:{query}"
            ]
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=25
            )
            if res.stdout:
                for line in res.stdout.splitlines():
                    line = line.strip()
                    if not line.startswith("{") or not line.endswith("}"):
                        continue
                    try:
                        entry = json.loads(line)
                        v_id = entry.get("id")
                        if not v_id or len(str(v_id)) < 11:
                            continue
                        title = entry.get("title") or "Lagu Tanpa Judul"
                        artist = entry.get("uploader") or entry.get("channel") or entry.get("creator") or "Artis Tidak Dikenal"
                        duration = entry.get("duration")
                        if duration is not None:
                            try:
                                duration = int(duration)
                            except (ValueError, TypeError):
                                duration = None

                        thumbnail = entry.get("thumbnail") or f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg"
                        c1, c2 = get_gradient_for_id(v_id)

                        tracks.append({
                            "id": v_id,
                            "title": title,
                            "artist": artist,
                            "album": "YouTube",
                            "duration": duration,
                            "thumbnail": thumbnail,
                            "c1": c1,
                            "c2": c2,
                            "lyrics": []
                        })
                    except Exception:
                        continue
        except Exception as e:
            print(f"[Binary yt-dlp search error on {binary.name}]: {e}")

    # 2. Fallback to python library yt_dlp if binary was not found or produced no tracks
    if not tracks:
        try:
            import yt_dlp
            ydl_opts = {
                "extract_flat": "in_playlist",
                "default_search": "ytsearch",
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
            }
            if has_node_runtime():
                ydl_opts["js_runtimes"] = {"node": {}}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                res = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
                entries = res.get("entries", []) if res else []
                for entry in entries:
                    if not entry:
                        continue
                    v_id = entry.get("id")
                    if not v_id or len(str(v_id)) < 11:
                        continue
                    title = entry.get("title") or "Lagu Tanpa Judul"
                    artist = entry.get("uploader") or entry.get("channel") or entry.get("creator") or "Artis Tidak Dikenal"
                    duration = entry.get("duration")
                    if duration is not None:
                        try:
                            duration = int(duration)
                        except (ValueError, TypeError):
                            duration = None

                    thumbnail = entry.get("thumbnail") or f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg"
                    c1, c2 = get_gradient_for_id(v_id)

                    tracks.append({
                        "id": v_id,
                        "title": title,
                        "artist": artist,
                        "album": "YouTube",
                        "duration": duration,
                        "thumbnail": thumbnail,
                        "c1": c1,
                        "c2": c2,
                        "lyrics": []
                    })
        except Exception as e:
            print(f"[Python yt_dlp search fallback error]: {e}")

    # Cache results
    with _cache_lock:
        _search_cache[cache_key] = (time.time(), tracks)

    # Persist track metadata to DB
    if tracks:
        if database_path:
            save_tracks(tracks, database_path=database_path)
        else:
            save_tracks(tracks)

    return tracks


def get_discover_tracks(database_path=None, limit=12):
    """Retrieve dynamic, real music tracks from YouTube for Home view."""
    now = time.time()
    with _cache_lock:
        if _discover_cache["tracks"] and (now - _discover_cache["timestamp"] < 1800):  # 30 min cache
            return _discover_cache["tracks"]

    chosen_query = random.choice(DISCOVER_QUERIES)
    tracks = search_music(chosen_query, limit=limit, database_path=database_path)
    if not tracks:
        # Fallback to secondary query
        tracks = search_music("lagu akustik populer", limit=limit, database_path=database_path)

    if tracks:
        with _cache_lock:
            _discover_cache["timestamp"] = now
            _discover_cache["tracks"] = tracks

    return tracks


def get_stream_info(video_id, force_python_fallback=False):
    """Extract direct audio stream URL and headers using OS auto-detected yt-dlp binary with python fallback."""
    video_id = str(video_id).strip()
    if not is_valid_youtube_id(video_id):
        raise ValueError(f"ID YouTube tidak valid: {video_id}")

    if not force_python_fallback:
        with _cache_lock:
            if video_id in _stream_cache:
                url, headers, expire_at, ext, filesize = _stream_cache[video_id]
                if time.time() < expire_at:
                    return {
                        "url": url,
                        "headers": headers,
                        "ext": ext,
                        "filesize": filesize
                    }

    binary = get_ytdlp_binary_path()
    info = None

    # 1. Try with the auto-detected standalone binary (unless force_python_fallback is True)
    if not force_python_fallback and binary and binary.exists():
        try:
            cmd = [
                str(binary),
                "--dump-json",
                "-f", "bestaudio[ext=m4a]/bestaudio/best",
                "--no-playlist",
                "--no-warnings",
                "--no-update",
                video_id
            ]
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=25
            )
            if res.stdout:
                for line in res.stdout.splitlines():
                    line = line.strip()
                    if line.startswith("{") and line.endswith("}"):
                        try:
                            info = json.loads(line)
                            break
                        except Exception:
                            continue
        except Exception as e:
            print(f"[Binary yt-dlp stream extraction error on {binary.name}]: {e}")

    # 2. Fallback to python yt_dlp library with Node challenge runtime
    if not info or not info.get("url"):
        try:
            import yt_dlp
            ydl_opts = {
                "format": "bestaudio[ext=m4a]/bestaudio/best",
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
            }
            if has_node_runtime():
                ydl_opts["js_runtimes"] = {"node": {}}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_id, download=False)
        except Exception as e:
            print(f"[Python yt_dlp stream fallback error]: {e}")

    if not info:
        raise ValueError(f"Tidak dapat mengekstrak stream audio untuk {video_id}.")

    url = info.get("url")
    ext = info.get("ext", "m4a")
    filesize = info.get("filesize") or info.get("filesize_approx")
    http_headers = info.get("http_headers", {})

    if not url:
        formats = info.get("formats", [])
        for f in reversed(formats):
            if f.get("acodec") != "none" and f.get("url"):
                url = f.get("url")
                ext = f.get("ext", "m4a")
                filesize = f.get("filesize") or f.get("filesize_approx")
                http_headers = f.get("http_headers") or http_headers
                break

    if not url:
        raise ValueError(f"URL audio tidak ditemukan untuk {video_id}.")

    # Parse expire timestamp from googlevideo URL
    expire_at = time.time() + CACHE_TTL_STREAM
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    if "expire" in params:
        try:
            exp_ts = int(params["expire"][0])
            expire_at = exp_ts - 600  # 10 minutes margin
        except (ValueError, TypeError):
            pass

    with _cache_lock:
        _stream_cache[video_id] = (url, http_headers, expire_at, ext, filesize)

    return {
        "url": url,
        "headers": http_headers,
        "ext": ext,
        "filesize": filesize
    }


def invalidate_stream_cache(video_id):
    """Evict stream cache entry if expired or forbidden."""
    with _cache_lock:
        _stream_cache.pop(str(video_id), None)
