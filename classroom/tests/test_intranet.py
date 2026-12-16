import ipaddress
import unittest

import httpx

from deploy.intranet import gateway


class Intranet(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.url = "http://192.168.50.10:8001"
        self.sent = []

        def backend(request):
            self.sent.append(request)
            if request.url.path == "/api/info":
                return httpx.Response(200, json={"public_url": "http://localhost/m"})
            return httpx.Response(200, content=b"event: done\n\n",
                                  headers={"content-type": "text/event-stream"})

        self.app = gateway("192.168.50.10", ipaddress.ip_network("192.168.50.0/24"),
                           httpx.MockTransport(backend))

    def client(self, ip="192.168.50.15"):
        transport = httpx.ASGITransport(app=self.app, client=(ip, 1234))
        return httpx.AsyncClient(transport=transport, base_url=self.url)

    async def test_access(self):
        async with self.client("192.168.51.15") as c:
            self.assertEqual((await c.get("/m")).status_code, 403)
        async with self.client() as c:
            for path in ("/teacher", "/api/teacher/state", "/static/teacher.html", "/docs"):
                self.assertEqual((await c.get(path)).status_code, 403)
            self.assertEqual((await c.get("/m", headers={"host": "localhost"})).status_code, 403)
            self.assertEqual((await c.post("/api/teacher/share", json={})).status_code, 403)
            bad = await c.post("/api/tutor", headers={"origin": "http://other"}, json={})
            self.assertEqual(bad.status_code, 403)
        self.assertFalse(self.sent)

    async def test_join(self):
        async with self.client() as c:
            info = (await c.get("/api/info")).json()
            self.assertEqual(info["public_url"], self.url + "/m")
            self.assertIn(b"<svg", (await c.get("/qr.svg")).content)
            for path in ("/m", "/station", "/wall", "/static/common.js"):
                self.assertEqual((await c.get(path)).status_code, 200)

    async def test_stream(self):
        async with self.client() as c:
            r = await c.post("/api/tutor", json={}, headers={"x-teacher": "local"})
            self.assertEqual(r.content, b"event: done\n\n")
            self.assertEqual(r.headers["content-type"], "text/event-stream")
            self.assertNotIn("x-teacher", self.sent[0].headers)
            self.assertEqual(self.sent[0].url.host, "127.0.0.1")
