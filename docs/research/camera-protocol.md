# Camera protocol notes

## Observed on our camera (2026-12-24)

- Network adapter vendor: Shenzhen Bilian Electronic.
- Open TCP ports: 554 (RTSP) and 50000 (accepts connections, silent to HTTP/ONVIF).
- No reply to ONVIF WS-Discovery.
- Every unauthenticated RTSP request returns `405 Method Not Allowed`. The `Allow`
  header lists `USER_CMD_SET`, a marker of the Yoosee/Gwell firmware family.
- After local access was enabled in the app, `DESCRIBE` changed to `401` with
  `Digest realm="HIipCamera"`. This confirms that 405 meant "disabled".
- One `SET_PARAMETER` with `ptzCmd: LEFT` returned 200 **without credentials**. Physical
  movement is not confirmed. If it moves, any device on the same network can steer the
  camera, whatever the password.
- Exact model and firmware: unknown.

## Access method confirmed here

- Video needs the username-only Digest header `Authorization: Digest username="admin"`.
  A complete Digest header gets 400; the firmware does not verify the password.
- `src/camtrack/rtsp_proxy.py` runs a local relay that injects this header into every
  request and forces the SETUP reply to interleaved TCP, so ffmpeg and PyAV work.
- Stream `/onvif1`: H.264 1280x720, with G.711 A-law audio on track2.
- First frame takes a few seconds while the client waits for a keyframe.

## Reported by other projects (not all verified here)

- Enable RTSP in the Yoosee app:
  camera > settings > NVR connection, then set a password.
- Streams: `/onvif1` (main) and `/onvif2` (sub), Digest authentication, often UDP only.
- PTZ over RTSP: `SET_PARAMETER` with `ptzCmd` values `UP`, `DWON` (sic), `LEFT`, `RIGHT`.
  Works on some firmware; others return 200 without moving.
- PTZ over ONVIF: `ContinuousMove` on port 5000 (see "Movement, confirmed" below).
- Movement is reported as one fixed step per command.
- Some newer units do not expose RTSP or local PTZ at all.

## Sources

- https://github.com/uenissantos/camApp
- https://github.com/joaorura/yoosee-local-cloud
- https://github.com/victorbillyph/Yoosee-camera-documentation
- https://github.com/KiralyCraft/TianEye
- https://github.com/Lucasgdn/yoosee-local-viewer

## Movement, confirmed (2026-12-24)

- Port 5000 (ONVIF) opens only after "NVR connection" is turned on. Device information:
  manufacturer "Technology", model "IPC", firmware 33.00.25, hardware "Ver 2.1".
  Profile token `IPCProfilesToken0`.
- RTSP `ptzCmd` answers 200 in every variant tried (header, body, `USER_CMD_SET`, inside a
  playing session) but the camera never moves.
- ONVIF `ContinuousMove` moves the camera, but only one small fixed step per request, and
  without checking credentials. Axes are standard: positive x pans right, positive y tilts up.
- The `Timeout` field, `RelativeMove` and `Stop` are ignored or get no answer. Sending
  without waiting for the reply drops steps. Each accepted request takes about 0.3 s; three
  requests in flight give about 5 steps a second, the practical limit.
