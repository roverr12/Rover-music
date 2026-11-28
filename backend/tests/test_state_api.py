import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

# Add backend directory to sys.path
TEST_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TEST_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from musicku.app import ThreadingServer
from musicku.db import initialize_database
from musicku.handler import Handler


class StateApiTests(unittest.TestCase):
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

    def request(self, path, client_id=None, method="GET", body=None):
        headers = {}
        if client_id:
            headers["X-Rover-Client"] = client_id
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        return urllib.request.urlopen(req)

    def test_health_check(self):
        with self.request("/api/health") as resp:
            self.assertEqual(resp.status, 200)
            data = json.load(resp)
            self.assertTrue(data.get("ok"))
            self.assertEqual(data.get("service"), "Rover")
            self.assertIn("binary", data)

    def test_state_is_persisted_and_isolated_per_browser(self):
        client_id = "9c14c672-1d3a-40b5-9265-42ed3178423b"
        other_client_id = "9c14c672-1d3a-40b5-9265-42ed3178423c"
        state = {
            "liked": ["u9raS7-NisU", "1"],
            "saved": ["2"],
            "history": ["u9raS7-NisU", "1"],
            "playlists": [{"id": 123, "name": "Favorit", "songIds": ["1", "u9raS7-NisU"]}],
        }

        with self.request("/api/state", client_id) as response:
            self.assertIsNone(json.load(response)["state"])
        with self.request("/api/state", client_id, "PUT", state) as response:
            self.assertEqual(response.status, 200)
        with self.request("/api/state", client_id) as response:
            self.assertEqual(json.load(response)["state"], state)
        with self.request("/api/state", other_client_id) as response:
            self.assertIsNone(json.load(response)["state"])

    def test_invalid_state_is_rejected(self):
        client_id = "3a80222d-907d-4232-9926-502f94d8cbd0"
        invalid_state = {
            "liked": ["invalid***id"],
            "saved": [],
            "history": [],
            "playlists": [],
        }
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/state", client_id, "PUT", invalid_state)
        error.exception.close()
        self.assertEqual(error.exception.code, 400)

    def test_api_requires_a_valid_browser_id(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/state", "not-a-uuid")
        error.exception.close()
        self.assertEqual(error.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
