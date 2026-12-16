import json
import unittest
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient, ASGITransport
from app.main import app


class PhotoReview(unittest.IsolatedAsyncioTestCase):
    async def test_correct_and_approve(self):
        admin = "/api/teacher/"
        h = {"x-teacher": "local"}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as c:
            await c.post(admin+"reset", headers=h)
            self.addAsyncCleanup(self.reset)
            photo = dict(session_id="station-first", image="data:image/png;base64,YQ==",
                         send_to_teacher=True)
            bad = await c.post("/api/grade", json={**photo, "image":"data:image/png;base64,A"})
            self.assertEqual(bad.status_code, 400)
            result = dict(readable=True, problem="2(x+3)=14",
                          steps=[dict(text=t) for t in ("2x+6=14","2x=20","x=10","x = 10")])
            with patch("app.main.llm.chat", new=AsyncMock(return_value=(json.dumps(result), {}))):
                self.assertEqual((await c.post("/api/grade", json=photo)).json(), {"pending":True})
            await c.post("/api/submit", json=dict(session_id="second",work="x+1=3\nx=2"))
            async def entries():
                return (await c.get(admin+"state", headers=h)).json()["entries"]
            async def inbox(sid):
                return (await c.post("/api/inbox", json=dict(session_id=sid))).json()["text"]
            first, second = await entries()
            self.assertEqual(first["repeats"], [4])
            self.assertEqual(len(first["working"]), 4)
            url = admin+"transcription"
            body = dict(id=first["id"],problem=first["problem"],working=first["working"][:-1])
            self.assertEqual((await c.post(url,json=body)).status_code,403)
            for change, expected in [({"id":second["id"]},409),({"working":[" "]},422),
                                     ({"working":["x=10"]*13},422)]:
                self.assertEqual((await c.post(url,headers=h,json=body|change)).status_code,expected)
            new = (await c.post(url,headers=h,json=body)).json()["id"]
            item = (await entries())[0]
            self.assertTrue(item["verified"] and item["corrected"])
            self.assertEqual(item["repeats"], [])
            self.assertIn("step 2",item["hint"].lower())
            msg = dict(ids=[first["id"]],text="Check the subtraction.")
            self.assertEqual((await c.post(admin+"approve",headers=h,json=msg)).status_code,409)
            self.assertEqual(await inbox("station-first"), "")
            msg["ids"]=[new]
            self.assertEqual((await c.post(admin+"approve",headers=h,json=msg)).json(),{"sent":1})
            self.assertEqual((await c.post(url,headers=h,json=body|{"id":new})).status_code,409)
            self.assertEqual(await inbox("station-first"),msg["text"])
            self.assertEqual(await inbox("second"), "")

    async def reset(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as c:
            await c.post("/api/teacher/reset",headers={"x-teacher":"local"})
