"""Command line: discover, status, move, serve."""
import argparse
import sys

from . import credentials, discovery, rtsp


def main() -> int:
    parser = argparse.ArgumentParser(prog="camtrack")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("discover", help="scan the network and remember the camera")
    sub.add_parser("status", help="show whether the camera can be used")
    move = sub.add_parser("move", help="move the camera one or more steps")
    move.add_argument("direction", choices=rtsp.PTZ_COMMANDS)
    move.add_argument("--steps", type=int, default=1, choices=range(1, 21), metavar="1-20")
    serve = sub.add_parser("serve", help="start the dashboard on this computer")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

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
        for _ in range(args.steps):
            status = rtsp.move(camera.host, args.direction, creds).status
            print(f"{args.direction}: RTSP {status}")
            if status != 200:
                return 1
        return 0
    print(f"{camera.host} {camera.mac or ''} {rtsp.check(camera.host, creds).value}")
    return 0
