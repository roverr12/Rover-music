"""Browser state normalization and validation for MusicKu."""

import re

# Valid ID is either an integer or a YouTube video ID / alphanumeric string
ID_PATTERN = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


def is_valid_track_id(track_id):
    if isinstance(track_id, int):
        return track_id > 0
    if isinstance(track_id, str):
        return bool(ID_PATTERN.match(track_id))
    return False


def normalize_state(payload):
    """Validate and normalize client state dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("Body harus berupa objek JSON.")

    def track_list(value, field, limit):
        if not isinstance(value, list) or len(value) > limit:
            raise ValueError(f"'{field}' harus berupa daftar maksimal {limit} lagu.")
        cleaned = []
        for track_id in value:
            if not is_valid_track_id(track_id):
                raise ValueError(f"'{field}' berisi ID lagu yang tidak valid: {track_id}")
            cleaned.append(str(track_id) if isinstance(track_id, int) else track_id)
        # Unique preserving order
        return list(dict.fromkeys(cleaned))

    liked = track_list(payload.get("liked", []), "liked", 500)
    saved = track_list(payload.get("saved", []), "saved", 500)
    history = track_list(payload.get("history", []), "history", 50)
    playlists = payload.get("playlists", [])
    if not isinstance(playlists, list) or len(playlists) > 100:
        raise ValueError("'playlists' harus berupa daftar maksimal 100 playlist.")

    normalized_playlists = []
    seen_ids = set()
    for playlist in playlists:
        if not isinstance(playlist, dict):
            raise ValueError("Setiap playlist harus berupa objek.")
        playlist_id = playlist.get("id")
        name = playlist.get("name")
        if playlist_id is None or playlist_id in seen_ids:
            raise ValueError("ID playlist tidak valid atau duplikat.")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40:
            raise ValueError("Nama playlist harus terdiri dari 1 sampai 40 karakter.")
        song_ids = track_list(playlist.get("songIds", []), "songIds", 500)
        normalized_playlists.append(
            {"id": playlist_id, "name": name.strip(), "songIds": song_ids}
        )
        seen_ids.add(playlist_id)

    return {
        "liked": liked,
        "saved": saved,
        "history": history,
        "playlists": normalized_playlists,
    }
