"""QR codes for the physical display on the EdgeXpert host."""

import io
import re
from ipaddress import IPv4Address, IPv4Network
from urllib.parse import urlsplit

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from . import config

PRIVATE_NETWORKS = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
LOOPBACK = ("127.0.0.1", "::1", "localhost")
PRIVATE_HEADERS = {"Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"}


async def local_display(request: Request):
    if (not request.client or request.client.host not in LOOPBACK
            or request.url.hostname not in LOOPBACK
            or request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none")):
        raise HTTPException(404)


router = APIRouter(prefix="/hotspot", dependencies=[Depends(local_display)])


def student_url():
    """Use the hotspot gateway's IPv4 address, never the host-only classroom URL."""
    try:
        url = urlsplit(config.BOOTH_WIFI_URL)
        if (url.scheme != "http" or url.username is not None or url.password is not None
                or url.port != 8001 or url.path not in ("", "/") or url.query or url.fragment):
            return None
        address = IPv4Address(url.hostname)
    except ValueError:
        return None
    if not any(address in network for network in PRIVATE_NETWORKS):
        return None
    return f"http://{address}:8001/m"


def wifi_payload():
    ssid, password = config.BOOTH_WIFI_SSID, config.BOOTH_WIFI_PASSWORD
    if not ssid or not password:
        return None
    ssid, password = (re.sub(r'([\\;,":])', r'\\\1', field) for field in (ssid, password))
    return f"WIFI:T:WPA;S:{ssid};P:{password};;"


@router.get("/status")
async def status(response: Response):
    response.headers.update(PRIVATE_HEADERS)
    url = student_url()
    enabled = bool(url and wifi_payload())
    return {"enabled": enabled, "ssid": config.BOOTH_WIFI_SSID if enabled else "",
            "student_url": url if enabled else None}


@router.get("/{kind}.svg")
async def qr(kind: str):
    url, wifi = student_url(), wifi_payload()
    if not url or not wifi or kind not in ("wifi", "student"):
        raise HTTPException(404, headers=PRIVATE_HEADERS)
    data = io.BytesIO()
    qrcode.make(wifi if kind == "wifi" else url, image_factory=qrcode.image.svg.SvgPathImage).save(data)
    return Response(data.getvalue(), media_type="image/svg+xml", headers=PRIVATE_HEADERS)
