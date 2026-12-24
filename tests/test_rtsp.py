import pytest

from camtrack import rtsp
from camtrack.credentials import Credentials

CREDS = Credentials("admin", "secret")
CHALLENGE = 'Digest realm="HIipCamera",nonce="abc"'


def reply(status, extra=""):
    return rtsp.parse(f"RTSP/1.0 {status} X\r\nCSeq: 1\r\n{extra}\r\n")


def test_password_is_not_in_repr():
    assert "secret" not in repr(CREDS)


def test_digest_matches_rfc2617_without_qop():
    # HA1=md5(admin:HIipCamera:secret), HA2=md5(DESCRIBE:rtsp://h/x)
    import hashlib
    h = lambda s: hashlib.md5(s.encode()).hexdigest()
    expected = h(f"{h('admin:HIipCamera:secret')}:abc:{h('DESCRIBE:rtsp://h/x')}")
    assert f'response="{expected}"' in rtsp.digest("DESCRIBE", "rtsp://h/x", CHALLENGE, CREDS)


def test_parse_rejects_other_protocols():
    with pytest.raises(ValueError):
        rtsp.parse("HTTP/1.1 200 OK\r\n\r\n")


@pytest.mark.parametrize("statuses,creds,expected", [
    ([405], None, rtsp.State.LOCAL_ACCESS_DISABLED),
    ([401], None, rtsp.State.NEEDS_CREDENTIALS),
    ([401, 401], CREDS, rtsp.State.WRONG_CREDENTIALS),
    ([401, 200], CREDS, rtsp.State.READY),
    ([400], CREDS, rtsp.State.UNKNOWN),
])
def test_check(monkeypatch, statuses, creds, expected):
    queue = [reply(s, f"WWW-Authenticate: {CHALLENGE}\r\n") for s in statuses]
    monkeypatch.setattr(rtsp, "request", lambda *a, **k: queue.pop(0))
    assert rtsp.check("h", creds) is expected
    assert not queue


def test_offline(monkeypatch):
    def fail(*a, **k):
        raise OSError
    monkeypatch.setattr(rtsp, "request", fail)
    assert rtsp.check("h", None) is rtsp.State.OFFLINE


def test_down_uses_firmware_spelling(monkeypatch):
    sent = []
    monkeypatch.setattr(rtsp, "request", lambda h, m, headers: sent.append((m, headers)) or reply(200))
    rtsp.move("h", "down", None)
    assert sent == [("SET_PARAMETER", {"Content-type": "ptzCmd: DWON"})]
