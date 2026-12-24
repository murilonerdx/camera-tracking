"""MCP server: lets an AI assistant ask what the camera saw and steer it.

Runs over stdio. It reads the same SQLite database the dashboard writes, so the
dashboard (camtrack serve) must be running for new detections to appear.
"""
import time
from datetime import datetime

from mcp.server.mcpserver import MCPServer

from . import discovery, onvif
from .events import EventStore
from .watcher import CLIPS, DATA, THUMBS, load_settings

LABELS = ("person", "cat", "dog")
server = MCPServer("camera-tracking", instructions="Answers what the home camera saw (people, cats, dogs) and can move it. Times are local.")
_store: EventStore | None = None


def store() -> EventStore:
    global _store
    if _store is None:
        _store = EventStore(DATA / "events.db")
    return _store


def _when(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _describe(row: dict) -> dict:
    out = {
        "label": row["label"],
        "start": _when(row["start_ts"]),
        "end": _when(row["end_ts"]),
        "seconds": round(row["end_ts"] - row["start_ts"], 1),
        "minutes_ago": round((time.time() - row["end_ts"]) / 60, 1),
    }
    if row.get("clip") and (CLIPS / row["clip"]).exists():
        out["clip"] = str(CLIPS / row["clip"])
    if row.get("thumb") and (THUMBS / row["thumb"]).exists():
        out["snapshot"] = str(THUMBS / row["thumb"])
    return out


def _label(label: str | None) -> str | None:
    if label in (None, "", "any"):
        return None
    if label not in LABELS:
        raise ValueError(f"label must be one of {', '.join(LABELS)} or 'any'")
    return label


@server.tool()
def last_seen(label: str = "any") -> dict:
    """When something last appeared on the camera.

    label: "person", "cat", "dog" or "any".
    Returns start/end time (local ISO), duration, minutes ago, and paths to the
    clip and snapshot when they still exist.
    """
    row = store().last_seen(_label(label))
    if not row:
        return {"seen": False, "message": f"No {label if label != 'any' else 'activity'} recorded yet."}
    return {"seen": True, **_describe(row)}


@server.tool()
def counts(hours: float = 24) -> dict:
    """How many times each kind appeared in the last `hours` (0 = all time).

    One appearance is one person or pet from arrival until gone for a few seconds.
    """
    since = time.time() - hours * 3600 if hours > 0 else 0.0
    rows = store().counters(since)
    return {
        "period_hours": hours or "all",
        "counts": {r["label"]: r["total"] for r in rows},
        "last": {r["label"]: _when(r["last_ts"]) for r in rows},
    }


@server.tool()
def recent_activity(limit: int = 10, label: str = "any") -> list[dict]:
    """The most recent appearances, newest first (limit 1-100)."""
    rows = store().recent(max(1, min(limit, 100)), _label(label))
    return [_describe(r) for r in rows]


@server.tool()
def activity_between(start: str, end: str, label: str = "any") -> list[dict]:
    """Appearances between two local times, e.g. "2026-12-24T08:00" and "2026-12-24T12:00"."""
    lo = datetime.fromisoformat(start).timestamp()
    hi = datetime.fromisoformat(end).timestamp()
    rows = [r for r in store().recent(1000, _label(label)) if lo <= r["start_ts"] <= hi]
    return [_describe(r) for r in rows]


@server.tool()
def camera_status() -> dict:
    """Where the camera is on the network and the current dashboard settings."""
    camera = discovery.remembered()
    return {
        "host": camera.host if camera else None,
        "reachable": bool(camera and onvif.available(camera.host)),
        "settings": load_settings(),
        "dashboard": "http://127.0.0.1:8765",
    }


@server.tool()
def move_camera(direction: str, steps: int = 5) -> dict:
    """Pan or tilt the camera. direction: up, down, left or right. steps: 1-50 (each step is small)."""
    if direction not in onvif.VELOCITY:
        raise ValueError("direction must be up, down, left or right")
    camera = discovery.remembered()
    if not camera:
        return {"moved": 0, "message": "Camera not found yet. Run `camtrack discover`."}
    moved = sum(onvif.move(camera.host, direction) for _ in range(max(1, min(steps, 50))))
    return {"moved": moved, "direction": direction}


def main() -> None:
    server.run()
