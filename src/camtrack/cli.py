"""Command line: discover, status, move, serve."""
import argparse
import sys

from . import credentials, discovery, onvif, rtsp


def main() -> int:
    parser = argparse.ArgumentParser(prog="camtrack")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("discover", help="scan the network and remember the camera")
    sub.add_parser("status", help="show whether the camera can be used")
    move = sub.add_parser("move", help="move the camera one or more steps")
    move.add_argument("direction", choices=rtsp.PTZ_COMMANDS)
    move.add_argument("--steps", type=int, default=1, choices=range(1, 101), metavar="1-100")
    sub.add_parser("mcp", help="run the MCP server over stdio for AI assistants")
    serve = sub.add_parser("serve", help="start the dashboard on this computer")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if args.command == "mcp":
        from .mcp_server import main as run_mcp

        run_mcp()
        return 0
    if args.command == "serve":
        import uvicorn

        uvicorn.run("camtrack.api:app", host="127.0.0.1", port=args.port)
        return 0

    camera = discovery.find(rescan=args.command == "discover")
    if camera is None:
        print("Camera not found on this network", file=sys.stderr)
        return 1
    creds = credentials.load()
    if args.command == "move":
        use_onvif = onvif.available(camera.host)
        for _ in range(args.steps):
            ok = (onvif.move(camera.host, args.direction) if use_onvif
                  else rtsp.move(camera.host, args.direction, creds).status == 200)
            print(f"{args.direction}: {'ok' if ok else 'refused'}")
            if not ok:
                return 1
        return 0
    print(f"{camera.host} {camera.mac or ''} {rtsp.check(camera.host, creds).value}")
    return 0
