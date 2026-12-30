import asyncio
import ipaddress
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from app import prompts
from deploy import intranet

HOST = "192.168.50.10"
URL = f"http://{HOST}:8001"


class DeviceLimits(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sent = 0
        self.hold = None          # set to an Event to keep replies open
        self.fail = False

        async def backend(request):
            self.sent += 1
            if self.fail:
                raise httpx.ConnectError("down")
            return httpx.Response(200, content=self.reply(),
                                  headers={"content-type": "text/event-stream"})

        # A fixed clock keeps the one-minute window from rolling over mid-test.
        # Replace it only in the gateway: asyncio timers need the real one.
        self.clock = 600.0
        clock = patch.object(intranet, "time", SimpleNamespace(monotonic=lambda: self.clock))
        clock.start()
        self.addCleanup(clock.stop)
        self.app = intranet.gateway(HOST, ipaddress.ip_network("192.168.50.0/24"),
                                    httpx.MockTransport(backend))

    async def reply(self):
        yield b"event: start\ndata: {}\n\n"
        if self.hold:
            await self.hold.wait()
        yield b"event: done\ndata: {}\n\n"

    async def post(self, path, device="192.168.50.15"):
        transport = httpx.ASGITransport(app=self.app, client=(device, 1234))
        async with httpx.AsyncClient(transport=transport, base_url=URL) as c:
            return await c.post(path, json={})

    async def reached(self, count):
        for _ in range(500):
            if self.sent >= count:
                return
            await asyncio.sleep(.01)
        raise AssertionError(f"{self.sent} of {count} requests reached the classroom")

    async def test_rate_is_per_device_and_recovers(self):
        for _ in range(10):
            self.assertEqual((await self.post("/api/tutor")).status_code, 200)
        blocked = await self.post("/api/tutor")
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("wait", blocked.json()["detail"])
        self.assertEqual(blocked.headers["retry-after"], "60")
        self.assertEqual(self.sent, 10)
        self.assertEqual((await self.post("/api/tutor", "192.168.50.16")).status_code, 200)
        self.assertEqual((await self.post("/api/submit")).status_code, 200)
        self.clock += 60
        self.assertEqual((await self.post("/api/tutor")).status_code, 200)

    async def test_polling_and_host_are_not_limited(self):
        for _ in range(40):
            self.assertEqual((await self.post("/api/inbox")).status_code, 200)
            self.assertEqual((await self.post("/api/hello")).status_code, 200)
            self.assertEqual((await self.post("/api/tutor", HOST)).status_code, 200)

    async def test_simultaneous_requests(self):
        self.hold = asyncio.Event()
        open_replies = [asyncio.create_task(self.post("/api/tutor")) for _ in range(2)]
        await self.reached(2)
        self.assertEqual((await self.post("/api/tutor")).status_code, 429)
        # Fifty different phones still reach the tutor together.
        others = [asyncio.create_task(self.post("/api/tutor", f"192.168.50.{n}")) for n in range(20, 70)]
        await self.reached(52)
        self.hold.set()
        for response in await asyncio.gather(*open_replies, *others):
            self.assertEqual(response.status_code, 200)
        self.assertEqual((await self.post("/api/tutor")).status_code, 200)

    async def test_slot_is_freed_when_a_phone_leaves(self):
        self.hold = asyncio.Event()
        for _ in range(3):
            body, gone = [{"type": "http.request", "body": b"{}"}], asyncio.Event()

            async def receive():
                if body:
                    return body.pop()
                await gone.wait()
                return {"type": "http.disconnect"}

            async def send(message):
                if message["type"] == "http.response.body":
                    gone.set()

            scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
                     "http_version": "1.1", "method": "POST", "scheme": "http", "path": "/api/grade",
                     "raw_path": b"/api/grade", "query_string": b"", "root_path": "",
                     "headers": [(b"host", f"{HOST}:8001".encode()), (b"content-type", b"application/json")],
                     "client": ("192.168.50.15", 1), "server": (HOST, 8001)}
            await asyncio.wait_for(self.app(scope, receive, send), 5)
        self.assertEqual(self.sent, 3)
        self.hold.set()
        self.assertEqual((await self.post("/api/grade")).status_code, 200)

    async def test_slot_is_freed_when_the_classroom_is_down(self):
        self.fail = True
        for _ in range(3):
            self.assertEqual((await self.post("/api/grade")).status_code, 502)
        self.fail = False
        self.assertEqual((await self.post("/api/grade")).status_code, 200)


class Prompt(unittest.TestCase):
    def test_no_network_claims(self):
        for level in prompts.LEVELS:
            self.assertNotIn("offline", prompts.tutor_system(level).lower())
