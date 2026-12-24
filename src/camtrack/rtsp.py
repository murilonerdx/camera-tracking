"""Minimal RTSP client covering what Yoosee firmware needs beyond plain video."""
import hashlib
import re
import socket
from dataclasses import dataclass, field
from enum import Enum

from .credentials import Credentials

PORT = 554
FIRMWARE_MARKERS = ("USER_CMD_SET", "HIipCamera")


class State(str, Enum):
    OFFLINE = "offline"
    LOCAL_ACCESS_DISABLED = "local_access_disabled"
    NEEDS_CREDENTIALS = "needs_credentials"
    WRONG_CREDENTIALS = "wrong_credentials"
    READY = "ready"
    UNKNOWN = "unknown"


@dataclass
class Response:
    status: int
    headers: dict[str, str] = field(default_factory=dict)
    raw: str = ""


def parse(raw: str) -> Response:
    lines = raw.split("\r\n\r\n", 1)[0].split("\r\n")
    match = re.match(r"RTSP/1\.\d (\d{3})", lines[0])
    if not match:
        raise ValueError("Not an RTSP response")
    headers = {}
    for line in lines[1:]:
        name, sep, value = line.partition(":")
        if sep:
            headers[name.strip().lower()] = value.strip()
    return Response(int(match[1]), headers, raw)


def request(host: str, method: str, headers: dict[str, str] | None = None,
            path: str = "onvif1", timeout: float = 3) -> Response:
    lines = [f"{method} {uri(host, path)} RTSP/1.0", "CSeq: 1"]
    lines += [f"{k}: {v}" for k, v in (headers or {}).items()]
    with socket.create_connection((host, PORT), timeout) as sock:
        sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
    return parse(data.decode("latin1"))


def uri(host: str, path: str = "onvif1") -> str:
    return f"rtsp://{host}:{PORT}/{path}"


def digest(method: str, target: str, challenge: str, creds: Credentials) -> str:
    fields = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
    realm, nonce = fields.get("realm", ""), fields.get("nonce", "")

    def md5(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    ha1 = md5(f"{creds.user}:{realm}:{creds.password}")
    answer = md5(f"{ha1}:{nonce}:{md5(f'{method}:{target}')}")
    return (f'Digest username="{creds.user}", realm="{realm}", nonce="{nonce}", '
            f'uri="{target}", response="{answer}"')


def authenticated(host: str, method: str, creds: Credentials | None,
                  headers: dict[str, str] | None = None) -> Response:
    """Send a request, answering a 401 on a new connection as this firmware requires."""
    headers = headers or {}
    first = request(host, method, headers)
    if first.status != 401 or creds is None:
        return first
    auth = digest(method, uri(host), first.headers.get("www-authenticate", ""), creds)
    return request(host, method, {**headers, "Authorization": auth})


def is_camera(host: str, timeout: float = 3) -> bool:
    try:
        raw = request(host, "DESCRIBE", {"Accept": "application/sdp"}, timeout=timeout).raw
    except (OSError, ValueError):
        return False
    return any(marker in raw for marker in FIRMWARE_MARKERS)


def check(host: str, creds: Credentials | None) -> State:
    try:
        response = authenticated(host, "DESCRIBE", creds, {"Accept": "application/sdp"})
    except (OSError, ValueError):
        return State.OFFLINE
    if response.status == 401:
        return State.WRONG_CREDENTIALS if creds else State.NEEDS_CREDENTIALS
    return {200: State.READY, 405: State.LOCAL_ACCESS_DISABLED}.get(response.status, State.UNKNOWN)


# "DWON" is a typo in the firmware itself and must be sent as is.
PTZ_COMMANDS = {"up": "UP", "down": "DWON", "left": "LEFT", "right": "RIGHT"}


def move(host: str, direction: str, creds: Credentials | None) -> Response:
    """Ask for one movement step. A 200 does not prove that the camera moved."""
    command = PTZ_COMMANDS[direction]
    return authenticated(host, "SET_PARAMETER", creds, {"Content-type": f"ptzCmd: {command}"})
