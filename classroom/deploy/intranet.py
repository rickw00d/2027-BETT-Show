"""Expose selected classroom routes on a single approved IPv4 network."""
import argparse
import asyncio
import io
import ipaddress
import json
import subprocess
import time

import httpx
import qrcode
import qrcode.image.svg
import uvicorn
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

LOCAL = "http://127.0.0.1:8001"
ASSETS = """
bett.css common.css common.js inbox.js inter.woff2 msi.png questions.js student-globe.png
student.css voice.css voice.js workbook.png workspace.css
"""
GET = {"/m", "/wall", "/station", "/api/stats", "/api/info"}
GET.update("/static/" + name for name in ASSETS.split())
POST = {"/api/" + name for name in "hello tutor grade submit inbox speech".split()}


def address(interface, network):
    result = subprocess.run([
        "ip", "-j", "-4", "addr", "show", "dev", interface, "scope", "global"
    ], capture_output=True, timeout=3)
    if result.returncode:
        return None
    for device in json.loads(result.stdout):
        for item in device["addr_info"]:
            if ipaddress.IPv4Address(item["local"]) in network:
                return item["local"]
    return None


def gateway(ip, network, transport=None, *, hotspot=False):
    host = f"{ip}:8001"
    url = f"http://{host}"
    buf = io.BytesIO()
    qrcode.make(url + "/m", image_factory=qrcode.image.svg.SvgPathImage, border=1).save(buf)

    async def serve(req):
        if not req.client or ipaddress.ip_address(req.client.host) not in network:
            return Response(status_code=403)
        # Only the dedicated hotspot redirects short HTTP links. Never proxy
        # credentials, POSTs or arbitrary paths received on the short origin.
        if (hotspot and req.method == "GET" and req.scope["path"] in ("/", "/m")
                and req.headers.get("host") in (ip, ip + ":80")):
            return RedirectResponse(url + "/m", status_code=302,
                                    headers={"Cache-Control": "no-store"})
        if (req.headers.get("host") != host
                or req.headers.get("origin", url) != url):
            return Response(status_code=403)
        path = req.scope["path"]
        if req.method == "GET" and path == "/":
            return RedirectResponse("/m")
        if req.method == "GET" and path == "/qr.svg":
            return Response(buf.getvalue(), media_type="image/svg+xml",
                            headers={"Cache-Control": "no-store"})
        if path not in {"GET": GET, "POST": POST}.get(req.method, set()):
            return Response(status_code=403)

        # Only forward known routes. Never relay cookies, proxy or teacher headers.
        headers = {"Accept-Encoding": "identity", "Host": host}
        if req.method == "POST":
            if req.headers.get("sec-fetch-site", "none") not in ("none", "same-origin"):
                return Response(status_code=403)
            if req.headers.get("content-type", "").split(";")[0] != "application/json":
                return Response(status_code=415)
            headers["Content-Type"] = "application/json"
        body = bytearray()
        async for chunk in req.stream():
            if len(body) + len(chunk) > 6 * 1024 * 1024:
                return Response(status_code=413)
            body.extend(chunk)

        client = httpx.AsyncClient(trust_env=False, timeout=240, transport=transport)
        streaming = False
        try:
            request = client.build_request(req.method, LOCAL + path, headers=headers,
                                           content=bytes(body))
            result = await client.send(request, stream=True)
            if path == "/api/info" and result.is_success:
                data = json.loads(await result.aread())
                data["public_url"] = url + "/m"
                return JSONResponse(data)
            out = {k: v for k, v in result.headers.items()
                   if k in ("content-type", "content-language", "cache-control")}
            response = StreamingResponse(result.aiter_bytes(), status_code=result.status_code,
                                         headers=out, background=BackgroundTask(client.aclose))
            streaming = True
            return response
        except httpx.HTTPError:
            return Response(status_code=502)
        finally:
            if not streaming:
                await client.aclose()

    return Starlette(routes=[Route("/{path:path}", serve, methods=["GET", "POST"])])


class InterfaceServer(uvicorn.Server):
    """Leave the old listener when DHCP changes. systemd starts a fresh one."""
    def __init__(self, config, interface, network):
        super().__init__(config)
        self.interface = interface
        self.network = network

    async def on_tick(self, counter):
        if await super().on_tick(counter):
            return True
        if counter % 50 == 0:
            current = await asyncio.to_thread(address, self.interface, self.network)
            if current != self.config.host:
                print("Classroom address changed. Releasing the old listener.", flush=True)
                return True
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("interface")
    parser.add_argument("network", type=ipaddress.IPv4Network)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--hotspot", action="store_true")
    args = parser.parse_args()
    if not any(args.network.subnet_of(ipaddress.IPv4Network(block))
               for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        parser.error("Choose a private IPv4 subnet")
    ip = address(args.interface, args.network)
    if not ip:
        message = "Waiting for a classroom address on the configured interface"
        if args.check:
            raise SystemExit(message)
        print(message, flush=True)
        while not ip:
            time.sleep(5)
            ip = address(args.interface, args.network)
    print(f"Student URL: http://{ip}:8001/m", flush=True)
    if not args.check:
        config = uvicorn.Config(gateway(ip, args.network, hotspot=args.hotspot),
                                host=ip, port=8001, proxy_headers=False,
                                access_log=False, limit_concurrency=100,
                                timeout_graceful_shutdown=5)
        InterfaceServer(config, args.interface, args.network).run()
