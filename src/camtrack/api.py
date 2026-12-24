"""HTTP API and dashboard. Bound to this computer only."""
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import credentials, discovery, onvif, rtsp
from .stream import Stream

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
RESCAN_SECONDS = 60

stream = Stream()


@asynccontextmanager
async def lifespan(_app):
    stream.start()
    yield
    stream.stop()


app = FastAPI(title="Camera Tracking", docs_url=None, redoc_url=None, lifespan=lifespan)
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


CHECK_SECONDS = 15
RESCAN_AFTER = 3  # consecutive failed checks before scanning the network
_cache: dict = {"at": float("-inf"), "state": rtsp.State.OFFLINE, "fails": 0}


def _camera_state(host: str) -> rtsp.State:
    if stream.receiving():
        return rtsp.State.READY
    if time.monotonic() - _cache["at"] < CHECK_SECONDS:
        return _cache["state"]
    state = rtsp.State.OFFLINE
    for _ in range(2):  # the camera sometimes misses one request while busy
        state = rtsp.check(host, credentials.load())
        if state is not rtsp.State.OFFLINE:
            break
    _cache.update(at=time.monotonic(), state=state,
                  fails=_cache["fails"] + 1 if state is rtsp.State.OFFLINE else 0)
    return state


@app.get("/api/status")
def status():
    camera = discovery.remembered()
    state = _camera_state(camera.host) if camera else rtsp.State.OFFLINE
    lost = camera is None or _cache["fails"] >= RESCAN_AFTER
    if lost and time.monotonic() - _last_scan > RESCAN_SECONDS:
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
        _cache["at"] = float("-inf")
    return {"state": state, "saved": saved}


class Move(BaseModel):
    direction: Literal["up", "down", "left", "right"]


@app.post("/api/move")
def move(body: Move):
    """One movement step. The dashboard repeats it while a direction is held."""
    host = _host()
    try:
        if onvif.available(host):
            if onvif.move(host, body.direction):
                return {"accepted": True}
            raise HTTPException(502, "Camera refused the movement")
        # Older firmware without ONVIF: RTSP ptzCmd (accepted, but some units ignore it).
        if rtsp.move(host, body.direction, credentials.load()).status == 200:
            return {"accepted": True}
    except OSError:
        raise HTTPException(502, "Camera did not answer")
    raise HTTPException(502, "Camera refused the movement")


@app.post("/api/webrtc")
async def webrtc(request: Request):
    if not stream.available:
        raise HTTPException(503, "go2rtc is not installed")
    offer = (await request.body()).decode()
    if not offer.startswith("v=0"):
        raise HTTPException(400, "Expected an SDP offer")
    try:
        return PlainTextResponse(stream.answer(offer), media_type="application/sdp")
    except OSError:
        raise HTTPException(502, "Live video service did not answer")

if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
