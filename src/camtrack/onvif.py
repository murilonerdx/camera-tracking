"""Pan and tilt through ONVIF on port 5000.

This firmware ignores RTSP ptzCmd. ONVIF ContinuousMove works but moves one small
fixed step per request and never answers Stop, so callers repeat the move quickly
while a direction is held. The tilt axis is inverted on this camera.
"""
import re
import socket
import threading

PORT = 5000
DEFAULT_TOKEN = "IPCProfilesToken0"
# Velocity per direction, with the tilt axis inverted as observed on this camera.
VELOCITY = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}

_ENVELOPE = ('<?xml version="1.0" encoding="UTF-8"?><s:Envelope '
             'xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body>{}</s:Body></s:Envelope>')
_tokens: dict[str, str] = {}
_lock = threading.Lock()


def _post(host: str, path: str, action: str, body: str, timeout: float, wait_reply: bool) -> str:
    envelope = _ENVELOPE.format(body).encode()
    head = (f"POST {path} HTTP/1.1\r\nHost: {host}:{PORT}\r\n"
            f'Content-Type: application/soap+xml; charset=utf-8; action="{action}"\r\n'
            f"Content-Length: {len(envelope)}\r\nConnection: close\r\n\r\n").encode()
    with socket.create_connection((host, PORT), timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(head + envelope)
        if not wait_reply:
            return ""
        data = b""
        try:
            while chunk := sock.recv(8192):
                data += chunk
        except OSError:
            pass
    return data.decode("utf-8", "replace")


def available(host: str) -> bool:
    try:
        with socket.create_connection((host, PORT), 1.5):
            return True
    except OSError:
        return False


def profile_token(host: str) -> str:
    with _lock:
        if host not in _tokens:
            try:
                reply = _post(host, "/onvif/media_service",
                              "http://www.onvif.org/ver10/media/wsdl/GetProfiles",
                              '<GetProfiles xmlns="http://www.onvif.org/ver10/media/wsdl"/>', 4, True)
                match = re.search(r'<[^>]*Profiles[^>]*token="([^"]+)"', reply)
                _tokens[host] = match[1] if match else DEFAULT_TOKEN
            except OSError:
                return DEFAULT_TOKEN
        return _tokens[host]


def move(host: str, direction: str) -> bool:
    """Send one movement step. Returns True when the camera accepted it."""
    x, y = VELOCITY[direction]
    body = ('<tptz:ContinuousMove xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl" '
            'xmlns:tt="http://www.onvif.org/ver10/schema">'
            f"<tptz:ProfileToken>{profile_token(host)}</tptz:ProfileToken>"
            f'<tptz:Velocity><tt:PanTilt x="{x}" y="{y}"/></tptz:Velocity></tptz:ContinuousMove>')
    reply = _post(host, "/onvif/ptz_service", "http://www.onvif.org/ver20/ptz/wsdl/ContinuousMove",
                  body, 3, True)
    return reply.startswith("HTTP/1.1 200")
