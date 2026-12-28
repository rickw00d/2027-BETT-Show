"""Authenticated HTTPS classroom gateway behind a named Cloudflare Tunnel."""
import argparse
import hashlib
import hmac
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import time
import tempfile
from collections import OrderedDict
from urllib.parse import urlencode

import httpx
import qrcode
import qrcode.image.svg
import uvicorn
from starlette.applications import Starlette
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

from .intranet import GET, LOCAL, POST

CONFIG = Path.home() / ".config" / "bett-classroom"
TEACHER_GET = {"/teacher", "/static/teacher.js", "/static/teacher.css", "/api/teacher/state"}
TEACHER_POST = {"/api/teacher/" + action for action in (
    "transcription", "draft", "teaching-note", "approve", "simulate", "stop", "reset"
)}
COOKIE = "__Host-bett"
PAGES = {"/m", "/wall", "/station", "/teacher"}
MAX_BODY = 6 * 1024 * 1024


def hostname(value):
    if len(value) > 253 or "." not in value or not all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in value.split(".")
    ) or not value.split(".")[-1].isalpha():
        raise ValueError("Supply a DNS hostname without scheme, path or port")
    return value


def private_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid():
        raise ValueError(f"Expected an owner-only regular file: {path}")
    return path.read_text().strip()


def initialise(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, size in (("teacher", 32), ("student", 9)):
        path = folder / name
        if not path.exists():
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                print(secrets.token_urlsafe(size), file=f)
    return credentials(folder)


def credentials(folder):
    teacher, student = (private_file(folder / key) for key in ("teacher", "student"))
    if len(teacher) < 32 or len(student) < 12 or teacher == student:
        raise ValueError("Use distinct generated keys for teacher and student")
    return teacher.encode(), student.encode()


class Limits:
    """Fixed one-minute windows with bounded memory for a single worker."""
    def __init__(self):
        self.counters = OrderedDict()

    def exhausted(self, key, maximum):
        window, count = self.counters.get(key, (None, 0))
        return window == int(time.monotonic() // 60) and count >= maximum

    def allow(self, key, maximum):
        window = int(time.monotonic() // 60)
        old, count = self.counters.pop(key, (window, 0))
        count = count + 1 if old == window else 1
        self.counters[key] = window, count
        if len(self.counters) > 4096:
            self.counters.popitem(last=False)
        return count <= maximum


def replace_secret(folder, name, value):
    # Commit only after the owner-only replacement is completely written.
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(value + b"\n")
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, folder / name)
        finally:
            tmp.unlink(missing_ok=True)


def invitation_qr(origin, student):
    # The browser consumes this fragment locally, without sending it in the HTTP request.
    target = origin + "/m#" + urlencode({"code": student})
    image = io.BytesIO()
    qrcode.make(target, image_factory=qrcode.image.svg.SvgPathImage, border=4).save(image)
    return image.getvalue()


def gateway(host, teacher, student, transport=None, *, folder=None):
    origin = "https://" + hostname(host)
    theme = (Path(__file__).resolve().parents[1] / "static" / "bett.css").read_text()
    login = Path(__file__).with_name("join.html").read_text().replace("/*BETT_THEME*/", theme)
    qr = io.BytesIO()
    qrcode.make(origin + "/m", image_factory=qrcode.image.svg.SvgPathImage, border=1).save(qr)
    invitation = invitation_qr(origin, student)
    sessions = OrderedDict()
    limits = Limits()
    salt = secrets.token_bytes(32)
    # Temporary access is opt-in, held in memory and separate from saved secrets.
    pins = {}

    def redeem(role, supplied):
        if not re.fullmatch(rb"[0-9]{6}", supplied) or role not in pins:
            return False
        value, expiry, attempts = pins[role]
        if time.monotonic() >= expiry:
            del pins[role]
            return False
        if not hmac.compare_digest(supplied, value):
            if attempts <= 1:
                del pins[role]
            else:
                pins[role] = (value, expiry, attempts - 1)
            return False
        if role == "teacher":
            del pins[role]
        return True

    def settings(data, key, local):
        nonlocal teacher, student, invitation
        if not local and sessions.get(key, ("", 0))[0] != "teacher":
            return Response(status_code=403)
        action = data.get("action")
        if action in ("pin", "cancel-pin"):
            role = data.get("role")
            if role not in ("teacher", "student") or (role == "teacher" and not local):
                return Response(status_code=403)
            if action == "cancel-pin":
                pins.pop(role, None)
                return JSONResponse({"ok": True})
            if not limits.allow(("issue", role), 10):
                return Response(status_code=429)
            ttl, tries = (300, 5) if role == "teacher" else (3600, 20)
            while True:
                pin = f"{secrets.randbelow(1000000):06d}"
                if all(pin.encode() != other[0] for other in pins.values()):
                    break
            pins[role] = (pin.encode(), time.monotonic() + ttl, tries)
            return JSONResponse({"ok": True, "pin": pin, "seconds": ttl})
        if action not in ("teacher", "student", "signout"):
            return Response(status_code=400)
        if local or action == "teacher":
            if not limits.allow(("verify", key if not local else "host"), 10):
                return Response(status_code=429)
            supplied = data.get("current")
            if not isinstance(supplied, str) or not hmac.compare_digest(
                    supplied.encode("utf-8", "replace"), teacher):
                return JSONResponse({"detail": "Check your current teacher password."}, status_code=403)
        if action != "signout":
            value = data.get("value")
            minimum = 32 if action == "teacher" else 12
            if (not isinstance(value, str) or not minimum <= len(value) <= 120
                    or not value.isprintable() or value.strip() != value):
                return JSONResponse({"detail": f"Use {minimum}–120 characters with no outer spaces."},
                                    status_code=400)
            encoded = value.encode()
            if encoded in (teacher, student):
                return JSONResponse({"detail": "Choose a new, distinct value."}, status_code=400)
            try:
                if folder is None or credentials(folder) != (teacher, student):
                    return JSONResponse({"detail": "Settings have changed. Restart the gateway."}, status_code=409)
                if action == "student":
                    next_invitation = invitation_qr(origin, encoded)
                replace_secret(folder, action, encoded)
            except (OSError, ValueError):
                return JSONResponse({"detail": "Could not save settings. Check file permissions."}, status_code=503)
            if action == "teacher":
                teacher = encoded
            else:
                student, invitation = encoded, next_invitation
        affected = "teacher" if action == "teacher" else "student"
        pins.pop(affected, None)
        for token, (role, _) in list(sessions.items()):
            if role == affected and (local or token != key):
                del sessions[token]
        return JSONResponse({"ok": True})

    async def handle(req):
        path = req.scope["path"]
        post = req.method == "POST"
        # Only serve settings on the local port for direct, unproxied browser requests.
        local = (path in ("/settings", "/settings/qr.svg") and req.client
                 and req.client.host == "127.0.0.1" and req.headers.get("host") == "127.0.0.1:8010"
                 and not any(h.startswith(("cf-", "x-forwarded-")) for h in req.headers))
        if not local and (not req.client or req.client.host != "127.0.0.1" or
                req.headers.get("host") != host or req.headers.get("x-forwarded-proto") != "https"):
            return Response(status_code=403)
        try:
            peer = "host" if local else str(ipaddress.ip_address(req.headers.get("cf-connecting-ip", "")))
        except ValueError:
            return Response(status_code=403)
        expected = "http://127.0.0.1:8010" if local else origin
        if post and (req.headers.get("origin") != expected or
                     req.headers.get("sec-fetch-site", "same-origin") != "same-origin"):
            return Response(status_code=403)
        if req.method == "GET" and path == "/":
            return RedirectResponse("/m")
        key = req.cookies.get(COOKIE, "")
        role, expiry = sessions.get(key, ("", 0))
        if expiry <= time.monotonic():
            sessions.pop(key, None)
            role = ""
        if req.method == "GET" and path == "/logout":
            return HTMLResponse('<form method="post" action="/logout"><button>Sign out of this classroom</button></form>')
        if post and path == "/logout":
            sessions.pop(key, None)
            result = RedirectResponse("/m", status_code=303)
            result.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
            return result
        if path in ("/settings", "/settings/qr.svg"):
            if not local and role != "teacher":
                if not role and req.method == "GET" and path == "/settings":
                    return HTMLResponse(login)
                return Response(status_code=403 if role else 401)
            if req.method == "GET":
                if path.endswith(".svg"):
                    if req.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
                        return Response(status_code=403)
                    return Response(invitation, media_type="image/svg+xml",
                                    headers={"Cross-Origin-Resource-Policy": "same-origin"})
                page = Path(__file__).with_name("settings.html").read_text()
                return HTMLResponse(page.replace("/*BETT_THEME*/", theme).replace("{{url}}", origin + "/m")
                                    .replace("{{local}}", "yes" if local else "no"))
            if not post or path != "/settings":
                return Response(status_code=405)
        elif post and path == "/join":
            # Count failed sign-ins separately so a group sharing one IP can join.
            if limits.exhausted(("join", peer), 15) or not limits.allow(("join-rate", peer), 120):
                return Response(status_code=429)
        elif not role or (path == "/teacher" and role != "teacher"):
            if req.method == "GET" and path in PAGES:
                return HTMLResponse(login)
            return Response(status_code=401 if not role else 403)
        elif path in TEACHER_GET | TEACHER_POST:
            if role != "teacher" or path not in (TEACHER_POST if post else TEACHER_GET):
                return Response(status_code=403)
        elif req.method == "GET" and path == "/qr.svg":
            return Response(qr.getvalue(), media_type="image/svg+xml")
        elif path not in {"GET": GET, "POST": POST}.get(req.method, set()):
            return Response(status_code=403)

        if not limits.allow(("requests", key or peer), 240):
            return Response(status_code=429)
        if post and path not in ("/join", "/api/hello", "/api/inbox"):
            if not limits.allow(("actions", key), 30):
                return Response(status_code=429)
        body = b""
        if post:
            if req.headers.get("content-type", "").split(";")[0] != "application/json":
                return Response(status_code=415)
            raw = bytearray()
            limit = MAX_BODY if path == "/api/grade" else 256 * 1024
            async for chunk in req.stream():
                if len(raw) + len(chunk) > limit:
                    return Response(status_code=413)
                raw.extend(chunk)
            try:
                data = json.loads(raw)
            except (ValueError, RecursionError):
                return Response(status_code=400)
            if not isinstance(data, dict):
                return Response(status_code=400)
            if path == "/settings":
                return settings(data, key, local)
            if path == "/join":
                target = data.get("role")
                if target not in ("teacher", "student"):
                    return Response(status_code=403 if limits.allow(("join", peer), 15) else 429)
                supplied = str(data.get("code", "")).encode("utf-8", "replace")
                if not (hmac.compare_digest(supplied, teacher if target == "teacher" else student)
                        or redeem(target, supplied)):
                    return Response(status_code=403 if limits.allow(("join", peer), 15) else 429)
                sessions.pop(key, None)
                token = secrets.token_urlsafe(32)
                age = 3600 if target == "teacher" else 14400
                sessions[token] = (target, time.monotonic() + age)
                if len(sessions) > 512:
                    sessions.popitem(last=False)
                response = Response(status_code=204)
                response.set_cookie(COOKIE, token, max_age=age, httponly=True,
                                    secure=True, samesite="strict")
                return response
            if path in POST and path != "/api/speech":
                sid = data.get("session_id")
                if not isinstance(sid, str) or not re.fullmatch(r"(station-)?[0-9a-f]{32}", sid):
                    return Response(status_code=400)
                # Bind inbox identities to the signed-in browser, preserving the visible suffix.
                digest = hmac.new(salt, (key + sid).encode(), hashlib.sha256).hexdigest()
                prefix = "station-" if sid.startswith("station-") else ""
                data["session_id"] = prefix + digest[:40] + sid[-5:]
            try:
                body = json.dumps(data, allow_nan=False).encode()
            except (ValueError, RecursionError):
                return Response(status_code=400)

        # Construct a fresh, fixed-origin request only after route and role checks.
        headers = {"Content-Type": "application/json", "Accept-Encoding": "identity"}
        if path in TEACHER_GET | TEACHER_POST:
            headers["X-Teacher"] = "local"
        client = httpx.AsyncClient(transport=transport, trust_env=False, timeout=180)
        streaming = False
        try:
            upstream = await client.send(client.build_request(req.method, LOCAL + path,
                                         headers=headers, content=body), stream=True)
            if upstream.status_code >= 500:
                return JSONResponse({"detail": "Classroom unavailable."}, status_code=502)
            if path == "/api/info" and upstream.is_success:
                info = json.loads(await upstream.aread())
                info.update(public_url=origin + "/m", wifi_ssid="", internet=True)
                return JSONResponse(info)
            if path == "/api/tutor" and upstream.is_success:
                async def events():
                    try:
                        async for chunk in upstream.aiter_bytes():
                            yield chunk
                    finally:
                        await upstream.aclose()
                        await client.aclose()
                streaming = True
                return StreamingResponse(events(), media_type="text/event-stream")
            if path in PAGES and upstream.is_success:
                page = (await upstream.aread()).decode()
                if path == "/m":
                    # A visitor who is already signed in skips the login page.
                    page = page.replace("<head>", '<head><script>if(location.hash.startsWith("#code="))'
                                        'history.replaceState(null,"",location.pathname);</script>', 1)
                if path == "/wall":
                    page = page.replace('1. Join Wi-Fi <b id="ssid">…</b>', '1. Get the classroom code<b id="ssid"></b>')
                signout = '<a href="/logout" style="padding:8px;color:#1557a3;background:white;border-radius:6px">Sign out</a>'
                if req.headers.get("sec-fetch-dest") == "iframe":
                    signout = ""
                if path == "/wall":
                    page = page.replace("</footer>", signout + "</footer>")
                elif path == "/teacher":
                    page = page.replace("</nav>", signout + "</nav>")
                else:
                    page = page.replace("</body>", signout + "</body>")
                controls = """<script>const originalFetch=window.fetch.bind(window);
window.fetch=async(...args)=>{const result=await originalFetch(...args);
if(result.status===401)location.reload();return result;};</script>"""
                return HTMLResponse(page.replace("</body>", controls + "</body>"))
            out = {k: v for k, v in upstream.headers.items() if k in ("content-type", "content-language")}
            return Response(await upstream.aread(), status_code=upstream.status_code, headers=out)
        except httpx.HTTPError:
            return Response(status_code=502)
        finally:
            if not streaming:
                await client.aclose()

    async def serve(req):
        result = await handle(req)
        # Only teacher-owned sheets may be framed. Never allow external parents.
        path = req.scope["path"]
        local_settings = (path == "/settings" and req.headers.get("host") == "127.0.0.1:8010"
                          and req.client and req.client.host == "127.0.0.1" and result.status_code == 200)
        role, expiry = sessions.get(req.cookies.get(COOKIE, ""), ("", 0))
        sheet = (path in ("/m", "/station", "/wall", "/settings")
                 and role == "teacher" and expiry > time.monotonic())
        ancestors = "'self'" if sheet else "'none'"
        if local_settings:
            ancestors = "http://127.0.0.1:8001 http://localhost:8001"
        else:
            result.headers["X-Frame-Options"] = "SAMEORIGIN" if sheet else "DENY"
        result.headers.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                               "Referrer-Policy": "no-referrer",
                               "Content-Security-Policy": f"frame-ancestors {ancestors}; base-uri 'none'; form-action 'self'"})
        return result

    return Starlette(routes=[Route("/{path:path}", serve, methods=["GET", "POST"])])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("host", type=hostname)
    parser.add_argument("--init", action="store_true")
    args = parser.parse_args()
    if args.init:
        initialise(CONFIG)
    else:
        uvicorn.run(gateway(args.host, *credentials(CONFIG), folder=CONFIG), host="127.0.0.1", port=8010,
                    proxy_headers=False, access_log=False, limit_concurrency=100)
