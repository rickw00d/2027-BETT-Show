import asyncio
import unittest
from unittest.mock import patch, AsyncMock

from fastapi.testclient import TestClient
from app.main import app
from app.room import room, Run, simulate


class P0(unittest.TestCase):
    def test_teacher_assistant(self):
        c = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 8090))
        h = {"x-teacher":"local"}
        root = "/api/teacher/"
        c.post(root+"reset", headers=h)
        for sid in ("anon-a","anon-b"):
            c.post("/api/submit",json={"session_id":sid,"work":"2x=8\nx=5"})
        entries = c.get(root+"state", headers=h).json()["entries"]
        data = {"ids":[entries[0]["id"]]}
        url = root+"teaching-note"
        self.assertEqual(c.post(url,json=data).status_code,403)
        with patch("app.assistant.available", return_value=True), patch(
            "app.assistant.teaching_note", new=AsyncMock(return_value="Private practice")) as call:
            result = c.post(url, json=data, headers=h)
            self.assertEqual(result.json()["text"],"Private practice")
            call.assert_awaited_once_with(1,1,0)
            call.side_effect = TimeoutError()
            self.assertEqual(c.post(url,json=data,headers=h).status_code,503)
            self.assertFalse(room.drafting)
        for sid in ("anon-a","anon-b"):
            self.assertEqual(c.post("/api/inbox",json={"session_id":sid}).json(),{"text":""})
        self.assertNotIn("Private practice", c.get("/api/stats").text)
        c.post(root+"reset",headers=h)

    def test_fifty(self):
        async def run():
            previous = room.slots
            try:
                room.slots = asyncio.Semaphore(5)
                async def answer(*args, **kwargs):
                    await asyncio.sleep(.005)
                    return "Example", {"completion_tokens":4}
                with patch("app.room.config.MAX_TUTOR_GENERATIONS",5), patch("app.room.llm.chat",answer):
                    self.assertEqual(await simulate(Run(count=50,workers=8)),{"workers":4})
                    await room.task
                    m=room.metrics()
                    self.assertEqual(len({j["question"] for j in room.jobs}),50)
                    self.assertEqual((m["done"],m["failed"],m["tokens"]),(50,0,200))
                    self.assertGreater(m["mean_tps"],0)
                    self.assertNotIn("reply",m)
                    await simulate(Run(count=30,workers=4))
                    await asyncio.sleep(.001)
                    await room.stop()
                    self.assertEqual(room.metrics()["cancelled"]+room.metrics()["done"],30)
            finally:
                room.slots=previous
                room.jobs.clear()
                room.task=None
        asyncio.run(run())
