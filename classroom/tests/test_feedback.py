import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app.main import app
from app.room import room


class EnglishOnly(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_approved_feedback_is_delivered_verbatim_to_selected_student(self):
        message = {"text": "Check 2x + 6 = 14."}
        room.published["recipient"] = message
        self.addCleanup(room.published.pop, "recipient", None)
        old_fields = {"target": "fr", "original": message["text"]}

        self.assertEqual(self.client.post("/api/inbox", json={
            "session_id": "recipient", **old_fields
        }).json(), message)
        self.assertEqual(self.client.post("/api/inbox", json={
            "session_id": "other", **old_fields
        }).json(), {"text": ""})

    def test_tutor_and_grader_ignore_legacy_language(self):
        async def stream(*args, **kwargs):
            self.assertIn("British English", args[2][0]["content"])
            self.assertIn("British English", args[2][-1]["content"])
            yield {"type": "text", "text": "Try dividing both sides."}

        with patch("app.main.llm.stream_chat", stream):
            response = self.client.post("/api/tutor", json={
                "session_id": "test-english", "lang": "fr",
                "messages": [{"role": "user", "content": "Comment résoudre 2x = 8 ?"}],
            })
            self.assertIn("Try dividing both sides.", response.text)

        with patch("app.main.llm.chat", new=AsyncMock(return_value=(
            '{"readable": true, "problem": "2x = 8", "steps": [{"text": "4x = 8"}]}', {}
        ))) as chat:
            response = self.client.post("/api/grade", json={
                "session_id": "test-english", "lang": "fr", "image": "data:image/png;base64,QQ==",
            })
            self.assertIn("British English", chat.await_args.args[2][0]["content"])
            self.assertIn("step 1", response.json()["result"]["hint"])
