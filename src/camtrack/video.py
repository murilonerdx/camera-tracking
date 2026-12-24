"""One shared reader that turns the camera stream into JPEG frames.

The stream goes through a local RtspProxy, which adapts ffmpeg's requests to the
Yoosee firmware. Only viewers keep the decoder alive; everyone shares one frame.
"""
import io
import logging
import threading
import time

import av

from . import credentials, discovery
from .rtsp_proxy import RtspProxy

log = logging.getLogger(__name__)
IDLE_SECONDS = 10
RETRY_SECONDS = 3


def camera_target() -> tuple[str, int] | None:
    """Current camera address for the proxy, resolved fresh on each connection."""
    camera, creds = discovery.remembered(), credentials.load()
    from . import rtsp
    return (camera.host, rtsp.PORT) if camera and creds else None


class VideoReader:
    def __init__(self, proxy: RtspProxy | None = None, fps: float = 12,
                 options: dict | None = None):
        self._proxy = proxy or RtspProxy(camera_target)
        self._interval = 1 / fps
        self._ready = threading.Condition()
        self._jpeg: bytes | None = None
        self._sequence = 0
        self._last_viewer = 0.0
        self._thread: threading.Thread | None = None
        self._started = False
        self._options = {"rtsp_transport": "tcp", "stimeout": "10000000",
            "fflags": "nobuffer", "flags": "low_delay", "analyzeduration": "1000000"} if options is None else options

    def _ensure_proxy(self) -> None:
        if not self._started:
            self._proxy.start()
            self._started = True

    def next_frame(self, after: int = 0, timeout: float = 15) -> tuple[int, bytes] | None:
        with self._ready:
            self._last_viewer = time.monotonic()
            if self._thread is None:
                self._ensure_proxy()
                self._thread = threading.Thread(target=self._run, daemon=True)
                self._thread.start()
            if not self._ready.wait_for(lambda: self._sequence > after, timeout):
                return None
            return self._sequence, self._jpeg

    def _watched(self) -> bool:
        return time.monotonic() - self._last_viewer < IDLE_SECONDS

    def _run(self) -> None:
        while True:
            with self._ready:
                if not self._watched():
                    self._thread = None
                    return
            try:
                self._read()
            except Exception as error:
                log.warning("Video stream failed: %s", type(error).__name__)
            time.sleep(RETRY_SECONDS)

    def _read(self) -> None:
        url = self._proxy.url()
        if url is None:
            return
        with av.open(url, options=self._options, timeout=10) as container:
            due = 0.0
            for frame in container.decode(video=0):
                if not self._watched():
                    return
                if time.monotonic() < due:
                    continue
                due = time.monotonic() + self._interval
                buffer = io.BytesIO()
                frame.to_image().save(buffer, "JPEG", quality=80)
                with self._ready:
                    self._jpeg = buffer.getvalue()
                    self._sequence += 1
                    self._ready.notify_all()
