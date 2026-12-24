import time

import pytest

pytest.importorskip("mcp")

from camtrack import mcp_server
from camtrack.events import Appearance, EventStore


@pytest.fixture
def store(tmp_path, monkeypatch):
    db = EventStore(tmp_path / "events.db")
    monkeypatch.setattr(mcp_server, "_store", db)
    yield db
    db.close()


def test_last_seen_and_counts(store):
    now = time.time()
    store.add(Appearance("cat", 1, now - 600, now - 590), None, None)
    store.add(Appearance("person", 2, now - 60, now - 30), None, None)
    cat = mcp_server.last_seen("cat")
    assert cat["seen"] and cat["label"] == "cat" and 9 < cat["minutes_ago"] < 11
    assert mcp_server.last_seen("any")["label"] == "person"
    assert mcp_server.counts(1)["counts"] == {"cat": 1, "person": 1}
    assert [r["label"] for r in mcp_server.recent_activity(5)] == ["person", "cat"]


def test_nothing_seen_and_bad_label(store):
    assert mcp_server.last_seen("dog")["seen"] is False
    with pytest.raises(ValueError):
        mcp_server.last_seen("horse")
