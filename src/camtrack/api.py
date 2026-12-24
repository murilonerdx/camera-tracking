"""HTTP API and dashboard. Bound to this computer only."""
import threading
import time
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import credentials, discovery, rtsp
from .video import VideoReader, stream_url

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
RESCAN_SECONDS = 60

app = FastAPI(title="Camera Tracking", docs_url=None, redoc_url=None)
_scan_lock = threading.Lock()
_last_scan = float("-inf")


@app.middleware("http")
async def reject_other_sites(request: Request, call_next):
    """Stop other web pages open in the browser from driving the camera."""
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).hostname not in LOCAL_HOSTS:
        return JSONResponse({"detail": "Origin not allowed"}, 403)
    return await call_next(request)


app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL_HOSTS))


def _source() -> str | None:
    camera, creds = discovery.remembered(), credentials.load()
    return stream_url(camera.host, creds) if camera and creds else None


video = VideoReader(_source)


def _scan() -> None:
    global _last_scan
    if not _scan_lock.acquire(blocking=False):
        return
    try:
        discovery.find(rescan=True)
    finally:
        _last_scan = time.monotonic()
        _scan_lock.release()


def _host() -> str:
    camera = discovery.remembered()
    if camera is None:
        raise HTTPException(409, "Camera not found yet")
    return camera.host


@app.get("/api/status")
def status():
    camera = discovery.remembered()
    state = rtsp.check(camera.host, credentials.load()) if camera else rtsp.State.OFFLINE
    if state is rtsp.State.OFFLINE and time.monotonic() - _last_scan > RESCAN_SECONDS:
        threading.Thread(target=_scan, daemon=True).start()
    return {"state": state, "host": camera and camera.host, "scanning": _scan_lock.locked()}


@app.post("/api/discover")
def discover():
    _scan()
    return status()


class Login(BaseModel):
    user: str = Field(min_length=1, max_length=64, pattern=r'^[^\s"\\]+$')
    password: SecretStr = Field(min_length=1, max_length=128)


@app.put("/api/credentials")
def set_credentials(login: Login):
    creds = credentials.Credentials(login.user, login.password.get_secret_value())
    state = rtsp.check(_host(), creds)
    saved = state in (rtsp.State.READY, rtsp.State.UNKNOWN)
    if saved:
        credentials.save(creds.user, creds.password)
    return {"state": state, "saved": saved}


class Move(BaseModel):
    direction: Literal["up", "down", "left", "right"]


@app.post("/api/move")
def move(body: Move):
    try:
        response = rtsp.move(_host(), body.direction, credentials.load())
    except (OSError, ValueError):
        raise HTTPException(502, "Camera did not answer")
    if response.status != 200:
        raise HTTPException(502, f"Camera refused the command ({response.status})")
    return {"accepted": True}


@app.get("/api/video")
def live():
    def frames():
        sequence = 0
        while (item := video.next_frame(sequence)) is not None:
            sequence, jpeg = item
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"

    first = video.next_frame(0)
    if first is None:
        raise HTTPException(503, "No video from the camera")
    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
