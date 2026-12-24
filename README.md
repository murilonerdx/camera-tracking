# Camera Tracking

Local-first monitoring for a Yoosee-family Wi-Fi PTZ camera: automatic discovery,
command-line control, live web dashboard, person and pet tracking, short event
clips, and an MCP server so an AI assistant can answer questions about detections.

**Status:** discovery, setup guide, movement commands and dashboard are written. Live video
works through a local proxy that adapts to the firmware. Detection, following, clips, counters
and the MCP server are not started.

## Run

Requires Windows, [uv](https://docs.astral.sh/uv/) and Node.js.

```powershell
npm --prefix web ci
npm --prefix web run build
uv run camtrack serve
```

Open http://127.0.0.1:8765. The dashboard finds the camera, explains how to enable
local access in the Yoosee app, and asks for the user name and password.

Command line:

```powershell
uv run camtrack discover
uv run camtrack status
uv run camtrack move left --steps 3
```

Run the tests with `uv run pytest`.

## Documentation


- [Proposed design](docs/superpowers/specs/2026-12-24-camera-tracking-design.md)
- [Camera protocol notes](docs/research/camera-protocol.md)

## Credentials

Secrets are read from Windows user environment variables, never from project files.

| Variable | Meaning |
|---|---|
| `CAMERA_USER` | RTSP user, normally `admin` |
| `CAMERA_PASSWORD` | Password set under "NVR connection" in the Yoosee app |

The dashboard saves both after the camera accepts them. To set the password from
PowerShell instead, without echoing it:

```powershell
[Environment]::SetEnvironmentVariable('CAMERA_PASSWORD',[Net.NetworkCredential]::new('',(Read-Host 'NVR password' -AsSecureString)).Password,'User')
```

Environment variables are stored as plain text in the Windows user profile. Use a
password that is not used anywhere else.
