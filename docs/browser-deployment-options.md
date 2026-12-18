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
uv run --extra web uvicorn --app-dir src web_server:app --port 8001
```

Open http://localhost:8001/web/option2-websocket/

Both options inside Streamlit:

```bash
uv run --extra web streamlit run src/streamlit_browser_app.py
```

The browser only allows the camera on `localhost` or over HTTPS.

Each page has a **Test pattern (no camera)** button that feeds a moving
image instead of the webcam, to try the loop where there is no camera.

## Measured results

Measured on 18 Dec 2026 on a MacBook (Apple Silicon), Chromium, MediaPipe
on the GPU delegate, both pages embedded in the Streamlit app on
localhost, with the keyboard shown. Numbers are the pages' own smoothed
on-screen metrics.

**Caveat:** the embedded browser used for these runs blocks the camera,
so they use the test pattern: **no hand in view**. Detection with no hand
runs the full palm detector every frame, which is MediaPipe's slower path;
with a hand it mostly tracks. Python also draws less without a hand (no
skeleton, cursor or pinch bar). Re-check with a real webcam.

| | Option 1, draw commands | Option 1, cv2 pixels | Option 2, WebSocket |
|---|---|---|---|
| Detect (MediaPipe JS, GPU) | 7.1 ms | 7.2 ms | 6.6 ms |
| Python per frame | 1.0 ms | 7.9 ms (5.8 ms drawing + frame copies in and out of WASM) | 0.8–1.1 ms on the server |
| Network per frame | none | none | 3.6–6.4 ms round trip on localhost; 0.1 KB up (about 1–2 KB with hands), 4.7 KB down |
| Whole frame in the browser | 8.3 ms | 15.3 ms | detect + draw, about 7 ms; the drawing arrives one round trip later |
| Frames per second (test pattern, not capped at 30) | ~110 | ~63 | ~120 drawn, ~76–91 server answers/s |
| First load, empty cache | ~31 MB, ~10 s (Pyodide 3.7 s, NumPy + OpenCV 5.0 s, MediaPipe 1.4 s) | same | ~8 MB (MediaPipe JS + WASM + model) |
| Load, cached | ~5 s (mostly unpacking OpenCV) | same | ~0.2 s |

What the numbers say:

- Both options are well within a 30 fps camera's 33 ms per frame. The
  Python part is cheap once it doesn't have to run MediaPipe.
- In option 1, **draw commands are about 8 times cheaper than cv2 pixels**,
  because no frame is copied into and out of WASM. The pixel mode is
  still fine at 30 fps.
- Option 2's cost is the network. On localhost it's a few ms. On a real
  host, expect the round trip to the server (often 30–150 ms): the keyboard
  overlay trails the hand by that much, and gestures react that much later.
  The page sends one frame at a time and skips frames while waiting, so
  lag doesn't build up. DWELL copes with it better than PINCH, as with the
  current WebRTC version.
- Option 1's cost is the first load: about 31 MB and about 10 s before the
  camera can start, then about 5 s on later visits.

## Things to know before choosing

- **Option 2 runs one frame at a time per server process.** The draw
  recorder swaps `cv2` in the app's modules while a frame runs, so frames
  can't run in parallel threads. At about 1 ms a frame, one process can
  serve roughly 30 users at 30 fps; more users need more processes
  (workers), each holding its own users' keyboards.
- **Option 2 keeps state on the server.** A dropped connection loses the
  typed text unless it is saved somewhere. Option 1 keeps it in the tab.
- **Option 1 runs a different Python.** Pyodide 314.x is Python 3.14 with
  OpenCV 4.11; the desktop app uses 3.13 with OpenCV 5.1. The app's code
  works on both today, but new dependencies must exist for Pyodide.
- **`/src` is served as static files** (option 1 downloads the Python
  files). That's fine for an open-source repo; don't put secrets there.
- **Streamlit Community Cloud** starts apps with `streamlit run`, which
  detects `st.App`. That is how it ran here locally; it hasn't been tried
  on Community Cloud itself.

## Recommendation

For the graduation project's deployment, **option 1 with draw commands**
fits best: no server cost, no network lag, nothing to scale, and it works
offline once loaded. The price is the first load, which a loading screen
covers. It can still be published as a Streamlit app through
`streamlit_browser_app.py` if Streamlit hosting is wanted.

Option 2 is the better choice if the Python logic must stay on the server
(for example, to log every keystroke centrally or to use packages that
Pyodide doesn't have), or if a ~30 MB first load is unacceptable for the
target users.
