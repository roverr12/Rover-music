"""Audio streaming proxy with HTTP Range support for seeking."""

import urllib.error
import urllib.request
from .ytdlp_service import get_stream_info, invalidate_stream_cache

CHUNK_SIZE = 64 * 1024  # 64 KB


def proxy_stream(handler, video_id):
    """Proxy audio stream from YouTube/GoogleVideo to the browser."""
    client_range = handler.headers.get("Range")

    def open_stream(retry=False):
        info = get_stream_info(video_id, force_python_fallback=retry)
        upstream_url = info["url"]
        headers = dict(info.get("headers", {}))

        # Forward user-agent and client range
        if client_range:
            headers["Range"] = client_range

        req = urllib.request.Request(upstream_url, headers=headers)
        try:
            return urllib.request.urlopen(req, timeout=20), info
        except urllib.error.HTTPError as error:
            if error.code in (403, 410) and not retry:
                # Cache was likely stale or IP-locked, evict and retry with Python challenge solver
                invalidate_stream_cache(video_id)
                return open_stream(retry=True)
            raise

    try:
        upstream_resp, info = open_stream()
    except Exception as error:
        print(f"[Stream Error for {video_id}] {error}")
        handler.send_json(502, {"error": f"Gagal memutar audio: {error}"})
        return

    try:
        status_code = upstream_resp.status
        content_type = upstream_resp.headers.get("Content-Type") or ("audio/mp4" if info.get("ext") == "m4a" else "audio/webm")
        content_length = upstream_resp.headers.get("Content-Length")
        content_range = upstream_resp.headers.get("Content-Range")
        accept_ranges = upstream_resp.headers.get("Accept-Ranges", "bytes")

        handler.send_response(status_code)
        handler.send_header("Content-Type", content_type)
        if content_length:
            handler.send_header("Content-Length", content_length)
        if content_range:
            handler.send_header("Content-Range", content_range)
        handler.send_header("Accept-Ranges", accept_ranges)
        handler.send_header("Access-Control-Allow-Origin", "*")
        handler.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        handler.send_header("Access-Control-Allow-Headers", "Range, Content-Type")
        handler.send_header("Access-Control-Expose-Headers", "Content-Range, Content-Length, Accept-Ranges")
        handler.send_header("Cache-Control", "public, max-age=3600")
        handler.end_headers()

        # Stream body in chunks
        while True:
            chunk = upstream_resp.read(CHUNK_SIZE)
            if not chunk:
                break
            handler.wfile.write(chunk)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        # Client aborted playback (e.g. paused, changed song, seeked)
        pass
    except Exception as e:
        print(f"[Stream Transfer Error] {e}")
    finally:
        upstream_resp.close()
