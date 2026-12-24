# Camera Tracking

Local-first monitoring for a Yoosee-family Wi-Fi PTZ camera: automatic discovery,
command-line control, live web dashboard, person and pet tracking, short event
clips, and an MCP server so an AI assistant can answer questions about detections.

**Status:** discovery, setup guide, movement (ONVIF), live WebRTC video, person/cat/dog
detection on the GPU, follow mode, event clips and counters work. The MCP server is next.

## Run

Requires Windows, [uv](https://docs.astral.sh/uv/) and Node.js.

```powershell
npm --prefix web ci
npm --prefix web run build
uv run camtrack serve
```

Detection needs a YOLO model exported to ONNX at `data/models/yolo11s.onnx` (not committed).
Export it once in a throwaway environment, so the project does not carry PyTorch:

```powershell
uv run --no-project --python 3.11 --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match --with torch --with ultralytics --with onnx --with onnxslim python -c "from ultralytics import YOLO; YOLO('yolo11s.pt').export(format='onnx', imgsz=640, opset=17, simplify=True)"
```

Then move `yolo11s.onnx` into `data/models/`. Inference runs through ONNX Runtime with
DirectML, so any DirectX 12 GPU works (the small model; the nano one mistook dark hair for a cat in dim light); the first
start takes about a minute while the GPU session is prepared. YOLO11 weights are AGPL-3.0
licensed by Ultralytics; fine for personal use, check the licence before distributing.

Open http://127.0.0.1:8765. The dashboard finds the camera, explains how to enable
local access in the Yoosee app, and asks for the user name and password.

Command line:

```powershell
uv run camtrack discover
uv run camtrack status
uv run camtrack move left --steps 3
```

Run the tests with `uv run pytest`.

## How detection works

`camtrack.watcher` reads the go2rtc restream once. About five frames a second go to the
detector; every video packet is kept so clips are copied without re-encoding. A clip starts
with a few seconds of pre-roll when someone appears and ends when everyone has been gone for
four seconds. Each appearance (one tracked person or pet, from arrival to departure) is stored
in `data/events.db` with its clip and best thumbnail. With **Follow what moves** on, the
camera steps toward a pet first, otherwise the biggest person.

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
