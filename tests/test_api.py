import pytest
from fastapi.testclient import TestClient

from camtrack import api, credentials, discovery, rtsp


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(discovery, "remembered", lambda: discovery.Camera("10.0.0.9"))
    monkeypatch.setattr(credentials, "load", lambda: None)
    monkeypatch.setattr(api, "_scan", lambda: None)
    return TestClient(api.app, base_url="http://127.0.0.1")


@pytest.mark.parametrize("state,saved", [("ready", True), ("wrong_credentials", False), ("offline", False)])
def test_saves_only_accepted_password(client, monkeypatch, state, saved):
    stored = []
    monkeypatch.setattr(rtsp, "check", lambda host, creds: rtsp.State(state))
    monkeypatch.setattr(credentials, "save", lambda *a: stored.append(a))
    reply = client.put("/api/credentials", json={"user": "admin", "password": "p"})
    assert reply.json() == {"state": state, "saved": saved}
    assert bool(stored) is saved
    assert '"p"' not in reply.text


def test_validation_error_does_not_echo_password(client):
    reply = client.put("/api/credentials", json={"user": "bad user", "password": "hunter2"})
    assert reply.status_code == 422
    assert "hunter2" not in reply.text


def test_other_sites_are_rejected(client):
    assert client.post("/api/move", json={"direction": "up"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/status", headers={"Host": "evil.example"}).status_code == 400


def test_webrtc_rejects_non_sdp(client):
    assert client.post("/api/webrtc", content="hello").status_code in (400, 503)


def test_refused_move_is_an_error(client, monkeypatch):
    monkeypatch.setattr(rtsp, "move", lambda *a: rtsp.Response(400))
    assert client.post("/api/move", json={"direction": "up"}).status_code == 502
