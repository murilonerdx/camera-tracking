from camtrack.events import Appearance, AppearanceTracker, EventStore, Track


def test_appearance_spans_until_gap():
    t = AppearanceTracker(gap=4.0, minimum=0.5)
    assert t.update([Track("cat", 1, 0.5, 0.5)], 0.0) == []
    assert t.update([Track("cat", 1, 0.5, 0.5)], 2.0) == []     # still present
    done = t.update([], 7.0)                                    # gone past the gap
    assert len(done) == 1 and done[0].label == "cat"
    assert done[0].start == 0.0 and done[0].end == 2.0


def test_flicker_is_dropped():
    t = AppearanceTracker(gap=1.0, minimum=1.0)
    t.update([Track("person", 9, 0.5, 0.5)], 0.0)
    assert t.update([], 2.0) == []                              # lasted under the minimum


def test_two_objects_counted_separately():
    t = AppearanceTracker(gap=1.0, minimum=0.0)
    t.update([Track("cat", 1, 0, 0), Track("person", 2, 0, 0)], 0.0)
    done = t.update([], 2.0)
    assert {a.label for a in done} == {"cat", "person"}


def test_store_counts_and_last_seen(tmp_path):
    store = EventStore(tmp_path / "e.db")
    store.add(Appearance("cat", 1, 0.0, 5.0), "a.mp4", "a.jpg")
    store.add(Appearance("cat", 2, 10.0, 12.0), None, None)
    store.add(Appearance("person", 3, 6.0, 8.0), None, None)
    counters = {c["label"]: c["total"] for c in store.counters()}
    assert counters == {"cat": 2, "person": 1}
    assert store.last_seen("cat")["end_ts"] == 12.0
    assert store.last_seen()["end_ts"] == 12.0
    assert len(store.recent(limit=2)) == 2
    store.close()
