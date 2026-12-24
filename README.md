# Camera Tracking

Local-first monitoring for a cheap Yoosee-family Wi-Fi PTZ camera. It finds the camera on
your network, shows live video in the browser with well under a second of delay, moves the
camera, spots people, cats and dogs on your GPU, can follow them, records short clips, counts
every appearance, and exposes it all to AI assistants through an MCP server ("when did the
cat last show up?").

Nothing leaves your computer: no cloud, no account, and the dashboard only listens on
`127.0.0.1`.

## Features

- **Discovery**: scans the local network and follows the camera when DHCP changes its IP.
- **Setup guide**: walks you through turning on "NVR connection" in the Yoosee app and
  tests the password before saving it.
- **Live video**: WebRTC through [go2rtc](https://github.com/AlexxIT/go2rtc), no re-encoding.
- **Pan and tilt** from the dashboard (hold an arrow or use the keyboard), the CLI or an AI.
- **Detection** of people, cats and dogs with YOLO11 on ONNX Runtime + DirectML (any
  DirectX 12 GPU; no PyTorch at runtime).
- **Follow mode**: the camera turns toward a pet first, otherwise the biggest person.
- **Clips and snapshots** for each burst of activity, with an on/off switch and a storage
  cap that deletes the oldest clips first.
- **Counters and timeline**: last 24 hours per kind, and every appearance with its clip.
- **MCP server** with tools such as `last_seen`, `counts`, `recent_activity` and `move_camera`.

## Supported cameras

Tested with a Yoosee/Gwell PTZ camera (ONVIF on port 5000, RTSP on 554, firmware 33.00.25,
RTSP realm `HIipCamera`). Cameras managed by the Yoosee app that offer "NVR connection"
("Conexão NVR") should work. The [camera protocol notes](docs/research/camera-protocol.md)
describe the firmware quirks this project works around.

## Install

Requirements: Windows 10 or 11, [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/)
20 or newer, and a DirectX 12 GPU for detection (it falls back to the CPU, slowly).

1. **Get the code and dependencies**

   ```powershell
   git clone https://github.com/murilonerdx/camera-tracking.git
   cd camera-tracking
   uv sync
   npm --prefix web ci
   npm --prefix web run build
   ```

2. **Download go2rtc** for live video. From the
   [go2rtc releases](https://github.com/AlexxIT/go2rtc/releases) take the Windows 64-bit
   build, compare its SHA-256 with the one on the release page, and save the executable as
   `tools\go2rtc.exe`.

3. **Export the detection model** once, in a throwaway environment so the project does not
   carry PyTorch:

   ```powershell
   uv run --no-project --python 3.11 --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match --with torch --with ultralytics --with onnx --with onnxslim python -c "from ultralytics import YOLO; YOLO('yolo11s.pt').export(format='onnx', imgsz=640, opset=17, simplify=True)"
   ```

   Move the resulting `yolo11s.onnx` into `data\models\`. The small model is the default
   because the nano one mistook dark hair for a cat in dim light (7 of 20 test frames against
   0 for the small one).

4. **Prepare the camera**: in the Yoosee app open the camera, tap the gear, open
   "NVR connection", turn it on, and set a password under "Change password". The dashboard
   shows these steps too.

## Use

```powershell
uv run camtrack serve
```

Open http://127.0.0.1:8765. On first run it finds the camera and asks for the user
(usually `admin`) and the NVR password. Then:

- **Live view** with coloured boxes around whatever it detects.
- **Arrows**: hold to keep moving. The camera moves in small steps of about 0.3 s each, so a
  large turn takes a few seconds.
- **Follow what moves**: on or off.
- **Record clips**: on or off, plus "Keep up to N GB". With recording off, only the time and
  a snapshot are stored.
- **Last 24 hours** and **What the camera saw**: click a card to play its clip.

The first start takes about a minute while the GPU prepares the model.

Command line:

```powershell
uv run camtrack discover            # scan the network again
uv run camtrack status              # can the camera be used?
uv run camtrack move left --steps 10
uv run camtrack mcp                 # MCP server over stdio
```

## Ask an AI about the camera (MCP)

The MCP server reads the database the dashboard writes, so keep `camtrack serve` running for
new detections.

**Claude Code**: the repository ships `.mcp.json`, so Claude Code opened in the project
folder offers the `camera-tracking` server. To use it from every project instead:

```powershell
claude mcp add camera-tracking --scope user -- uv run --directory D:\camera-tracking camtrack mcp
```

**Claude Desktop and other MCP clients**: add this to the client's configuration, with your
own path:

```json
{
  "mcpServers": {
    "camera-tracking": {
      "command": "uv",
      "args": ["run", "--directory", "D:\\camera-tracking", "camtrack", "mcp"]
    }
  }
}
```

| Tool | What it answers |
|---|---|
| `last_seen(label)` | When a person, cat, dog or anything last appeared, with clip and snapshot paths |
| `counts(hours)` | Appearances of each kind in the last N hours (0 for all time) |
| `recent_activity(limit, label)` | The latest appearances, newest first |
| `activity_between(start, end, label)` | Appearances between two local times |
| `camera_status()` | Camera address, reachability and dashboard settings |
| `move_camera(direction, steps)` | Pan or tilt the camera |

Questions to try: "When was the last time the cat appeared?", "How many times did someone
show up today?", "What happened between 8 and 12?", "Turn the camera left a little."

## How it works

```
camera --RTSP--> firmware-aware proxy --> go2rtc --WebRTC--> dashboard
   ^                                         |
   +--ONVIF (move)                           +--RTSP restream--> watcher --> detector (YOLO11s, DirectML)
                                                                    |
                                    clips, snapshots, SQLite <------+--> API --> dashboard and MCP
```

- `camtrack.rtsp_proxy` works around the firmware's broken Digest login and Transport header.
- `camtrack.stream` runs go2rtc, which keeps one camera connection and serves everyone else.
- `camtrack.watcher` reads the restream once, detects about five times a second, gives
  detections stable ids, ignores "pets" inside a person seen moments ago, records
  fragmented MP4 clips with pre-roll (playable while still being written) and stores each
  appearance.
- `camtrack.onvif` moves the camera. The firmware accepts RTSP `ptzCmd` but ignores it.
- `camtrack.mcp_server` answers questions from the same database.

Data lives in `data\` (ignored by git): `events.db`, `clips\`, `thumbs\`, `models\`,
`settings.json`.

## Credentials

Secrets are read from Windows user environment variables, never from project files.

| Variable | Meaning |
|---|---|
| `CAMERA_USER` | RTSP user, normally `admin` |
| `CAMERA_PASSWORD` | Password set under "NVR connection" in the Yoosee app |

The dashboard saves both after the camera accepts them. To set the password from PowerShell
instead, without echoing it:

```powershell
[Environment]::SetEnvironmentVariable('CAMERA_PASSWORD',[Net.NetworkCredential]::new('',(Read-Host 'NVR password' -AsSecureString)).Password,'User')
```

Environment variables are stored as plain text in the Windows user profile. Use a password
that is not used anywhere else.

## Security notes

- This firmware accepts ONVIF movement commands without checking the password, and its RTSP
  login only checks the user name. Anyone on the same Wi-Fi can watch and steer the camera.
  Put it on a guest or IoT network if your router supports one.
- The dashboard and API listen only on `127.0.0.1` and reject requests from other sites.

## Development

```powershell
uv run pytest
npm --prefix web run dev     # dashboard with hot reload; proxies /api to port 8765
```

## Documentation

- [Design](docs/superpowers/specs/2026-12-24-camera-tracking-design.md)
- [Camera protocol notes](docs/research/camera-protocol.md)

## Licence

[MIT](LICENSE), © 2026 [murilonerdx](https://github.com/murilonerdx). Use, change and share
it freely; just keep the copyright notice so the original author stays credited.

Third-party parts: go2rtc is MIT licensed. YOLO11 weights from Ultralytics are AGPL-3.0: fine for personal use;
check the licence before distributing a product that includes them.
