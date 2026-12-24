import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from app import hotspot
from deploy import internet, intranet


class HotspotCodes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(hotspot.router)
        settings = patch.multiple(
            hotspot.config, BOOTH_WIFI_SSID='Edge;Xpert', BOOTH_WIFI_PASSWORD='secret:demo,123',
            BOOTH_WIFI_URL="http://10.42.0.1:8001",
        )
        settings.start()
        self.addCleanup(settings.stop)

    def client(self, *, address="127.0.0.1", url="http://127.0.0.1:8001"):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app, client=(address, 12345)), base_url=url,
        )

    async def test_display_codes(self):
        with patch("app.hotspot.qrcode.make", wraps=hotspot.qrcode.make) as make:
            async with self.client() as client:
                status = await client.get("/hotspot/status")
                self.assertEqual(status.json(), {
                    "enabled": True, "ssid": "Edge;Xpert", "student_url": "http://10.42.0.1:8001/m",
                })
                for kind in ("wifi", "student"):
                    response = await client.get(f"/hotspot/{kind}.svg")
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b"<svg", response.content)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertEqual(response.headers["cross-origin-resource-policy"], "same-origin")

            self.assertEqual(make.call_args_list[0].args[0], r"WIFI:T:WPA;S:Edge\;Xpert;P:secret\:demo\,123;;")
            self.assertEqual(make.call_args_list[1].args[0], "http://10.42.0.1:8001/m")

    async def test_local_display_only(self):
        urls = [("10.42.0.22", "http://127.0.0.1:8001"), ("127.0.0.1", "http://10.42.0.1:8001")]
        for address, url in urls:
            async with self.client(address=address, url=url) as client:
                self.assertEqual((await client.get("/hotspot/wifi.svg")).status_code, 404)
        async with self.client() as client:
            self.assertEqual((await client.get("/hotspot/wifi.svg",
                headers={"Sec-Fetch-Site": "cross-site"})).status_code, 404)
        for gateway in (internet, intranet):
            self.assertNotIn("/hotspot/status", gateway.GET)
            self.assertNotIn("/hotspot/wifi.svg", gateway.GET)

    async def test_no_codes_when_hotspot_is_unconfigured(self):
        async with self.client() as client:
            for url in ("", "http://127.0.0.1:8001", "https://10.42.0.1:8001", "http://10.42.0.1:8001/m"):
                with patch.object(hotspot.config, "BOOTH_WIFI_URL", url):
                    self.assertFalse((await client.get("/hotspot/status")).json()["enabled"])
                    self.assertEqual((await client.get("/hotspot/student.svg")).status_code, 404)
            with patch.object(hotspot.config, "BOOTH_WIFI_PASSWORD", ""):
                self.assertEqual((await client.get("/hotspot/wifi.svg")).status_code, 404)
