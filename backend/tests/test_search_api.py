import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add backend directory to sys.path
TEST_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TEST_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from musicku.app import ThreadingServer
from musicku.db import initialize_database
from musicku.handler import Handler


class SearchApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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

    @patch("musicku.ytdlp_service.get_ytdlp_binary_path")
    @patch("subprocess.run")
    def test_search_endpoint_with_binary(self, mock_subprocess_run, mock_get_bin):
        mock_bin_path = MagicMock()
        mock_bin_path.exists.return_value = True
        mock_bin_path.__str__.return_value = "/mock/dist/yt-dlp"
        mock_get_bin.return_value = mock_bin_path

        mock_process = MagicMock()
        mock_process.stdout = json.dumps({
            "id": "mockVideo123",
            "title": "Mock Song Title",
            "uploader": "Mock Artist",
            "duration": 210,
            "thumbnail": "https://example.com/thumb.jpg"
        }) + "\n"
        mock_subprocess_run.return_value = mock_process

        url = f"{self.base_url}/api/search?q=mock+binary+song&limit=5"
        with urllib.request.urlopen(url) as resp:
            self.assertEqual(resp.status, 200)
            data = json.load(resp)
            self.assertEqual(data["query"], "mock binary song")
            self.assertEqual(data["count"], 1)
            results = data["results"]
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["id"], "mockVideo123")
            self.assertEqual(results[0]["title"], "Mock Song Title")
            self.assertEqual(results[0]["artist"], "Mock Artist")
            self.assertEqual(results[0]["duration"], 210)

    @patch("musicku.ytdlp_service.get_ytdlp_binary_path")
    @patch("yt_dlp.YoutubeDL")
    def test_search_endpoint_fallback(self, mock_ydl_cls, mock_get_bin):
        mock_get_bin.return_value = None  # simulate binary not found
        mock_instance = mock_ydl_cls.return_value.__enter__.return_value
        mock_instance.extract_info.return_value = {
            "entries": [
                {
                    "id": "fallbackVideo456",
                    "title": "Fallback Song Title",
                    "uploader": "Fallback Artist",
                    "duration": 180,
                    "thumbnail": "https://example.com/thumb2.jpg",
                }
            ]
        }

        url = f"{self.base_url}/api/search?q=mock+fallback+song&limit=5"
        with urllib.request.urlopen(url) as resp:
            self.assertEqual(resp.status, 200)
            data = json.load(resp)
            self.assertEqual(data["query"], "mock fallback song")
            self.assertEqual(data["count"], 1)
            results = data["results"]
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["id"], "fallbackVideo456")
            self.assertEqual(results[0]["title"], "Fallback Song Title")
            self.assertEqual(results[0]["artist"], "Fallback Artist")

    def test_cors_and_options(self):
        # Test OPTIONS preflight
        req = urllib.request.Request(f"{self.base_url}/api/search", method="OPTIONS")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 204)
            self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")
            self.assertIn("GET", resp.headers.get("Access-Control-Allow-Methods", ""))

        # Test CORS headers on GET
        req_get = urllib.request.Request(f"{self.base_url}/api/health")
        with urllib.request.urlopen(req_get) as resp_get:
            self.assertEqual(resp_get.status, 200)
            self.assertEqual(resp_get.headers.get("Access-Control-Allow-Origin"), "*")


if __name__ == "__main__":
    unittest.main()
