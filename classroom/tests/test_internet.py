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

        self.app = gateway(HOST, self.teacher, self.student, httpx.MockTransport(backend), folder=self.folder)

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

    async def test_settings_permissions(self):
        async with self.client() as c:
            payload = {"action": "student", "value": "new-code-12345"}
            self.assertEqual((await c.post("/settings", json=payload)).status_code, 401)
            await self.join(c)
            self.assertEqual((await c.get("/settings")).status_code, 403)
            self.assertEqual((await c.post("/settings", json=payload)).status_code, 403)
            await self.join(c, "teacher")
            page = await c.get("/settings")
            self.assertIn(URL + "/m", page.text)
            self.assertNotIn(self.teacher, page.content)
            self.assertNotIn(self.student, page.content)
            self.assertEqual(page.headers["cache-control"], "private, no-store")
            self.assertIn(b"<svg", (await c.get("/settings/qr.svg")).content)
            r = await c.post("/settings", json=payload, headers={"Origin":"https://other.org"})
            self.assertEqual(r.status_code, 403)
            for invalid in ("short", self.teacher.decode(), " leading-space", None):
                r = await c.post("/settings", json=dict(payload, value=invalid))
                self.assertEqual(r.status_code, 400)
            self.assertEqual(credentials(self.folder), (self.teacher, self.student))
            self.assertFalse(self.sent)

    async def test_code_and_signout(self):
        async with self.client() as t, self.client() as a, self.client() as b:
            await self.join(t, "teacher")
            await self.join(a)
            await self.join(b)
            self.assertEqual((await t.post("/settings", json={"action":"signout"})).status_code, 200)
            for c in (a, b):
                self.assertEqual((await c.get("/api/info")).status_code, 401)
                await self.join(c)
            new = "new-visitor-code"
            result = await t.post("/settings", json={"action":"student", "value":new})
            self.assertEqual(result.status_code, 200)
            self.assertNotIn(new, result.text)
            self.assertEqual(credentials(self.folder), (self.teacher, new.encode()))
            for c in (a, b):
                self.assertEqual((await c.get("/api/info")).status_code, 401)
            r = await a.post("/join", json={"role":"student", "code":self.student.decode()})
            self.assertEqual(r.status_code, 403)
            self.assertEqual((await a.post("/join", json={"role":"student", "code":new})).status_code, 204)
            self.assertEqual((await t.get("/settings/qr.svg")).status_code, 200)

    async def test_teacher_rotation(self):
        async with self.client() as a, self.client() as b, self.client() as c:
            await self.join(a, "teacher")
            await self.join(b, "teacher")
            await self.join(c)
            data = {"action":"teacher", "value":"0123456789abcdef"*2, "current":"wrong"}
            self.assertEqual((await a.post("/settings", json=data)).status_code, 403)
            data["current"] = self.teacher.decode()
            self.assertEqual((await a.post("/settings", json=data)).status_code, 200)
            self.assertEqual(credentials(self.folder), (data["value"].encode(), self.student))
            self.assertEqual((await b.get("/api/teacher/state")).status_code, 401)
            self.assertEqual((await a.get("/api/teacher/state")).status_code, 200)
            self.assertEqual((await c.get("/m")).text.count("Sign out"), 1)
            for code, expected in ((data["current"],403),(data["value"],204)):
                r = await b.post("/join", json={"role":"teacher", "code":code})
                self.assertEqual(r.status_code, expected)

    async def test_host_settings(self):
        host = "http://127.0.0.1:8010"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                     base_url=host, headers={"Origin":host}) as c:
            self.assertIn('data-local="yes"', (await c.get("/settings")).text)
            data = {"action":"student", "value":"test-code-1234"}
            self.assertEqual((await c.post("/settings", json=data)).status_code, 403)
            data["current"] = self.teacher.decode()
            r = await c.post("/settings", json=data, headers={"cf-connecting-ip":"192.0.2.23"})
            self.assertEqual(r.status_code, 403)
            self.assertEqual((await c.post("/settings", json=data)).status_code, 200)
            self.assertEqual(credentials(self.folder)[1], data["value"].encode())

    async def test_invitation_qr(self):
        from deploy.internet import invitation_qr
        async with self.client() as teacher, self.client() as visitor:
            await self.join(teacher, "teacher")
            await self.join(visitor)
            self.assertEqual((await visitor.get("/settings/qr.svg")).status_code, 403)
            public = (await visitor.get("/qr.svg")).content
            page = (await teacher.get("/settings")).text
            self.assertLess(page.index('id="generate"'), page.index('id="invite"'))
            self.assertIn("Show full screen", page)
            self.assertIn("Back to Settings", page)
            first = await teacher.get("/settings/qr.svg")
            self.assertEqual(first.content, invitation_qr(URL, self.student))
            self.assertNotEqual(first.content, public)
            self.assertIn("no-store", first.headers["cache-control"])
            cross = await teacher.get("/settings/qr.svg", headers={"sec-fetch-site": "cross-site"})
            self.assertEqual(cross.status_code, 403)
            bad = await teacher.post("/settings", json={"action": "student", "value": "short"})
            self.assertEqual(bad.status_code, 400)
            self.assertEqual((await teacher.get("/settings/qr.svg")).content, first.content)
            new = "Demo+class#2027 & 台灣"
            saved = await teacher.post("/settings", json={"action": "student", "value": new})
            self.assertEqual(saved.status_code, 200)
            current = await teacher.get("/settings/qr.svg?v=1")
            self.assertEqual(current.content, invitation_qr(URL, new.encode()))
            self.assertNotEqual(first.content, current.content)
            self.assertEqual((await teacher.get("/qr.svg")).content, public)

    async def test_exhibition_pins(self):
        from unittest.mock import patch
        host = "http://127.0.0.1:8010"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                     base_url=host, headers={"Origin":host}) as local, self.client() as c:
            self.assertIn("127.0.0.1:8001", (await local.get("/settings")).headers["content-security-policy"])
            self.assertEqual((await c.get("/teacher")).headers["x-frame-options"], "DENY")
            async def issue(role):
                r = await local.post("/settings",json={"action":"pin","role":role})
                self.assertEqual(r.status_code,200)
                self.assertRegex(r.json()["pin"],r"^[0-9]{6}$")
                return r.json()["pin"]
            async def enter(role, pin):
                return (await c.post("/join", json={"role":role, "code":pin})).status_code

            teacher = await issue("teacher")
            student = await issue("student")
            self.assertEqual(await enter("teacher",student),403)
            self.assertEqual(await enter("student",student),204)
            self.assertEqual((await c.post("/settings",json={"action":"pin","role":"teacher"})).status_code,403)
            self.assertEqual((await c.get("/m")).headers["x-frame-options"], "DENY")
            self.assertEqual(await enter("teacher",teacher),204)
            self.assertEqual(await enter("teacher",teacher),403)
            self.assertEqual((await c.get("/wall")).headers["x-frame-options"], "SAMEORIGIN")
            self.assertEqual((await c.get("/teacher")).headers["x-frame-options"], "DENY")
            self.assertEqual((await c.post("/settings",json={"action":"pin","role":"teacher"})).status_code,403)
            self.assertEqual(await enter("student",student),204)
            self.assertEqual((await local.post("/settings",json={"action":"cancel-pin","role":"student"})).status_code,200)
            self.assertEqual(await enter("student",student),403)
            expired = await issue("teacher")
            import time
            with patch("deploy.internet.time.monotonic", return_value=time.monotonic()+301):
                self.assertEqual(await enter("teacher",expired),403)
            pin = await issue("teacher")
            for _ in range(5):
                self.assertEqual(await enter("teacher","000000" if pin!="000000" else "000001"),403)
            self.assertEqual(await enter("teacher",pin),403)
            self.assertEqual(credentials(self.folder),(self.teacher,self.student))
