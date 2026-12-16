import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app.main import app
from app.room import room
from app.voice import spoken


class FeedbackPlayback(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.message = {"text":"Check 2x + 6 = 14.", "lang":"en"}
        room.published["recipient"] = self.message
        self.addCleanup(room.published.pop, "recipient", None)

    def read(self, target, sid="recipient"):
        return self.client.post("/api/inbox",json=dict(
            session_id=sid, target=target, original=self.message["text"]))

    def test_selected_language_and_original(self):
        with patch("app.feedback.llm.chat", new=AsyncMock(return_value=("请检查 {M1}。",{}))) as call:
            self.assertEqual(self.read("zh-TW","other").status_code,409)
            self.assertEqual(self.read("xx").status_code,422)
            call.assert_not_awaited()
            self.assertEqual(self.read("zh-TW").json(),{"text":"請檢查 2x + 6 = 14。","lang":"zh-TW"})
            self.assertEqual(self.read("zh-CN").json()["text"],"请检查 2x + 6 = 14。")
            self.assertEqual(self.client.post("/api/inbox",json={"session_id":"recipient"}).json(),self.message)

    def test_stale_or_changed_maths(self):
        with patch("app.feedback.llm.chat", new=AsyncMock(return_value=("答案是 5",{}))):
            self.assertEqual(self.read("zh-CN").status_code,503)
        async def replace(*args, **kwargs):
            room.published.pop("recipient")
            return "请检查 {M1}。",{}
        with patch("app.feedback.llm.chat",replace):
            self.assertEqual(self.read("zh-CN").status_code,409)

    def test_mandarin(self):
        self.assertEqual(spoken("2x - 6 = -4","zh-TW"),"2艾克斯减6等于负4")
        self.assertEqual(spoken("x-3","zh-CN"),"艾克斯减3")
        self.assertIn("EdgeXpert",spoken("使用 EdgeXpert。","zh-TW"))
