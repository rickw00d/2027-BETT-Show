import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app


class PreviousWork(unittest.TestCase):
    def test_archive_is_private_and_cannot_be_published(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "previous-work.json"
            row = dict(student="Student 12345", id="old-id", problem="x=2", working=["x=2"],
                       hint="", verified=True, photo=False, corrected=False, repeats=[],
                       shared=True, received=True)
            client = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 5050))
            url = "/api/teacher/previous-work"
            headers = {"X-Teacher": "local"}
            with patch("app.room.PREVIOUS_WORK", path):
                self.assertEqual(client.get(url, headers=headers).json(), [])
                path.write_text(json.dumps([row]))
                path.chmod(0o600)
                self.assertEqual(client.get(url).status_code, 403)
                response = client.get(url, headers=headers)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(response.json(), [{k:v for k,v in row.items() if k!="id"}])
                self.assertEqual(client.post("/api/teacher/approve", headers=headers,
                    json={"ids":["old-id"],"text":"Check your answer."}).status_code,409)
                path.chmod(0o644)
                self.assertEqual(client.get(url, headers=headers).status_code,503)
