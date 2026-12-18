# Browser deployment: two options compared

Today the web version streams every webcam frame to the server over WebRTC.
The server runs MediaPipe and the keyboard, then streams the drawn frame
back. That costs server CPU per user, needs a TURN server, and lags on a
free host.

Both options below move **hand detection into the user's browser**, using
MediaPipe's JavaScript build (`@mediapipe/tasks-vision`, WASM + WebGL on the
user's GPU). They load the same `models/hand_landmarker.task` file. They
differ in where the **Python** (keyboard, gestures, modals, drawing) runs.

| | Option 1: Pyodide | Option 2: WebSocket |
|---|---|---|
| Where Python runs | In the browser (CPython compiled to WASM) | On the server (normal CPython) |
| What crosses the network per frame | Nothing | ~1 KB of landmarks up, a few KB of draw commands down |
| Server | Any static host (or Streamlit just serving files) | A Python process per deployment, state per connected user |
| Server cost per user | None | Small CPU (no video, no MediaPipe) |
| TURN server | Not needed | Not needed (a WebSocket is plain HTTPS) |
| First load | Heavy: Pyodide + NumPy + OpenCV, ~15–30 MB, cached afterwards | Light: MediaPipe JS + model, ~10 MB |
| Latency | Local only | Local + one network round trip per frame |
| Works offline after load | Yes | No |
| Python code changes | None to the logic; a browser adapter around it | Same adapter, plus a draw-command recorder |
| Python version | Pyodide's (3.14 for Pyodide 314.x) | Whatever the server runs (3.13) |
| Packages | Only pure Python or ones Pyodide builds (`numpy`, `opencv-python` are there; `mediapipe` isn't, and isn't needed) | Anything |

## The shared part

Both prototypes use the same Python adapter, `src/browser_runtime.py`:

- `BrowserHandTracker` subclasses `HandTracker`. Its `_create_landmarker()`
  does nothing, and `detect()` returns the landmarks JavaScript sent in,
  wrapped to look like MediaPipe's Python result (`.hand_landmarks`,
  `.handedness[i][0].category_name`, `.x/.y/.z`). JavaScript detects on the
  unmirrored video, so the adapter mirrors x and swaps Left/Right, which is
  what the Python app gets from detecting on its mirrored frame.
- `BrowserSession` holds one user's tracker, keyboard and metrics, and runs
  a frame through the unchanged `process_frame()`.
- Copying goes to the browser clipboard: `copy_text` is replaced by a
  function that queues the text for JavaScript to copy.

Only two small changes went into the existing code, and the desktop app
behaves the same:

1. `HandTracker._create_landmarker()`: MediaPipe setup moved into its own
   method so a subclass can skip it.
2. `drawing.py`: the two operations that read pixels (the see-through key
   panel and the modal's dimming) became named functions, so they can be
   recorded as commands.

## Drawing: pixels or commands

The Python code draws with `cv2.rectangle/line/circle/putText` onto the
frame. There are two ways to show that in the browser:

- **cv2 pixels**: give Python the real frame, let cv2 draw on it, copy the
  result to a `<canvas>`. Identical to the desktop app, but it copies a
  1280×720 frame into and out of WASM every frame.
- **Draw commands** (`src/draw_recorder.py`): replace `cv2` in the app's
  modules with a recorder. Instead of drawing, each call becomes a small
  command (`["rect", x1, y1, x2, y2, color, thickness]`, …) that JavaScript
  draws on the canvas over the video. Python never sees the pixels: the
  brightness check gets its value from JavaScript. Text sizes still come
  from the real `cv2.getTextSize`, so layout is the same; only the font
  looks different (the browser's font instead of Hershey). Arabic letters
  render properly in the browser, which Hershey can't do.

Option 2 has to use commands: sending pixels back would be video again.
Option 1 can do both, and its page has a switch to compare them.

## Streamlit

**Option 1 works with Streamlit, but Streamlit adds little.** Everything
runs in the browser, so Streamlit only serves the files. The page is
embedded with `st.iframe`, and Streamlit's iframes allow the camera and the
clipboard. This is useful if the project has to stay "a Streamlit app"
(for example on Streamlit Community Cloud), but a static host would do the
same job.

**Option 2 also works with Streamlit, on the same port.** Streamlit 1.68
(the version in `uv.lock`) runs on Starlette, and `st.App(script,
routes=[...])` adds your own routes next to Streamlit's. The WebSocket
endpoint is a Starlette `WebSocketRoute`, and `streamlit run` detects the
`st.App` object in the file, so a single `streamlit run` serves the
Streamlit page, the static files and the WebSocket. Without `st.App` this
would not be practical: sending landmarks through a Streamlit component
value reruns the whole script for every message, which can't keep up with
30 frames a second.

The prototype includes `src/streamlit_browser_app.py`, one `st.App` that
serves both options, so both can be tried inside Streamlit.

## Running the prototypes

Option 1 (static, no Python server needed; serve the repository root):

```bash
python3 -m http.server 8000
```

Open http://localhost:8000/web/option1-pyodide/

Option 2 (Python server with the WebSocket):

```bash
uv sync --extra web
uv run uvicorn --app-dir src web_server:app --port 8001
```

Open http://localhost:8001/web/option2-websocket/

Both options inside Streamlit:

```bash
uv run streamlit run src/streamlit_browser_app.py
```

The browser only allows the camera on `localhost` or over HTTPS.

## Measured results

Filled in from the prototypes' on-screen metrics, on the same machine and
camera. See the end of this file.
