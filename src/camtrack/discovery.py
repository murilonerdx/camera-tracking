"""Find the camera on the local network and follow it when its IP changes."""
import json
import os
import re
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from . import rtsp

STATE_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "camtrack" / "camera.json"
WORKERS = 32  # larger bursts made the home router drop replies


@dataclass
class Camera:
    host: str
    mac: str | None = None


def local_networks() -> list[str]:
    """Return the /24 prefix of the interface that carries the default route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))  # selects a route; sends nothing
        address = sock.getsockname()[0]
    return [address.rsplit(".", 1)[0]]


def mac_of(host: str) -> str | None:
    out = subprocess.run(["arp", "-a", host], capture_output=True, errors="replace").stdout
    match = re.search(r"([0-9a-f]{2}(?:[-:][0-9a-f]{2}){5})", out, re.I)
    return match[1].lower().replace("-", ":") if match else None


def _port_open(host: str) -> bool:
    try:
        with socket.create_connection((host, rtsp.PORT), 1.5):
            return True
    except OSError:
        return False


def scan() -> list[Camera]:
    hosts = [f"{net}.{i}" for net in local_networks() for i in range(1, 255)]
    with ThreadPoolExecutor(WORKERS) as pool:
        candidates = [h for h, ok in zip(hosts, pool.map(_port_open, hosts)) if ok]
    return [Camera(h, mac_of(h)) for h in candidates if rtsp.is_camera(h)]


def remembered() -> Camera | None:
    try:
        return Camera(**json.loads(STATE_FILE.read_text()))
    except (OSError, ValueError, TypeError):
        return None


def remember(camera: Camera) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(asdict(camera)))


def find(rescan: bool = False) -> Camera | None:
    """Try the last known address first, then scan, preferring the known MAC."""
    known = remembered()
    if known and not rescan and rtsp.is_camera(known.host):
        return known
    found = scan()
    if not found:
        return None
    camera = next((c for c in found if known and c.mac and c.mac == known.mac), found[0])
    remember(camera)
    return camera
