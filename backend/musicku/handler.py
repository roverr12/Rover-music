"""HTTP Request Handler for MusicKu server."""

import http.server
import json
import mimetypes
import platform
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .config import DATABASE_PATH, FRONTEND_DIR, MAX_REQUEST_SIZE, get_ytdlp_binary_path
from .db import get_all_tracks, get_track, save_track
from .state import normalize_state
from .stream_proxy import proxy_stream
from .ytdlp_service import get_discover_tracks, get_gradient_for_id, is_valid_youtube_id, search_music

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/jpeg", ".jpeg")
mimetypes.add_type("image/jpeg", ".jpg")


class Handler(http.server.SimpleHTTPRequestHandler):
    database_path = DATABASE_PATH

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range, X-Rover-Client, X-MusicKu-Client, Authorization")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, Content-Length, Accept-Ranges")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_json(self, status, payload):
        try:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def get_client_id(self):
        value = self.headers.get("X-Rover-Client") or self.headers.get("X-MusicKu-Client", "")
        try:
            return str(uuid.UUID(value))
        except (ValueError, AttributeError):
            return None

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # Root and legacy code.html redirects
        if path in ("/", "/code.html"):
            index_path = FRONTEND_DIR / "index.html"
            if index_path.exists():
                self.path = "/index.html"
                return super().do_GET()

        # Health check
        if path == "/api/health":
            bin_path = get_ytdlp_binary_path()
            self.send_json(200, {
                "ok": True,
                "service": "Rover",
                "os": platform.system(),
                "binary": bin_path.name if bin_path else "system",
                "binary_path": str(bin_path) if bin_path else None,
                "binary_exists": bin_path.exists() if bin_path else False
            })
            return

        # Search songs via yt-dlp
        if path == "/api/search":
            q = query.get("q", [""])[0]
            limit_str = query.get("limit", ["20"])[0]
            try:
                limit = int(limit_str)
            except ValueError:
                limit = 20
            results = search_music(q, limit, database_path=self.database_path)
            self.send_json(200, {
                "query": q,
                "count": len(results),
                "results": results
            })
            return

        # Discover dynamic random tracks for Home view
        if path == "/api/discover":
            tracks = get_discover_tracks(self.database_path)
            self.send_json(200, {"tracks": tracks})
            return

        # Get all recent/cached tracks
        if path == "/api/tracks":
            tracks = get_all_tracks(self.database_path)
            self.send_json(200, {"tracks": tracks})
            return

        # Get specific track metadata
        if path.startswith("/api/tracks/"):
            track_id = path[len("/api/tracks/"):].strip()
            if not track_id:
                self.send_json(400, {"error": "Track ID diperlukan."})
                return
            track = get_track(track_id, self.database_path)
            if not track and is_valid_youtube_id(track_id):
                # Attempt to retrieve minimal metadata via yt-dlp
                try:
                    ydl_opts = {"quiet": True, "no_warnings": True}
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(track_id, download=False)
                        c1, c2 = get_gradient_for_id(track_id)
                        track = {
                            "id": track_id,
                            "title": info.get("title") or "Lagu YouTube",
                            "artist": info.get("uploader") or "Artis Tidak Dikenal",
                            "album": "YouTube",
                            "duration": info.get("duration"),
                            "thumbnail": info.get("thumbnail") or f"https://i.ytimg.com/vi/{track_id}/hqdefault.jpg",
                            "c1": c1,
                            "c2": c2,
                            "lyrics": []
                        }
                        save_track(track, self.database_path)
                except Exception:
                    pass

            if not track:
                self.send_json(404, {"error": f"Lagu dengan ID '{track_id}' tidak ditemukan."})
                return
            self.send_json(200, {"track": track})
            return

        # Stream audio via yt-dlp proxy
        if path.startswith("/api/stream/"):
            video_id = path[len("/api/stream/"):].strip()
            if not video_id:
                self.send_json(400, {"error": "Video ID diperlukan."})
                return
            proxy_stream(self, video_id)
            return

        # State management (liked, saved, history, playlists)
        if path == "/api/state":
            client_id = self.get_client_id()
            if client_id is None:
                self.send_json(400, {"error": "Header X-MusicKu-Client harus berisi UUID yang valid."})
                return
            with closing(sqlite3.connect(self.database_path)) as connection, connection:
                row = connection.execute(
                    "SELECT state_json FROM browser_states WHERE client_id = ?",
                    (client_id,),
                ).fetchone()
            self.send_json(200, {"state": json.loads(row[0]) if row else None})
            return

        if path.startswith("/api/"):
            self.send_json(404, {"error": "Endpoint API tidak ditemukan."})
            return

        super().do_GET()

    def do_PUT(self):
        if urlsplit(self.path).path != "/api/state":
            self.send_json(404, {"error": "Endpoint API tidak ditemukan."})
            return

        client_id = self.get_client_id()
        if client_id is None:
            self.send_json(400, {"error": "Header X-Rover-Client harus berisi UUID yang valid."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.send_json(400, {"error": "Content-Length tidak valid."})
            return
        if content_length < 0 or content_length > MAX_REQUEST_SIZE:
            self.send_json(413, {"error": "Ukuran data melebihi batas 64 KB."})
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            state = normalize_state(payload)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
            self.send_json(400, {"error": str(error)})
            return

        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                """
                INSERT INTO browser_states (client_id, state_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(client_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (client_id, json.dumps(state, ensure_ascii=False)),
            )
        self.send_json(200, {"ok": True})

    def log_message(self, format, *args):
        # Concise logging
        print(f"  [{self.address_string()}] {format % args}")
