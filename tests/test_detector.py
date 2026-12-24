import numpy as np

from camtrack.detector import SIZE, decode, letterbox
from camtrack.watcher import _Tracks


def _output(rows):
    out = np.zeros((1, 84, len(rows)), np.float32)
    for i, (cx, cy, w, h, cls, score) in enumerate(rows):
        out[0, :4, i] = (cx, cy, w, h)
        out[0, 4 + cls, i] = score
    return out


def test_decode_keeps_tracked_classes_and_maps_back_to_frame():
    # 1280x720 frame letterboxed into 640: scale 0.5, vertical padding 140.
    image = np.zeros((720, 1280, 3), np.uint8)
    canvas, scale, pad_x, pad_y = letterbox(image)
    assert canvas.shape == (SIZE, SIZE, 3) and (scale, pad_x, pad_y) == (0.5, 0, 140)
    rows = [(320, 320, 64, 128, 15, 0.9),   # cat in the centre
            (322, 321, 60, 120, 15, 0.8),   # duplicate box, removed by NMS
            (100, 300, 40, 40, 2, 0.95)]    # car, not tracked
    found = decode(_output(rows), scale, pad_x, pad_y, 1280, 720)
    assert [d.label for d in found] == ["cat"]
    cx, cy = found[0].center
    assert abs(cx - 0.5) < 0.01 and abs(cy - 0.5) < 0.01


def test_tracks_keep_ids_for_nearby_boxes():
    from camtrack.detector import Detection

    tracks = _Tracks()
    first = tracks.assign([Detection("cat", 0.9, (0.4, 0.4, 0.5, 0.5))], 0.0)
    moved = tracks.assign([Detection("cat", 0.9, (0.45, 0.4, 0.55, 0.5))], 0.2)
    other = tracks.assign([Detection("person", 0.9, (0.45, 0.4, 0.55, 0.5))], 0.4)
    assert first[0][0] == moved[0][0] != other[0][0]


def test_pet_inside_recent_person_is_dropped():
    from camtrack.detector import Detection
    from camtrack.watcher import _PersonMemory

    memory = _PersonMemory()
    person = Detection("person", 0.8, (0.1, 0.3, 0.5, 1.0))
    hair = Detection("cat", 0.7, (0.15, 0.4, 0.45, 0.8))
    real_cat = Detection("cat", 0.7, (0.7, 0.6, 0.9, 0.9))
    assert memory.filter([person], 0.0) == [person]
    assert memory.filter([hair, real_cat], 2.0) == [real_cat]
    assert memory.filter([hair], 20.0) == [hair]  # person long gone
