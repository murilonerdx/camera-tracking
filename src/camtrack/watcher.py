"""Watch the go2rtc restream: detect, follow, record clips and log appearances.

One background thread demuxes the restream once. Every video packet is kept for
clips (copied, not re-encoded); a few frames per second go to the detector.
A clip covers one burst of activity: it starts with a few seconds of pre-roll
when something appears and ends when everything has been gone for a while.
"""
import logging
import threading
import time
from collections import deque
from dataclasses import asdict
from pathlib import Path

from . import discovery, onvif
from .detector import Detection, Detector
from .events import AppearanceTracker, EventStore, Track
from .follow import Follower
from .stream import RESTREAM

log = logging.getLogger(__name__)
DATA = Path(__file__).resolve().parents[2] / "data"
CLIPS = DATA / "clips"
THUMBS = DATA / "thumbs"
DETECT_EVERY = 0.2      # seconds between detector runs (~5 per second)
MAX_CLIP = 120          # seconds; longer activity is split into several clips
SETTINGS = DATA / "settings.json"
DEFAULTS = {"record": True, "follow": False, "max_gb": 5.0}


def load_settings() -> dict:
    import json

    try:
        return {**DEFAULTS, **json.loads(SETTINGS.read_text())}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_settings(settings: dict) -> None:
    import json

    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(settings))


def clips_size() -> int:
    return sum(f.stat().st_size for f in CLIPS.glob("*.mp4"))


class _Tracks:
    """Give detections stable ids by matching each to the nearest previous box."""

    def __init__(self, reach: float = 0.25, forget: float = 2.0):
        self._reach, self._forget = reach, forget
        self._live: dict[int, tuple[str, float, float, float]] = {}  # id -> label, cx, cy, seen
        self._next = 1

    def assign(self, detections: list[Detection], now: float) -> list[tuple[int, Detection]]:
        self._live = {k: v for k, v in self._live.items() if now - v[3] < self._forget}
        taken: set[int] = set()
        out = []
        for det in sorted(detections, key=lambda d: -d.score):
            cx, cy = det.center
            best, best_d = None, self._reach
            for track_id, (label, tx, ty, _) in self._live.items():
                dist = ((cx - tx) ** 2 + (cy - ty) ** 2) ** 0.5
                if label == det.label and track_id not in taken and dist < best_d:
                    best, best_d = track_id, dist
            if best is None:
                best, self._next = self._next, self._next + 1
            taken.add(best)
            self._live[best] = (det.label, cx, cy, now)
            out.append((best, det))
        return out


def _overlap(a, b) -> float:
    """Share of box a covered by box b."""
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area = (a[2] - a[0]) * (a[3] - a[1])
    return inter / area if area > 0 else 0.0


class _PersonMemory:
    """Drop pet detections that sit where a person was seen moments ago.

    In dim light the model often calls the back of a dark-haired head a cat.
    A real pet seldom stays inside the outline of a person who was just there.
    """

    def __init__(self, keep: float = 8.0, cover: float = 0.5):
        self._keep, self._cover = keep, cover
        self._boxes: list[tuple[float, tuple]] = []

    def filter(self, detections: list[Detection], now: float) -> list[Detection]:
        self._boxes = [(t, b) for t, b in self._boxes if now - t < self._keep]
        people = [d for d in detections if d.label == "person"]
        for person in people:
            x1, y1, x2, y2 = person.box
            pad = 0.1 * (x2 - x1)  # heads poke out of the box a little
            self._boxes.append((now, (x1 - pad, y1 - pad, x2 + pad, y2 + pad)))
        return [d for d in detections if d.label == "person"
                or all(_overlap(d.box, box) < self._cover for _, box in self._boxes)]


class _Clip:
    def __init__(self, template, path: Path, packets):
        import av

        self.path = path
        self.started = time.time()
        self._out = av.open(str(path), "w", options={"movflags": "frag_keyframe+empty_moov+default_base_moof"})  # playable while still recording
        self._stream = self._out.add_stream_from_template(template)
        self._first = None
        for packet in packets:
            self.write(packet)

    def write(self, packet) -> None:
        """Mux a copy of the packet's timing; the packet itself stays usable."""
        if packet.dts is None:
            return
        if self._first is None:
            self._first = packet.dts
        dts, pts, stream = packet.dts, packet.pts, packet.stream
        packet.dts = dts - self._first
        packet.pts = packet.dts if pts is None else pts - self._first
        packet.stream = self._stream
        try:
            self._out.mux_one(packet)
        except Exception:  # a bad timestamp must not end the recording
            pass
        finally:
            packet.dts, packet.pts, packet.stream = dts, pts, stream

    def close(self) -> None:
        try:
            self._out.close()
        except Exception:
            log.exception("closing clip %s", self.path)


class Watcher:
    def __init__(self, store: EventStore):
        self.store = store
        settings = load_settings()
        self.follow: bool = settings["follow"]
        self.record: bool = settings["record"]
        self.max_gb: float = settings["max_gb"]
        self.running = False
        self.error: str | None = None
        self.detections: list[dict] = []
        self.updated = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._follower = Follower(dead_zone=0.15, settle=0.4, cooldown=0.15)
        self._mover = threading.Semaphore(2)

    def start(self) -> None:
        CLIPS.mkdir(parents=True, exist_ok=True)
        THUMBS.mkdir(parents=True, exist_ok=True)
        self._thread = threading.Thread(target=self._run, name="watcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        try:
            detector = Detector()
        except Exception as error:
            self.error = f"Detector unavailable: {error}"
            log.error(self.error)
            return
        while not self._stop.is_set():
            try:
                self._watch(detector)
            except Exception as error:
                self.error = str(error)
                log.warning("watcher restarting: %s", error)
            self.running = False
            self._stop.wait(3)

    def _watch(self, detector: Detector) -> None:
        import av

        container = av.open(RESTREAM, options={"rtsp_transport": "tcp", "stimeout": "5000000"},
                            timeout=10)
        video = container.streams.video[0]
        self.running, self.error = True, None
        appearances = AppearanceTracker()
        tracks = _Tracks()
        people = _PersonMemory()
        gop: deque = deque()
        clip: _Clip | None = None
        clip_name: str | None = None
        thumbs: dict[tuple[str, int], tuple[float, str]] = {}
        last_detect = 0.0
        try:
            for packet in container.demux(video):
                if self._stop.is_set():
                    break
                if packet.dts is None:
                    continue
                try:
                    frames = packet.decode()
                except av.error.FFmpegError:
                    frames = []  # data before the first keyframe, or a damaged packet
                if packet.is_keyframe:
                    gop.clear()
                gop.append(packet)
                if clip:
                    clip.write(packet)
                now = time.time()
                if not frames or now - last_detect < DETECT_EVERY:
                    continue
                last_detect = now
                frame = frames[-1]
                image = frame.to_ndarray(format="rgb24")
                found = tracks.assign(people.filter(detector(image), now), now)
                self.detections = [{"id": i, **asdict(d)} for i, d in found]
                self.updated = now
                active = [Track(d.label, i, *d.center) for i, d in found]

                if found and clip is None and self.record:
                    stamp = time.strftime("%Y%m%d-%H%M%S")
                    clip_name = f"{stamp}.mp4"
                    clip = _Clip(video, CLIPS / clip_name, list(gop))
                for track_id, det in found:
                    key = (det.label, track_id)
                    if det.score > thumbs.get(key, (0, ""))[0]:
                        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{det.label}-{track_id}.jpg"
                        frame.to_image().save(THUMBS / name, quality=80)
                        old = thumbs.get(key)
                        thumbs[key] = (det.score, name)
                        if old:
                            (THUMBS / old[1]).unlink(missing_ok=True)

                for done in appearances.update(active, now):
                    thumb = thumbs.pop((done.label, done.track_id), (0, None))[1]
                    self.store.add(done, clip_name, thumb)

                if self.follow and found:
                    self._chase(found, now)
                else:
                    self._follower.reset()

                idle = not appearances._open
                if clip and (idle or not self.record or now - clip.started > MAX_CLIP):
                    clip.close()
                    clip = None
                    self.prune()
                if clip is None:
                    clip_name = None
        finally:
            if clip:
                clip.close()
            for done in appearances.flush(time.time()):
                thumb = thumbs.pop((done.label, done.track_id), (0, None))[1]
                self.store.add(done, clip_name, thumb)
            container.close()

    def settings(self) -> dict:
        return {"record": self.record, "follow": self.follow, "max_gb": self.max_gb,
                "used_gb": round(clips_size() / 1e9, 2)}

    def update(self, record: bool | None = None, follow: bool | None = None,
               max_gb: float | None = None) -> dict:
        if record is not None:
            self.record = record
        if follow is not None:
            self.follow = follow
        if max_gb is not None:
            self.max_gb = max_gb
        save_settings({"record": self.record, "follow": self.follow, "max_gb": self.max_gb})
        self.prune()
        return self.settings()

    def prune(self) -> None:
        """Delete the oldest clips until they fit in the storage limit."""
        files = sorted(CLIPS.glob("*.mp4"), key=lambda f: f.stat().st_mtime)
        total = sum(f.stat().st_size for f in files)
        limit = self.max_gb * 1e9
        for old in files:
            if total <= limit:
                break
            total -= old.stat().st_size
            try:
                old.unlink()
            except OSError:  # still being written or open in the player
                continue
            self.store.forget_clip(old.name)

    def _chase(self, found: list[tuple[int, Detection]], now: float) -> None:
        # Prefer a pet, then the biggest person.
        def rank(item):
            det = item[1]
            x1, y1, x2, y2 = det.box
            return (det.label != "person", (x2 - x1) * (y2 - y1))

        target = max(found, key=rank)[1]
        direction = self._follower.update(*target.center, now)
        camera = discovery.remembered()
        if direction and camera and self._mover.acquire(blocking=False):
            def step():
                try:
                    for _ in range(3):
                        onvif.move(camera.host, direction)
                except OSError:
                    pass
                finally:
                    self._mover.release()
            threading.Thread(target=step, daemon=True).start()
