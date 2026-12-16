import json
from pathlib import Path
import tempfile
import unittest

import httpx

from deploy.internet import credentials, gateway, hostname, initialise

HOST = "class.example.org"
URL = "https://" + HOST


class Internet(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.teacher, self.student = initialise(self.folder)
        self.sent = []

        def backend(req):
            self.sent.append(req)
            if req.url.path == "/api/info":
                return httpx.Response(200, json={"wifi_ssid": "private"})
            if req.url.path == "/api/tutor":
                return httpx.Response(200, content=b"event: done\n\n")
            return httpx.Response(200, content=b"<body>ok</body>")

        self.app = gateway(HOST, self.teacher, self.student, httpx.MockTransport(backend))

    def client(self, peer="127.0.0.1"):
        return httpx.AsyncClient(base_url=URL, transport=httpx.ASGITransport(
            app=self.app, client=(peer, 4000)), headers={
                "origin": URL, "cf-connecting-ip": "192.0.2.1", "x-forwarded-proto": "https"})

    async def join(self, c, role="student"):
        secret = self.student if role == "student" else self.teacher
        response = await c.post("/join", json={"role": role, "code": secret.decode()})
        self.assertEqual(response.status_code, 204)
        for flag in ("Secure", "HttpOnly", "SameSite=strict"):
            self.assertIn(flag, response.headers["set-cookie"])

    async def test_private(self):
        self.assertEqual(initialise(self.folder), (self.teacher, self.student))
        (self.folder / "teacher").chmod(0o644)
        with self.assertRaises(ValueError):
            credentials(self.folder)
        for invalid in ("https://example.org", "example.org/a", "127.0.0.1", "a.b\n"):
            with self.assertRaises(ValueError):
                hostname(invalid)

    async def test_origin(self):
        async with self.client("192.0.2.8") as c:
            self.assertEqual((await c.get("/teacher")).status_code, 403)
        async with self.client() as c:
            for headers in ({"host":"localhost"}, {"x-forwarded-proto":"http"}):
                self.assertEqual((await c.get("/m", headers=headers)).status_code, 403)
            self.assertIn("Classroom code", (await c.get("/m")).text)
            self.assertEqual((await c.get("/api/teacher/state")).status_code, 401)
            self.assertEqual((await c.get("/api/info")).status_code, 401)
            self.assertFalse(self.sent)

    async def test_student(self):
        async with self.client() as c:
            await self.join(c)
            for path in ("/api/teacher/state", "/static/teacher.js", "/docs"):
                self.assertEqual((await c.get(path, headers={"x-teacher":"local"})).status_code, 403)
            self.assertEqual((await c.post("/api/teacher/approve", json={})).status_code, 403)
            self.assertFalse(self.sent)
            self.assertIn("Sign out", (await c.get("/m")).text)
            info = (await c.get("/api/info")).json()
            self.assertEqual(info["public_url"], URL + "/m")
            self.assertFalse(info["wifi_ssid"])
            self.assertIn(b"<svg", (await c.get("/qr.svg")).content)
            r = await c.post("/api/tutor", json={"session_id":"a"*32})
            self.assertIn("text/event-stream", r.headers["content-type"])
            self.assertEqual(r.content, b"event: done\n\n")
            self.assertNotIn("cookie", self.sent[-1].headers)

    async def test_teacher(self):
        async with self.client() as c:
            await self.join(c, "teacher")
            self.assertEqual((await c.get("/api/teacher/state")).status_code, 200)
            self.assertEqual(self.sent[-1].headers["x-teacher"], "local")
            self.assertEqual(self.sent[-1].url.host, "127.0.0.1")
            r = await c.post("/api/teacher/approve", json={}, headers={"origin":"https://other.org"})
            self.assertEqual(r.status_code, 403)
            self.assertEqual(len(self.sent), 1)
            self.assertEqual((await c.post("/logout")).status_code, 303)
            self.assertEqual((await c.get("/api/teacher/state")).status_code, 401)

    async def test_isolation(self):
        async with self.client() as a, self.client() as b:
            await self.join(a)
            await self.join(b)
            for c in (a, a, b):
                await c.post("/api/inbox", json={"session_id":"b"*32})
            ids = [json.loads(r.content)["session_id"] for r in self.sent]
            self.assertEqual(ids[0], ids[1])
            self.assertNotEqual(ids[1], ids[2])
            self.assertNotEqual(ids[0], "b"*32)

    async def test_limits(self):
        async with self.client() as c:
            for _ in range(15):
                r = await c.post("/join", json={"role":"teacher", "code":self.student.decode()})
                self.assertEqual(r.status_code, 403)
            self.assertEqual((await c.post("/join", json={})).status_code, 429)
            self.assertFalse(self.sent)
