"""One shared reader that turns the camera stream into JPEG frames."""
import io
import logging
import threading
import time
from urllib.parse import quote

import av

from . import rtsp
from .credentials import Credentials

log = logging.getLogger(__name__)
IDLE_SECONDS = 10
RETRY_SECONDS = 3


def stream_url(host: str, creds: Credentials) -> str:
    login = f"{quote(creds.user, safe='')}:{quote(creds.password, safe='')}"
    return f"rtsp://{login}@{host}:{rtsp.PORT}/onvif1"


class VideoReader:
    """Decode only while someone is watching; every viewer shares the latest frame."""

    def __init__(self, source, options=None, fps: float = 12):
        self._source = source  # callable, so new credentials or IPs apply on reconnect
        self._options = {"rtsp_transport": "udp"} if options is None else options
        self._interval = 1 / fps
        self._ready = threading.Condition()
        self._jpeg: bytes | None = None
        self._sequence = 0
        self._last_viewer = 0.0
        self._thread: threading.Thread | None = None

    def next_frame(self, after: int = 0, timeout: float = 15) -> tuple[int, bytes] | None:
        with self._ready:
            self._last_viewer = time.monotonic()
            if self._thread is None:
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
            except Exception as error:  # the message may contain the URL with the password
                log.warning("Video stream failed: %s", type(error).__name__)
            time.sleep(RETRY_SECONDS)

    def _read(self) -> None:
        url = self._source()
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
