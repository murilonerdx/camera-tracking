"""Local RTSP relay that adapts a standard client (ffmpeg) to Yoosee firmware.

ffmpeg answers a 401 with a full Digest header, which this firmware rejects with
400. The relay injects the username-only header into every request before the
camera can answer 401, so the camera replies 200 on the first attempt and no 401
ever occurs. It also forces the SETUP reply to interleaved TCP, which the firmware
otherwise omits. RTP and RTSP share one TCP connection, framed by a leading '$'.
"""
import asyncio
import re
import threading
from collections.abc import Callable

from . import credentials, rtsp

Target = Callable[[], tuple[str, int] | None]
_CONTENT_LENGTH = re.compile(rb"\r\ncontent-length:\s*(\d+)", re.I)
_BARE_TRANSPORT = re.compile(rb"(Transport:[^\r\n]*RTP/AVP)(?!/TCP)", re.I)


async def _frame(reader: asyncio.StreamReader) -> tuple[bytes, bytes]:
    """Read one RTSP message or one interleaved RTP frame. Returns (head, body)."""
    first = await reader.readexactly(1)
    if first == b"$":  # interleaved binary frame: 1 marker + 1 channel + 2 length
        header = await reader.readexactly(3)
        payload = await reader.readexactly(int.from_bytes(header[1:3], "big"))
        return first + header + payload, b""
    head = first
    while not head.endswith(b"\r\n\r\n"):
        head += await reader.readexactly(1)
    length = _CONTENT_LENGTH.search(head)
    body = await reader.readexactly(int(length[1])) if length else b""
    return head, body


def _inject_auth(head: bytes, header_line: bytes) -> bytes:
    if head.startswith(b"$") or b" RTSP/" not in head.split(b"\r\n", 1)[0]:
        return head
    without = re.sub(rb"\r\nAuthorization:[^\r\n]*", b"", head, flags=re.I)
    return without[:-4] + b"\r\n" + header_line + b"\r\n\r\n"


async def _pump(reader, writer, transform):
    try:
        while True:
            head, body = await _frame(reader)
            writer.write(transform(head) + body)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


class RtspProxy:
    def __init__(self, target: Target, port: int = 0):
        self._target = target
        self._wanted_port = port  # 0 picks a free port
        self._port: int | None = None
        self._ready = threading.Event()

    def start(self) -> None:
        threading.Thread(target=lambda: asyncio.run(self._serve()), daemon=True).start()
        self._ready.wait(5)

    def url(self, path: str = "onvif1") -> str | None:
        return f"rtsp://127.0.0.1:{self._port}/{path}" if self._port else None

    async def _serve(self) -> None:
        server = await asyncio.start_server(self._handle, "127.0.0.1", self._wanted_port)
        self._port = server.sockets[0].getsockname()[1]
        self._ready.set()
        async with server:
            await server.serve_forever()

    async def _handle(self, client_reader, client_writer):
        target = self._target()
        if target is None:
            client_writer.close()
            return
        try:
            cam_reader, cam_writer = await asyncio.open_connection(*target)
        except OSError:
            client_writer.close()
            return
        creds = credentials.load()
        user = creds.user if creds else "admin"
        auth_line = b'Authorization: Digest username="' + user.encode() + b'"' 
        await asyncio.gather(
            _pump(client_reader, cam_writer, lambda h: _inject_auth(h, auth_line)),
            _pump(cam_reader, client_writer, lambda h: _BARE_TRANSPORT.sub(rb"\1/TCP", h)),
        )
