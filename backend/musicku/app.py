"""Main server application runner for Rover."""

import os
import socket
import socketserver
import sys
import webbrowser
from .config import DATABASE_PATH, PORT
from .db import initialize_database
from .handler import Handler


def get_lan_ip():
    """Detect the local LAN IPv4 address used to reach the network."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"


def find_available_port(start_port=8080, max_attempts=50):
    """Scan for the next available TCP port."""
    for offset in range(max_attempts):
        candidate = start_port + offset
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("0.0.0.0", candidate))
                return candidate
        except (OSError, PermissionError):
            continue
    return start_port


class ThreadingServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def run(port=None, open_browser=None):
    initialize_database(DATABASE_PATH)
    lan_ip = get_lan_ip()

    if port is None:
        port = PORT

    if open_browser is None:
        no_browser_env = os.environ.get("ROVER_NO_BROWSER", "").lower() in ("1", "true", "yes")
        no_browser_arg = "--no-browser" in sys.argv
        open_browser = not (no_browser_env or no_browser_arg)

    # Check and bind with auto-fallback if port is occupied
    httpd = None
    try:
        httpd = ThreadingServer(("0.0.0.0", port), Handler)
    except (PermissionError, OSError) as e:
        print(f"  [Info] Port {port} sedang digunakan ({e}).")
        fallback_port = find_available_port(8081 if port == 8080 else port + 1)
        print(f"  [Info] Menggunakan port yang tersedia: {fallback_port}")
        port = fallback_port
        httpd = ThreadingServer(("0.0.0.0", port), Handler)

    with httpd:
        local_url = f"http://localhost:{port}/"
        lan_url = f"http://{lan_ip}:{port}/"
        print("\n========================================================")
        print("  Rover")
        print(f"  Buka di Laptop : {local_url}")
        print(f"  Buka di HP     : {lan_url}")
        print("  (Pastikan HP dan Laptop terhubung ke Wi-Fi / Hotspot yang sama)")
        print("  Tekan Ctrl+C untuk berhenti")
        print("========================================================\n")
        if open_browser:
            webbrowser.open(local_url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer dihentikan.")


if __name__ == "__main__":
    p = None
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        p = int(sys.argv[1])
    run(port=p)
