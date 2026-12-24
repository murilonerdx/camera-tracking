"""Group detections into appearances and store clips, thumbnails and counts.

An appearance is one tracked object from when it is first confirmed until it has
been gone for a short gap. Counters count appearances, not frames.
"""
import sqlite3
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

GAP_SECONDS = 4.0        # absence before an appearance is considered over
MIN_SECONDS = 1.0        # ignore flickers shorter than this


@dataclass
class Track:
    label: str
    track_id: int
    cx: float
    cy: float


@dataclass
class Open:
    label: str
    track_id: int
    start: float
    last_seen: float


@dataclass
class Appearance:
    label: str
    track_id: int
    start: float
    end: float


class AppearanceTracker:
    """Pure grouping logic: feed detections per frame, get finished appearances."""

    def __init__(self, gap: float = GAP_SECONDS, minimum: float = MIN_SECONDS):
        self._gap = gap
        self._minimum = minimum
        self._open: dict[tuple[str, int], Open] = {}

    def update(self, tracks: Iterable[Track], now: float) -> list[Appearance]:
        for track in tracks:
            key = (track.label, track.track_id)
            if key in self._open:
                self._open[key].last_seen = now
            else:
                self._open[key] = Open(track.label, track.track_id, now, now)
        return self._close(now)

    def _close(self, now: float) -> list[Appearance]:
        done = []
        for key, item in list(self._open.items()):
            if now - item.last_seen >= self._gap:
                del self._open[key]
                if item.last_seen - item.start >= self._minimum:
                    done.append(Appearance(item.label, item.track_id, item.start, item.last_seen))
        return done

    def flush(self, now: float) -> list[Appearance]:
        """End every open appearance, e.g. on shutdown."""
        done = [Appearance(o.label, o.track_id, o.start, o.last_seen)
                for o in self._open.values() if o.last_seen - o.start >= self._minimum]
        self._open.clear()
        return done


SCHEMA = """
CREATE TABLE IF NOT EXISTS appearances (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    track_id INTEGER NOT NULL,
    start_ts REAL NOT NULL,
    end_ts REAL NOT NULL,
    clip TEXT,
    thumb TEXT
);
CREATE INDEX IF NOT EXISTS appearances_label_start ON appearances (label, start_ts);
"""


class EventStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    def add(self, appearance: Appearance, clip: str | None, thumb: str | None) -> int:
        cursor = self._db.execute(
            "INSERT INTO appearances (label, track_id, start_ts, end_ts, clip, thumb) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (appearance.label, appearance.track_id, appearance.start, appearance.end, clip, thumb),
        )
        self._db.commit()
        return cursor.lastrowid

    def recent(self, limit: int = 50, label: str | None = None) -> list[dict]:
        where = "WHERE label = ?" if label else ""
        args = ([label] if label else []) + [limit]
        rows = self._db.execute(
            f"SELECT * FROM appearances {where} ORDER BY start_ts DESC LIMIT ?", args
        ).fetchall()
        return [dict(row) for row in rows]

    def counters(self, since: float = 0.0) -> list[dict]:
        rows = self._db.execute(
            "SELECT label, COUNT(*) AS total, MAX(end_ts) AS last_ts "
            "FROM appearances WHERE start_ts >= ? GROUP BY label ORDER BY total DESC",
            (since,),
        ).fetchall()
        return [dict(row) for row in rows]

    def last_seen(self, label: str | None = None) -> dict | None:
        where = "WHERE label = ?" if label else ""
        args = [label] if label else []
        row = self._db.execute(
            f"SELECT * FROM appearances {where} ORDER BY end_ts DESC LIMIT 1", args
        ).fetchone()
        return dict(row) if row else None

    def forget_clip(self, clip: str) -> None:
        self._db.execute("UPDATE appearances SET clip = NULL WHERE clip = ?", (clip,))
        self._db.commit()

    def close(self) -> None:
        self._db.close()
