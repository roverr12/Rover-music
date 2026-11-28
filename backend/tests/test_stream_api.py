import http.server
import json
import socketserver
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

# Add backend directory to sys.path
TEST_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TEST_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from musicku.app import ThreadingServer
from musicku.db import initialize_database
from musicku.handler import Handler


class MockAudioServer(http.server.SimpleHTTPRequestHandler):
    AUDIO_DATA = b"RIFF" + b"\x00" * 1020  # 1024 bytes mock audio

    def do_GET(self):
        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            parts = range_header[6:].split("-")
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else len(self.AUDIO_DATA) - 1
            chunk = self.AUDIO_DATA[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Type", "audio/mp4")
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(self.AUDIO_DATA)}")
            self.send_header("Content-Length", str(len(chunk)))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self.wfile.write(chunk)
            return

        self.send_response(200)
        self.send_header("Content-Type", "audio/mp4")
        self.send_header("Content-Length", str(len(self.AUDIO_DATA)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self.wfile.write(self.AUDIO_DATA)

    def log_message(self, *args):
        pass


class StreamApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Start mock upstream server
        cls.mock_httpd = socketserver.TCPServer(("127.0.0.1", 0), MockAudioServer)
        cls.mock_thread = threading.Thread(target=cls.mock_httpd.serve_forever, daemon=True)
        cls.mock_thread.start()
        cls.mock_url = f"http://127.0.0.1:{cls.mock_httpd.server_address[1]}/test.m4a"

        # Start MusicKu test server
        cls.temp_directory = tempfile.TemporaryDirectory()

        class TestHandler(Handler):
            database_path = Path(cls.temp_directory.name) / "test.sqlite3"

        initialize_database(TestHandler.database_path)
        cls.httpd = ThreadingServer(("127.0.0.1", 0), TestHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.temp_directory.cleanup()

        cls.mock_httpd.shutdown()
        cls.mock_httpd.server_close()
        cls.mock_thread.join()

    @patch("musicku.stream_proxy.get_stream_info")
    def test_stream_full_content(self, mock_stream_info):
        mock_stream_info.return_value = {
            "url": self.mock_url,
            "headers": {},
            "ext": "m4a",
            "filesize": 1024
        }
        url = f"{self.base_url}/api/stream/abcdefghijk"
        with urllib.request.urlopen(url) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Content-Type"), "audio/mp4")
            data = resp.read()
            self.assertEqual(len(data), 1024)

    @patch("musicku.stream_proxy.get_stream_info")
    def test_stream_range_content(self, mock_stream_info):
        mock_stream_info.return_value = {
            "url": self.mock_url,
            "headers": {},
            "ext": "m4a",
            "filesize": 1024
        }
        url = f"{self.base_url}/api/stream/abcdefghijk"
        req = urllib.request.Request(url, headers={"Range": "bytes=0-99"})
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 206)
            self.assertEqual(resp.headers.get("Content-Range"), "bytes 0-99/1024")
            data = resp.read()
            self.assertEqual(len(data), 100)


if __name__ == "__main__":
    unittest.main()
