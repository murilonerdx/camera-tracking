"""Live video for the browser through go2rtc.

The camera talks only to our firmware-aware RTSP proxy. go2rtc reads from the
proxy, keeps one connection open and serves WebRTC to the browser (well under a
second of delay, no re-encoding) and an RTSP restream for detection.
"""
import json
import logging
import socket
import subprocess
import urllib.request
from pathlib import Path

from . import discovery, rtsp
from .rtsp_proxy import RtspProxy

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
GO2RTC = ROOT / "tools" / "go2rtc.exe"
CONFIG = ROOT / "data" / "go2rtc.yaml"
PROXY_PORT = 8553
API = "http://127.0.0.1:1984"
RESTREAM = "rtsp://127.0.0.1:8554/camera"


def _target():
    camera = discovery.remembered()
    return (camera.host, rtsp.PORT) if camera else None


def _lan_address() -> str:
    """This computer's LAN address. Browsers do not offer loopback WebRTC candidates."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))  # selects a route; sends nothing
        return sock.getsockname()[0]


def _config() -> dict:
    media = f"{_lan_address()}:8555"
    return {
        "api": {"listen": "127.0.0.1:1984"},
        "rtsp": {"listen": "127.0.0.1:8554"},
        # Media only flows for sessions negotiated through the local-only API.
        "webrtc": {"listen": media, "candidates": [media], "ice_servers": []},
        "streams": {"camera": f"rtsp://127.0.0.1:{PROXY_PORT}/onvif1#backchannel=0"},
        "preload": {"camera": ""},  # stay connected so viewers start quickly
        "log": {"level": "warn"},
    }


class Stream:
    def __init__(self):
        self._proxy = RtspProxy(_target, port=PROXY_PORT)
        self._process: subprocess.Popen | None = None
        self._last_received = 0

    @property
    def available(self) -> bool:
        return GO2RTC.is_file()

    def start(self) -> None:
        self._proxy.start()
        if not self.available:
            log.warning("go2rtc not found at %s; live video is off", GO2RTC)
            return
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(_config(), indent=2))  # JSON is valid YAML
        self._process = subprocess.Popen(
            [str(GO2RTC), "-config", str(CONFIG)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def stop(self) -> None:
        if self._process:
            self._process.terminate()
            try:
                self._process.wait(5)
            except subprocess.TimeoutExpired:
                self._process.kill()

    def receiving(self) -> bool:
        """True while go2rtc keeps getting bytes from the camera.

        Used as the health signal so status checks do not open extra RTSP
        sessions; this firmware stalls when several connect at once.
        """
        try:
            with urllib.request.urlopen(f"{API}/api/streams", timeout=2) as response:
                producers = json.load(response).get("camera", {}).get("producers") or []
        except (OSError, ValueError):
            return False
        received = sum(p.get("bytes_recv") or 0 for p in producers)
        grew = received > self._last_received
        self._last_received = received
        return grew

    def answer(self, offer_sdp: str) -> str:
        """Trade the browser's WebRTC offer for go2rtc's answer."""
        request = urllib.request.Request(
            f"{API}/api/webrtc?src=camera", data=offer_sdp.encode(),
            headers={"Content-Type": "application/sdp"}, method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.read().decode()
