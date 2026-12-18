"""Option 2: the keyboard's Python on a server, fed landmarks over a WebSocket.

The browser runs MediaPipe JS (on the user's GPU) and sends only the hand
landmarks, about 1 KB a frame. The server runs the same Python code as the
desktop app and sends back the frame's drawing as canvas commands. No video
crosses the network, so no TURN server is needed.

Run on its own:

    uv run uvicorn --app-dir src web_server:app --port 8001

then open http://localhost:8001/. The same ``routes`` are also mounted
inside Streamlit by app.py.
"""

import json
import time
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from browser_runtime import ACTIONS, FRAME_WIDTH, BrowserSession

ROOT = Path(__file__).resolve().parents[1]
SOCKET_PATH = "/api/keyboard/ws"

MAX_HANDS = 2
LANDMARKS_PER_HAND = 21
MAX_FRAME_HEIGHT = 2 * FRAME_WIDTH


def _read_frame(message):
    """Check a frame message from the browser; raise ValueError if bad."""
    width = int(message["width"])
    height = int(message["height"])
    if width != FRAME_WIDTH or not 0 < height <= MAX_FRAME_HEIGHT:
        raise ValueError("bad frame size")
    brightness = float(message["brightness"])
    hands = message["hands"]
    if not isinstance(hands, list) or len(hands) > MAX_HANDS:
        raise ValueError("bad hands")
    for hand in hands:
        points = hand["landmarks"]
        if len(points) != LANDMARKS_PER_HAND or any(len(p) != 3 for p in points):
            raise ValueError("bad landmarks")
    return hands, width, height, brightness


async def keyboard_socket(websocket: WebSocket):
    """One connection = one user's keyboard (its own BrowserSession)."""
    await websocket.accept()
    # No performance.log per user: the page shows the metrics live
    session = BrowserSession(log_file=None)
    try:
        while True:
            message = json.loads(await websocket.receive_text())
            kind = message.get("type")

            if kind == "frame":
                hands, width, height, brightness = _read_frame(message)
                start = time.perf_counter()
                ops = session.process_commands(hands, width, height, brightness)
                server_ms = (time.perf_counter() - start) * 1000
                await websocket.send_text(json.dumps({
                    "type": "frame",
                    "id": message.get("id"),
                    "ops": ops,
                    "state": session.state(),
                    "server_ms": server_ms,
                }))

            elif kind == "action" and message.get("name") in ACTIONS:
                session.action(message["name"])
                await websocket.send_text(json.dumps({
                    "type": "state",
                    "state": session.state(),
                }))

            else:
                raise ValueError("unknown message")

    except WebSocketDisconnect:
        pass
    except (KeyError, TypeError, ValueError):
        # Malformed input: drop this connection only
        await websocket.close(code=1003)


def make_routes(prefix=""):
    """The pages and the files they need, under ``prefix`` (e.g. "/base").

    /src and /models are also what option 1 loads, so both prototypes can
    be served from here.
    """
    return [
        WebSocketRoute(prefix + SOCKET_PATH, keyboard_socket),
        Mount(prefix + "/web", StaticFiles(directory=ROOT / "web", html=True)),
        Mount(prefix + "/src", StaticFiles(directory=ROOT / "src")),
        Mount(prefix + "/models", StaticFiles(directory=ROOT / "models")),
    ]


routes = make_routes()


async def _home(request):
    return RedirectResponse("/web/option2-websocket/")


app = Starlette(routes=[Route("/", _home), *routes])
