# Camera protocol notes

## Observed on our camera (2026-12-24)

- Network adapter vendor: Shenzhen Bilian Electronic.
- Open TCP ports: 554 (RTSP) and 50000 (accepts connections, silent to HTTP/ONVIF).
- No reply to ONVIF WS-Discovery.
- Every unauthenticated RTSP request returns `405 Method Not Allowed`. The `Allow`
  header lists `USER_CMD_SET`, a marker of the Yoosee/Gwell firmware family.
- Exact model and firmware: unknown.

## Reported by other projects (not yet verified here)

- 405 on everything means RTSP is disabled or absent. Enable it in the Yoosee app:
  camera > settings > NVR connection, then set a password.
- Streams: `/onvif1` (main) and `/onvif2` (sub), Digest authentication, often UDP only.
- PTZ over RTSP: `SET_PARAMETER` with `ptzCmd` values `UP`, `DWON` (sic), `LEFT`, `RIGHT`.
  Works on some firmware; others return 200 without moving.
- PTZ over ONVIF: `ContinuousMove` on port 5000. That port is closed on our camera.
- Movement is reported as one fixed step per command.
- Some newer units do not expose RTSP or local PTZ at all.

## Sources

- https://github.com/uenissantos/camApp
- https://github.com/joaorura/yoosee-local-cloud
- https://github.com/victorbillyph/Yoosee-camera-documentation
- https://github.com/KiralyCraft/TianEye
- https://github.com/Lucasgdn/yoosee-local-viewer
