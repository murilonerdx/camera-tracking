from camtrack import onvif


def test_tilt_is_inverted_for_this_camera():
    # Observed: y=-1 points the lens up, so "up" must send a negative tilt.
    assert onvif.VELOCITY["up"] == (0, -1)
    assert onvif.VELOCITY["down"] == (0, 1)
    assert onvif.VELOCITY["left"] == (-1, 0)


def test_move_reports_camera_acceptance(monkeypatch):
    bodies = []
    monkeypatch.setattr(onvif, "profile_token", lambda host: "T0")
    monkeypatch.setattr(onvif, "_post", lambda h, p, a, body, t, w: bodies.append(body) or "HTTP/1.1 200 OK")
    assert onvif.move("h", "right") is True
    assert 'x="1" y="0"' in bodies[0] and "<tptz:ProfileToken>T0<" in bodies[0]
