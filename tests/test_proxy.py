import asyncio

import pytest

from camtrack import credentials
from camtrack.rtsp_proxy import _frame, _inject_auth, _BARE_TRANSPORT


class Reader:
    def __init__(self, data): self.data = data
    async def readexactly(self, n):
        if len(self.data) < n:
            raise asyncio.IncompleteReadError(self.data, n)
        head, self.data = self.data[:n], self.data[n:]
        return head


def read(data):
    return asyncio.run(_frame(Reader(data)))


def test_rtsp_message_splits_head_and_body():
    head, body = read(b"DESCRIBE rtsp://x RTSP/1.0\r\nContent-Length: 3\r\n\r\nabc")
    assert head.endswith(b"\r\n\r\n") and body == b"abc"


def test_interleaved_frame_is_read_whole():
    head, body = read(b"$\x00\x00\x04wxyz")
    assert head == b"$\x00\x00\x04wxyz" and body == b""


def test_inject_replaces_any_authorization():
    out = _inject_auth(b'DESCRIBE x RTSP/1.0\r\nAuthorization: Digest big\r\n\r\n', b'Authorization: Digest username="admin"')
    assert out == b'DESCRIBE x RTSP/1.0\r\nAuthorization: Digest username="admin"\r\n\r\n'


def test_inject_leaves_interleaved_data_alone():
    assert _inject_auth(b"$\x00\x00\x01z", b"x") == b"$\x00\x00\x01z"


def test_bare_transport_is_forced_to_tcp():
    assert _BARE_TRANSPORT.sub(rb"\1/TCP", b"Transport: RTP/AVP;unicast") == b"Transport: RTP/AVP/TCP;unicast"
    already = b"Transport: RTP/AVP/TCP;unicast"
    assert _BARE_TRANSPORT.sub(rb"\1/TCP", already) == already
