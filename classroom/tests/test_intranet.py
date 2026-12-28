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

    async def test_short_link_only_for_hotspot_students(self):
        ip = "10.42.0.1"
        app = gateway(ip, ipaddress.ip_network("10.42.0.0/24"),
                      httpx.MockTransport(lambda req: httpx.Response(200)), hotspot=True)
        async with self.client() as c:
            self.assertEqual((await c.get("/", headers={"host": "192.168.50.10"})).status_code, 403)
        for source in ("10.42.0.123", "172.16.129.144"):
            transport = httpx.ASGITransport(app=app, client=(source, 10001))
            async with httpx.AsyncClient(transport=transport, base_url="http://" + ip) as c:
                for path in ("/teacher", "/api/teacher/state", "/settings", "/hotspot/wifi.svg"):
                    self.assertEqual((await c.get(path)).status_code, 403)
                self.assertEqual((await c.post("/m")).status_code, 403)
                self.assertEqual((await c.get("/", headers={"host": "untrusted.example"})).status_code, 403)
                if source.startswith("172."):
                    self.assertEqual((await c.get("/")).status_code, 403)
                    continue
                for path in ("/", "/m", "/?next=example"):
                    response = await c.get(path, follow_redirects=True)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(str(response.url), "http://10.42.0.1:8001/m")

    async def test_venue_changes_leave_hotspot_alone(self):
        from unittest.mock import patch
        from deploy.intranet import address, InterfaceServer
        import uvicorn
        network = ipaddress.ip_network("192.168.1.0/24")
        with patch("deploy.intranet.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b'[{"addr_info":[{"local":"172.16.129.144"}]}]'
            self.assertIsNone(address("ethernet", network))
            run.return_value.stdout = b'[{"addr_info":[{"local":"192.168.1.45"}]}]'
            self.assertEqual(address("ethernet", network), "192.168.1.45")
            server = InterfaceServer(uvicorn.Config(self.app,host="192.168.1.45"),"ethernet",network)
            self.assertFalse(await server.on_tick(50))
            run.return_value.stdout = b'[{"addr_info":[{"local":"192.168.1.47"}]}]'
            self.assertTrue(await server.on_tick(100))
