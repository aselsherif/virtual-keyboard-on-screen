# Web app: how it works, and why

**Decision (December 2026):** the web app runs everything in the user's
browser. MediaPipe's JavaScript build finds the hands, and the project's
Python code runs in the same tab with Pyodide. Streamlit only serves the
files.

Two prototypes were compared before this. The other one sent the hand
landmarks to a Python server over a WebSocket and got the drawing back. It was
removed from the code; it is still in the git history (commit `ac484f3`).

## How it works

- `app.py` is a Streamlit app (`st.App`) that also serves `src/` and `models/` as plain
  files, and `src/streamlit/web/` under `/web`. `src/streamlit/ui.py` is its
  page, which shows `web/index.html` in a frame.
- `src/streamlit/web/app.js` loads Pyodide and the files from `src/`, starts and stops the
  camera, and runs the frame loop.
- `src/streamlit/browser_runtime.py` connects the two sides:
  - `BrowserHandTracker` is a `HandTracker` whose `detect()` returns the
    landmarks JavaScript found. They come from the unmirrored video, so it
    mirrors x and swaps Left/Right to match the desktop app.
  - `BrowserSession` holds the tracker, keyboard and metrics, and runs each
    frame through the unchanged `process_frame()`.
  - Copied text is queued for JavaScript, which puts it on the clipboard.

## Drawing: canvas or OpenCV

The **Drawing** menu in the Performance section switches between two ways to
draw the keyboard:

- **Canvas (fast)**, the default. `src/streamlit/draw_recorder.py` replaces `cv2` in the
  app's modules with a recorder, so each call becomes a small command
  (`["rect", x1, y1, x2, y2, color, thickness]`, …) that JavaScript draws over
  the video. Python never sees the pixels. Text sizes still come from the real
  `cv2.getTextSize`, so the layout is the same; only the font differs. Arabic
  letters render properly, which OpenCV's built-in fonts can't do.
- **OpenCV (same as desktop)**. Python gets the real frame and cv2 draws on
  it. It looks identical to the desktop app but copies every 1280×720 frame
  into and out of WASM.

## Why this option

| | In the browser (chosen) | WebSocket to a server (removed) |
|---|---|---|
| Sent over the network per frame | Nothing | 1–2 KB of landmarks up, about 5 KB of drawing down |
| Server cost per user | None | Some CPU, plus each user's keyboard in memory |
| Delay | Local only | One network round trip, often 30–150 ms on a real host |
| First load | About 31 MB, ~10 s | About 8 MB |
| Dropped connection | No effect once loaded | Loses the typed text |

The price is the first load. After that the files are cached, and the app
starts in about 5 s.

## Measured results

Measured on 18 December 2026 on a MacBook (Apple Silicon) in Chromium, with
MediaPipe on the GPU, inside Streamlit on localhost.

**Caveat:** the test browser had no camera, so these runs used the moving test
image with **no hand in view**. With a hand, MediaPipe mostly takes its faster
tracking path, but Python has more to draw. Check again with a real webcam.

| Per frame | Canvas | OpenCV |
|---|---|---|
| Hand tracking | 7.1 ms | 7.2 ms |
| Keyboard code (Python) | 1.0 ms | 7.9 ms |
| Whole frame | 8.3 ms | 15.3 ms |

A 30 FPS camera leaves 33 ms per frame, so both fit.

## Things to know

- **A different Python.** Pyodide 314.x is Python 3.14 with OpenCV 4.11; the
  desktop app uses Python 3.13 or newer with OpenCV 5.1. New imports in the
  files the browser loads must exist in Pyodide.
- **New source files** used by the web app must be added to `PYTHON_FILES` in
  `src/streamlit/web/app.js`.
- **`/src` is public.** The browser downloads the Python files, so don't put
  secrets there.
- **Streamlit Community Cloud** serves the app under `/~/+/`. The page works
  out its own address in the browser, so this needs no configuration.
