from camtrack import discovery
from camtrack.discovery import Camera


def test_follows_known_mac_to_new_ip(monkeypatch, tmp_path):
    monkeypatch.setattr(discovery, "STATE_FILE", tmp_path / "camera.json")
    discovery.remember(Camera("10.0.0.5", "aa:aa"))
    monkeypatch.setattr(discovery.rtsp, "is_camera", lambda host: False)
    monkeypatch.setattr(discovery, "scan", lambda: [Camera("10.0.0.7", "bb:bb"), Camera("10.0.0.9", "aa:aa")])
    assert discovery.find().host == "10.0.0.9"
    assert discovery.remembered().host == "10.0.0.9"


def test_uses_remembered_address_without_scanning(monkeypatch, tmp_path):
    monkeypatch.setattr(discovery, "STATE_FILE", tmp_path / "camera.json")
    discovery.remember(Camera("10.0.0.5", "aa:aa"))
    monkeypatch.setattr(discovery.rtsp, "is_camera", lambda host: True)
    monkeypatch.setattr(discovery, "scan", lambda: 1 / 0)
    assert discovery.find().host == "10.0.0.5"
