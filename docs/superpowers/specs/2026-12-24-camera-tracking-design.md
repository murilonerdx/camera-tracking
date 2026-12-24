# Camera tracking design

**Status:** steps 1 and 2 in progress. Depends on the camera exposing local
RTSP video and at least one working local PTZ method.

## Architecture

One Python service owns the camera; every other piece talks to it.

| Unit | Responsibility |
|---|---|
| `discovery` | Find the camera on the LAN by RTSP fingerprint, remember its MAC, follow IP changes |
| `camera` | RTSP video and PTZ behind one interface, with an adapter per PTZ method |
| `detection` | YOLO on the local GPU: person, cat, dog and other animals, with object tracking |
| `follow` | Move the camera toward the target with dead zone, delay and cooldown |
| `events` | Group detections into appearances; save clip, thumbnail and times |
| `api` | FastAPI: live video, PTZ, events, counters |
| `web` | React, Vite and Tailwind dashboard |
| `cli` | `discover`, `status`, `move`, `serve` |
| `mcp` | Query detections and control the camera from an AI assistant |

## Behaviour

- A setup screen guides the owner through finding the camera, enabling NVR connection in
  the Yoosee app, and entering the user name and password. Credentials are tested first.
- An appearance starts when a tracked object is confirmed over several frames and ends
  after it has been absent for a few seconds. Counters count appearances, not frames.
- Clips include a few seconds before and after the appearance.
- While the camera moves, detections do not start new appearances.
- Storage: SQLite plus files under `data/`, with a size cap that removes oldest clips first.
- Manual control always overrides automatic following.

## Privacy and security

- The dashboard binds to this computer by default. Remote access is a separate, later
  decision and must require login.
- Video and detections stay on this computer; no cloud processing.
- Credentials come from Windows user environment variables and are never logged.

## Limits

The detector knows "person" and "cat", not who the person is. Recognising individuals
is out of scope for this version.

## Order of work

1. Discovery and CLI control
2. Live dashboard
3. Detection, following, clips and counters
4. MCP server and Claude Code skills

## Testing

Unit tests for discovery parsing, follow logic and appearance counting; a fake RTSP
source for integration; a final check of each step on the real camera.
