# Camera Tracking

Local-first monitoring for a Yoosee-family Wi-Fi PTZ camera: automatic discovery,
command-line control, live web dashboard, person and pet tracking, short event
clips, and an MCP server so an AI assistant can answer questions about detections.

**Status:** discovery research done; application code not started.

- [Proposed design](docs/superpowers/specs/2026-12-24-camera-tracking-design.md)
- [Camera protocol notes](docs/research/camera-protocol.md)

## Credentials

Secrets are read from Windows user environment variables, never from project files.

| Variable | Meaning |
|---|---|
| `CAMERA_USER` | RTSP user, normally `admin` |
| `CAMERA_PASSWORD` | Password set under "NVR connection" in the Yoosee app |

Set the password from PowerShell without echoing it:

```powershell
[Environment]::SetEnvironmentVariable('CAMERA_PASSWORD',[Net.NetworkCredential]::new('',(Read-Host 'NVR password' -AsSecureString)).Password,'User')
```
