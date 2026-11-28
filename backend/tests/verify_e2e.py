import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

# Add backend directory
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

import musicku.app
import musicku.config
import musicku.db
import musicku.handler

musicku.db.initialize_database()
httpd = musicku.app.ThreadingServer(("127.0.0.1", 8097), musicku.handler.Handler)
t = threading.Thread(target=httpd.serve_forever, daemon=True)
t.start()
time.sleep(0.5)

base = "http://127.0.0.1:8097"

try:
    # 1. Root
    with urllib.request.urlopen(base + "/") as r:
        assert r.status == 200
        html = r.read().decode("utf-8")
        assert "Rover" in html and "style.css" in html
    print("[OK] Test 1: GET / serves index.html with Rover identity")

    # 2. code.html alias
    with urllib.request.urlopen(base + "/code.html") as r:
        assert r.status == 200
    print("[OK] Test 2: GET /code.html alias works")

    # 3. CSS
    with urllib.request.urlopen(base + "/css/style.css") as r:
        assert r.status == 200
        assert "glass-border" in r.read().decode("utf-8")
    print("[OK] Test 3: GET /css/style.css works")

    # 4. JS
    with urllib.request.urlopen(base + "/js/app.js") as r:
        assert r.status == 200
        assert "Rover" in r.read().decode("utf-8")
    print("[OK] Test 4: GET /js/app.js works with Rover identity")

    # 5. Asset
    with urllib.request.urlopen(base + "/assets/liquid-glass-background.jpeg") as r:
        assert r.status == 200
    print("[OK] Test 5: GET /assets/liquid-glass-background.jpeg works")

    # 6. Health & OS Binary Detection
    with urllib.request.urlopen(base + "/api/health") as r:
        d = json.load(r)
        assert d.get("ok") is True
        assert d.get("service") == "Rover"
    print(f"[OK] Test 6: GET /api/health works: Service={d.get('service')}, OS={d.get('os')}, Binary={d.get('binary')} (Exists={d.get('binary_exists')})")

    # 7. Tracks
    with urllib.request.urlopen(base + "/api/tracks") as r:
        d = json.load(r)
        tracks_count = len(d.get("tracks", []))
        assert tracks_count > 0
    print(f"[OK] Test 7: GET /api/tracks returned {tracks_count} tracks")

    # 8. Real yt-dlp search using auto-detected OS binary
    print("[...] Running Test 8: Live search using auto-detected binary...")
    with urllib.request.urlopen(base + "/api/search?q=daylight+taylor+swift&limit=2") as r:
        d = json.load(r)
        assert len(d.get("results", [])) > 0
        top = d["results"][0]
        print(f"[OK] Test 8: Live search returned: {top['title']} ({top['id']})")

    # 9. Real yt-dlp stream with Range header using auto-detected OS binary
    print("[...] Running Test 9: Live streaming audio proxy with Range header...")
    req = urllib.request.Request(base + "/api/stream/u9raS7-NisU", headers={"Range": "bytes=0-1023"})
    with urllib.request.urlopen(req) as r:
        assert r.status in (200, 206)
        chunk = r.read()
        print(f"[OK] Test 9: Live stream proxy status {r.status}, received {len(chunk)} bytes")

    print("\n=======================================================")
    print("  ALL 9 END-TO-END VERIFICATION CHECKS PASSED 100%!")
    print("=======================================================")
finally:
    httpd.shutdown()
    httpd.server_close()
