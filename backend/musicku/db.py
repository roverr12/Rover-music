"""SQLite database operations and metadata persistence for Rover."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .config import DATABASE_PATH

# Real YouTube seed tracks (all have valid 11-character YouTube video IDs)
DEFAULT_TRACKS = [
    {
        "id": "u9raS7-NisU",
        "title": "Daylight",
        "artist": "Taylor Swift",
        "album": "Lover",
        "duration": 293,
        "thumbnail": "https://i.ytimg.com/vi/u9raS7-NisU/hqdefault.jpg",
        "c1": "#f8d49d",
        "c2": "#f5b5c5",
        "lyrics": json.dumps([])
    },
    {
        "id": "r8lNH6M0t_8",
        "title": "Hujan Bulan Juni",
        "artist": "Sapardi Djoko Damono",
        "album": "Puisi & Musik",
        "duration": 228,
        "thumbnail": "https://i.ytimg.com/vi/r8lNH6M0t_8/hqdefault.jpg",
        "c1": "#a18cd1",
        "c2": "#fbc2eb",
        "lyrics": json.dumps([])
    },
    {
        "id": "MoN9ql6Yymw",
        "title": "Daylight",
        "artist": "David Kushner",
        "album": "Daylight",
        "duration": 230,
        "thumbnail": "https://i.ytimg.com/vi/MoN9ql6Yymw/hqdefault.jpg",
        "c1": "#ffecd2",
        "c2": "#fcb69f",
        "lyrics": json.dumps([])
    },
    {
        "id": "HkAB1Gavw1Y",
        "title": "Daylight (Lyric Video)",
        "artist": "Taylor Swift",
        "album": "Lover",
        "duration": 290,
        "thumbnail": "https://i.ytimg.com/vi/HkAB1Gavw1Y/hqdefault.jpg",
        "c1": "#f6d365",
        "c2": "#fda085",
        "lyrics": json.dumps([])
    },
    {
        "id": "78q2G35JzTo",
        "title": "Lagu Pop Viral Terbaru",
        "artist": "Hits Indonesia",
        "album": "Trending",
        "duration": 215,
        "thumbnail": "https://i.ytimg.com/vi/78q2G35JzTo/hqdefault.jpg",
        "c1": "#84fab0",
        "c2": "#8fd3f4",
        "lyrics": json.dumps([])
    },
    {
        "id": "_jThXAkPPrc",
        "title": "Top Hits Indonesia",
        "artist": "Akustik Santai",
        "album": "Pilihan Terbaik",
        "duration": 240,
        "thumbnail": "https://i.ytimg.com/vi/_jThXAkPPrc/hqdefault.jpg",
        "c1": "#a1c4fd",
        "c2": "#c2e9fb",
        "lyrics": json.dumps([])
    }
]


def initialize_database(database_path=DATABASE_PATH):
    """Create tables if they do not exist, seed default songs, and clean up any dummy tracks."""
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database_path)) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS browser_states (
                client_id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tracks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                artist TEXT,
                album TEXT,
                duration INTEGER,
                thumbnail TEXT,
                c1 TEXT,
                c2 TEXT,
                lyrics TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # Remove old dummy non-YouTube IDs (id length < 11)
        connection.execute("DELETE FROM tracks WHERE length(id) < 11")

        # Clean legacy dummy IDs from browser_states
        rows = connection.execute("SELECT client_id, state_json FROM browser_states").fetchall()
        for client_id, state_str in rows:
            try:
                s = json.loads(state_str)
                changed = False
                for k in ["liked", "saved", "history"]:
                    if k in s and isinstance(s[k], list):
                        new_list = [tid for tid in s[k] if isinstance(tid, str) and len(tid) >= 11]
                        if len(new_list) != len(s[k]):
                            s[k] = new_list
                            changed = True
                if changed:
                    connection.execute(
                        "UPDATE browser_states SET state_json = ? WHERE client_id = ?",
                        (json.dumps(s), client_id)
                    )
            except Exception:
                pass

        # Seed real default tracks if table is empty
        count = connection.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
        if count == 0:
            for track in DEFAULT_TRACKS:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO tracks (id, title, artist, album, duration, thumbnail, c1, c2, lyrics)
                    VALUES (:id, :title, :artist, :album, :duration, :thumbnail, :c1, :c2, :lyrics)
                    """,
                    track
                )


def save_track(track, database_path=DATABASE_PATH):
    """Save or update a single track metadata."""
    if not isinstance(track, dict) or not track.get("id") or not track.get("title"):
        return
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database_path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO tracks (id, title, artist, album, duration, thumbnail, c1, c2, lyrics, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                artist = coalesce(excluded.artist, tracks.artist),
                album = coalesce(excluded.album, tracks.album),
                duration = coalesce(excluded.duration, tracks.duration),
                thumbnail = coalesce(excluded.thumbnail, tracks.thumbnail),
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                str(track.get("id")),
                str(track.get("title")),
                track.get("artist"),
                track.get("album"),
                track.get("duration"),
                track.get("thumbnail"),
                track.get("c1"),
                track.get("c2"),
                json.dumps(track.get("lyrics", [])) if isinstance(track.get("lyrics"), list) else track.get("lyrics"),
            )
        )


def save_tracks(tracks, database_path=DATABASE_PATH):
    """Save or update multiple tracks in a batch."""
    if not tracks:
        return
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database_path)) as connection, connection:
        for track in tracks:
            if not isinstance(track, dict) or not track.get("id") or not track.get("title"):
                continue
            # Only save tracks with valid YouTube IDs
            if len(str(track.get("id"))) < 11:
                continue
            connection.execute(
                """
                INSERT INTO tracks (id, title, artist, album, duration, thumbnail, c1, c2, lyrics, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    artist = coalesce(excluded.artist, tracks.artist),
                    album = coalesce(excluded.album, tracks.album),
                    duration = coalesce(excluded.duration, tracks.duration),
                    thumbnail = coalesce(excluded.thumbnail, tracks.thumbnail),
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    str(track.get("id")),
                    str(track.get("title")),
                    track.get("artist"),
                    track.get("album"),
                    track.get("duration"),
                    track.get("thumbnail"),
                    track.get("c1"),
                    track.get("c2"),
                    json.dumps(track.get("lyrics", [])) if isinstance(track.get("lyrics"), list) else track.get("lyrics"),
                )
            )


def get_track(track_id, database_path=DATABASE_PATH):
    """Retrieve track metadata by ID."""
    with closing(sqlite3.connect(database_path)) as connection, connection:
        row = connection.execute(
            """
            SELECT id, title, artist, album, duration, thumbnail, c1, c2, lyrics
            FROM tracks WHERE id = ?
            """,
            (str(track_id),)
        ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "title": row[1],
            "artist": row[2] or "Artis Tidak Dikenal",
            "album": row[3] or "",
            "duration": row[4],
            "thumbnail": row[5],
            "c1": row[6] or "#a1c4fd",
            "c2": row[7] or "#c2e9fb",
            "lyrics": json.loads(row[8]) if row[8] else []
        }


def get_all_tracks(database_path=DATABASE_PATH, limit=100):
    """Retrieve all tracks up to a limit."""
    with closing(sqlite3.connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            SELECT id, title, artist, album, duration, thumbnail, c1, c2, lyrics
            FROM tracks WHERE length(id) >= 11 ORDER BY updated_at DESC LIMIT ?
            """,
            (limit,)
        )
        tracks = []
        for row in cursor.fetchall():
            tracks.append({
                "id": row[0],
                "title": row[1],
                "artist": row[2] or "Artis Tidak Dikenal",
                "album": row[3] or "",
                "duration": row[4],
                "thumbnail": row[5],
                "c1": row[6] or "#a1c4fd",
                "c2": row[7] or "#c2e9fb",
                "lyrics": json.loads(row[8]) if row[8] else []
            })
        return tracks
