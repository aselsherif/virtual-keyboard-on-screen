# ⌨️ Virtual Keyboard ✋

Type without touching anything: a keyboard is drawn over your webcam feed,
and you type by pointing at keys with your index finger and using hand
gestures.

The app uses Google's pretrained **MediaPipe Hand Landmarker** model to find
21 points on your hand in every frame, and **OpenCV** to read the webcam and
draw the keyboard. No custom dataset or training is needed.

## ✨ Features

- 🎥 **Real-time hand tracking** from a regular webcam, using the bundled
  MediaPipe model.
- ⌨️ **On-screen QWERTY keyboard** with `SPACE`, `BKSP` (backspace), `CAPS`,
  `SHIFT` (one-shot) and `ENTER`, plus an **Arabic layout** (`EN/AR`) and a
  **numpad** (`NUMPAD`).
- 👻 **Hidden until you need it**: the keyboard starts hidden. Show it with
  the keyboard button, by pressing the text box, or with a hand gesture.
- 🙌 **Hand gestures**: two open palms facing the screen show the keyboard;
  a closed right fist held for 1 s hides it.
- 📍 **Text caret**: point at the text with only your index finger and the
  caret follows it; typing, `ENTER` and `BKSP` edit there.
- 🧰 **Icon buttons** on the right edge: show/hide keyboard, copy, clear and
  settings.
- ⚙️ **Settings modal**: activation mode, dwell time, show/hide metrics and
  turn gestures on or off.
- 🖐️ **Three ways to press a key**, switchable at any time:
  - 🤏 **PINCH**: point at a key, then pinch your thumb and index finger.
  - ⏳ **DWELL**: hold your finger still on a key until it fills up.
  - 👆 **DEPTH**: move your index finger toward the camera to press the hovered key.
- 🔁 **Key repeat**: keep pinching on a key to type it repeatedly.
- 👀 **Visual feedback**: hand skeleton, fingertip cursor, highlighted key under
  the finger, a pressed-key effect, dwell progress bar and the current mode.
- ⚠️ **Status warnings**: shows `No hand detected`, `Low lighting` and
  `Distance: Move closer / Move back` when tracking is weak.
- 📈 **Performance overlay**: smoothed FPS and per-frame processing time, also
  logged periodically for evaluation.

## 🧠 How it works

```
Webcam frame ─► mirror ─► MediaPipe Hand Landmarker ─► 21 hand landmarks
                                                           │
                    ┌──────────────────────────────────────┤
                    ▼                                      ▼
        index fingertip (landmark 8)          thumb tip (4) ↔ index tip (8)
          = cursor position                     distance = pinch
                    │                                      │
                    ▼                                      ▼
         key under the cursor  ──────►  activation mode (PINCH / DWELL)
                                                           │
                                                           ▼
                                          key pressed ─► typed text
```

1. 📷 **Capture**: OpenCV reads the webcam at 1280×720 and mirrors the image so
   moving your hand right moves the cursor right.
2. 🔍 **Detect**: MediaPipe finds the hand and returns 21 landmarks (wrist,
   knuckles, finger joints and fingertips).
3. 👉 **Point**: the index fingertip (landmark 8) is the cursor. The key whose
   rectangle contains it is the hovered key.
4. 🤏 **Press**: depending on the mode, a pinch or a short hold presses the
   hovered key.
5. 🎨 **Draw**: the keyboard, the hand, the cursor and the typed text are drawn
   on the frame and shown in a window.

## 📈 Performance metrics

The desktop and web video feeds both show `FPS: 28.5 | Processing: 12.4 ms`.

- **FPS** is the smoothed rate at which frames enter the shared processing
  pipeline. It is an exponential moving average of
  `1 / (frame_start - previous_frame_start)`. The first 3 frames and pauses
  longer than 1 second are ignored, so startup and hidden-tab delays do not
  drag the displayed value down.
- **Processing time** is measured with `time.perf_counter()` around the work
  inside `process_frame()`: mirroring, MediaPipe detection, fingertip/hover/
  pinch checks, keyboard update, and drawing the keyboard, text, landmarks and
  cursor. It excludes camera capture, `cv2.waitKey()` and the metrics overlay
  itself, so it is lower than the total frame duration. In the web app the
  hands are detected before `process_frame()`, so detection isn't included.
- **Web app panel**: the **Performance** section under the video shows the
  frame rate, the total time per frame, and how that time splits between hand
  tracking, the keyboard's Python code and drawing.
- **Logs**: the desktop app writes a summary once per second to
  `performance.log` in the current working directory. Each record includes the smoothed
  FPS, window FPS, last/average/min/max processing time and frame count. Use
  the same camera and resolution when comparing runs. If the log path is not
  writable, logging is disabled rather than stopping the app.

## 📋 Requirements

- 💻 macOS, Linux or Windows with a webcam
- 🐍 Python **3.13** or newer
- ⚡ [uv](https://docs.astral.sh/uv/) (recommended), or `pip`

Dependencies (installed automatically): `mediapipe`, `opencv-python`,
`numpy`, `streamlit`.

The hand model (`models/hand_landmarker.task`) is already included in the
repository.

## 🛠️ Setup

With uv:

```bash
./setup.sh
```

This checks that uv is installed and runs `uv sync` to create the virtual
environment and install the dependencies.

Without uv:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 🚀 Running

`app.py` starts both versions:

| | With uv | Without uv |
|---|---|---|
| Desktop app | `./run.sh` | `python app.py` |
| Web app | `./run_web.sh` | `streamlit run app.py` |

### 🖥️ Desktop app

```bash
./run.sh
```

or, without uv (from the project root, with the virtual environment active):

```bash
python app.py
```

The model path is resolved from the source files, so you can start it
from any folder.

🔐 On macOS, the first run asks for camera access for your terminal app. Allow
it, then start the app again.

## 🌐 Web version (Streamlit)

The same keyboard also runs in the browser, inside a Streamlit app:

1. MediaPipe's JavaScript build finds your hands, on your computer's GPU.
2. The same Python code as the desktop app (`src/shared/pipeline.py`) runs in the
   browser tab with [Pyodide](https://pyodide.org/), and a canvas shows the
   video with the keyboard on top.

Streamlit only serves the files. The video never leaves your browser, and the
server doesn't need a GPU. See
[docs/browser-deployment-options.md](docs/browser-deployment-options.md) for
how it works and why it was chosen.

### ▶️ Run locally

```bash
./run_web.sh
```

or, without uv: `streamlit run app.py`.

Then open http://localhost:8501, wait for **Ready**, press **Start Camera**
and allow camera access. **Stop Camera** turns the camera off and keeps your
text. Browsers only allow the camera on `localhost` or over HTTPS.

The first visit downloads about 31 MB (Python, NumPy, OpenCV and MediaPipe).
The browser caches it, so later visits start in a few seconds.

Differences from the desktop app:

| Desktop | Web |
|---|---|
| `M`, `L`, `S` and `Enter` on the laptop keyboard | The same keys, plus buttons under the video |
| `Q` quits the app | `Q` stops the camera, like **Stop Camera** |
| `X (Q)` key on screen | Hidden |
| Text shown only on the video | Also shown under the video, with a **Copy text** button |

Browsers often send 640×480. The app scales every frame to 1280 px wide,
because the keyboard is laid out in pixels for that width.

### ☁️ Deploy (Streamlit Community Cloud)

Push the branch to GitHub and create an app with **main file `app.py`**. Under
**Advanced settings**, pick **Python 3.13**: the project doesn't support older
versions.

The dependencies are at the repository root. `requirements.txt` and `uv.lock`
list the same packages, so it doesn't matter which one the host installs from.
No secrets, TURN server or Linux system packages are needed.

## 🖥️ Screen layout

```
+----------------------------------------------------------------+
| [ text box with caret |                        ]     [ X (Q) ] |
|                                                                |
|                [ EN/AR ] [ NUMPAD ]                 [Keyboard] |
|     +-----------------------------+  +-------+      [  Copy  ] |
|     |  Q W E R T Y U I O P [ ]    |  | 7 8 9 |      [ Clear  ] |
|     |   A S D F G H J K L ; '     |  | 4 5 6 |      [Settings] |
|     |    Z X C V B N M , . /      |  | 1 2 3 |                 |
|     | SHIFT CAPS SPACE ENTER BKSP |  |  0  . |                 |
|     +-----------------------------+  +-------+                 |
|                                                   Low lighting |
| FPS | Processing | Pinch | Depth               Mode: PINCH (M) |
+----------------------------------------------------------------+
```

- **Text box** (top): shows the typed text with a blinking caret. Point at it
  with only your index finger to move the caret; press it to show a hidden
  keyboard.
- **Keyboard** (bottom center): hidden by default. When the numpad opens, the
  keyboard moves left to make room for it.
- **Icon buttons** (right edge, top to bottom):
  - **Keyboard** (keyboard icon): show / hide the keyboard (green while shown).
  - **Copy** (two pages): copy all the typed text to the clipboard.
  - **Clear** (trash can): delete all the text.
  - **Settings** (gear): open the settings modal.
- **Metrics bar** (bottom left): FPS, processing time, pinch ratio, and the
  depth readout in DEPTH mode. Can be turned off in settings.
- **Mode and hints** (bottom right): the active mode sits in the corner, and
  `No hand detected`, `Low lighting` and the distance hint stack above it.

A see-through gray panel sits behind the keys so they stay readable over the
camera image.

## ⚙️ Settings

Press the gear button (or `S` on the laptop keyboard) to open the settings.
Changes apply immediately; press **DONE** (or `Enter`) to close.

| Setting | Options |
|---|---|
| Mode (M) | **PINCH** / **DWELL** / **DEPTH**: the active one is green |
| Dwell time | `-` / `+` from 0.3 s to 2.0 s, in 0.1 s steps (default 0.8 s) |
| Show metrics | ON / OFF: the metrics bar at the bottom left |
| Hand gestures | ON / OFF: the show/hide gestures below (default ON) |

Settings go back to their defaults when the app restarts.

## 🙌 Gestures

| Gesture | Result |
|---|---|
| Both hands up, fingers spread, **palms facing the screen**, for about 0.4 s | Shows the keyboard |
| **Right hand closed into a fist** for 1 s | Hides the keyboard |

- Each gesture fires once; lower your hands (or open the fist) to use it
  again.
- Gestures are ignored while a modal is open, and can be turned off in
  settings.
- The app tracks up to two hands. Typing always follows the same hand (the
  one closest to where the cursor was), so a second hand doesn't make the
  cursor jump.

## ✍️ How to type

Hold one hand up in front of the camera with your palm facing it, about an
arm's length away. Show the keyboard (keyboard button, pressing the text
box, or the two-palms gesture), then move your index finger over it; the
key under it turns yellow.

### 📍 Moving the caret

Close your hand, leave only your index finger open, and point at the text
box. After 0.2 s the caret follows your finger. To leave it where it is, open
your hand or move out of the box. This works the same in every mode, and your
thumb can be in or out.

Letters, `SPACE` and `ENTER` are inserted at the caret, and `BKSP` deletes the
character before it. Pointing past the end of the text puts the caret back
at the end. The box shows two lines and scrolls to keep the caret visible.

### 🤏 PINCH mode (default)

| Action | Result |
|---|---|
| Point at a key, then pinch thumb and index fingertips together | Types the key once |
| Keep pinching on the same key | Repeats after 1 s, then every 0.2 s |
| Release the pinch | Stops |

### ⏳ DWELL mode

| Action | Result |
|---|---|
| Hold your finger on a key | A yellow bar fills the key; after 0.8 s the key is typed |
| Stay on the same key | Nothing more; each key types once |
| Move off the key and back | The key can be typed again |

### 👆 DEPTH mode (experimental)

| Action | Result |
|---|---|
| Point at a key, then move your index fingertip slightly toward the camera | Presses the hovered key once |
| Keep your finger forward | No repeat; one press per forward movement |
| Pull your finger back to neutral | Releases the press so the next forward movement can press again |

Depth uses MediaPipe index-fingertip landmark `z` (landmark 8), which is **relative** (hand/wrist-scaled), not a calibrated physical distance in cm. The detector keeps a smoothed baseline while released and triggers on a forward delta (`DEPTH_PRESS_DELTA`) with a lower release delta (`DEPTH_RELEASE_DELTA`) for hysteresis, plus stable-frame confirmation. While DEPTH mode is active the UI shows `z`, baseline, delta, and state (`released`/`pressed`) for tuning.

### 🎛️ Switching modes and other controls

| Control | Action |
|---|---|
| Mode buttons in **Settings** | Pick PINCH, DWELL, or DEPTH |
| `M` on your computer keyboard | Cycle PINCH → DWELL → DEPTH |
| `S` on your computer keyboard | Open the settings |
| `Enter` on your computer keyboard | Close the settings (DONE) |
| `CAPS` | Toggle upper / lower case (off by default; green when on) |
| `SHIFT` | One-shot: capitalizes only the next applicable English letter, then resets (green while active) |
| `EN/AR (L)` / `L` on your computer keyboard | Switch between the English and Arabic layouts |
| `NUMPAD` | Show / hide the numpad (green while shown) |
| `ENTER` | Insert a new line at the caret |
| `BKSP` | Delete the character before the caret |
| `SPACE` | Type a space |
| Keyboard / Copy / Clear / Settings icon buttons | Show/hide keyboard, copy, clear, open settings |
| `X (Q)` key | Asks "Close the app?" before quitting |
| `Q` on your computer keyboard | Quit (web app: stop the camera) |

A pressed key briefly fills in yellow. The current mode is shown in the
bottom-right corner.

After anything that moves keys under your finger (showing or hiding the
keyboard, opening the numpad or a modal), the next press waits: release the
pinch, or in DWELL mode move to a key first. This stops a key that just
appeared from being typed by accident.

### Warnings and typing notes

- `No hand detected` appears after a short grace period when MediaPipe loses the hand.
- `Low lighting` appears when average frame brightness stays below a configurable threshold.
- If the room is bright but no hand is detected, the app shows `No hand detected` (not `Low lighting`).
- `SHIFT` is one-shot: it affects the next applicable English letter only. Pressing special keys (ENTER, BKSP, SPACE, COPY, language switch, etc.) does not consume it. With CAPS on, SHIFT inverts case for that next English letter (XOR behavior).
- `COPY` copies the full text buffer, including newlines and Arabic characters. The desktop app uses the OS clipboard; the web app uses the browser's.

## 📁 Project structure

New to the code? Start with [docs/architecture.md](docs/architecture.md), then
[docs/frame-flow.md](docs/frame-flow.md) and [docs/metrics.md](docs/metrics.md).

```
virtual-keyboard/
├── app.py                     # Entry point for both the desktop and the web app
├── models/
│   └── hand_landmarker.task   # Pretrained MediaPipe hand model
├── src/
│   ├── desktop/
│   │   └── webcam.py          # Desktop app: webcam loop and window
│   ├── streamlit/
│   │   ├── ui.py              # The Streamlit page
│   │   ├── browser_runtime.py # Landmarks in, keyboard out (runs in the browser)
│   │   ├── draw_recorder.py   # Records cv2 drawing as canvas commands
│   │   └── web/               # The keyboard page shown inside Streamlit
│   │       ├── index.html, page.css
│   │       ├── app.js         # Start/stop, hotkeys, the frame loop and the metrics
│   │       ├── hands.js       # Camera and MediaPipe Hand Landmarker
│   │       └── canvas_ops.js  # Draws the recorded commands on the canvas
│   └── shared/                # Used by both apps
│       ├── pipeline.py        # Per-frame logic
│       ├── hand_tracker.py    # MediaPipe wrapper: landmarks, cursor, pinch, gestures
│       ├── keyboard.py        # Keyboard layout, modes, key presses, caret, drawing
│       ├── modal.py           # Quit confirmation and settings modals
│       ├── drawing.py         # Pixel drawing helpers (panel blend, dimming)
│       ├── performance.py     # FPS/processing metrics and periodic logging
│       └── clipboard.py       # Cross-platform clipboard helper (stdlib)
├── tests/                     # Unit tests (run without a webcam)
├── docs/
│   ├── architecture.md        # The parts of the app and how data flows
│   ├── frame-flow.md          # What happens to each frame, with flowcharts
│   ├── metrics.md             # How each on-screen number is calculated
│   ├── press-mode-plan.md     # Plan for a future "air tap" PRESS mode
│   ├── distance-estimation.md # Relative palm-size distance hints and tuning
│   └── browser-deployment-options.md # How the web app works, and why
├── setup.sh                   # Install dependencies with uv
├── run.sh                     # Start the desktop app with uv
├── run_web.sh                 # Start the web app with uv
├── pyproject.toml             # Project and dependency definition
├── uv.lock                    # Locked dependency versions
└── requirements.txt           # The same dependencies, for pip and hosts
```

## ⚙️ Configuration

Settings are currently set in code:

| Setting | Where | Default | Effect |
|---|---|---|---|
| Camera resolution | `webcam.py` | 1280×720 | Requested webcam resolution |
| Keyboard position | `keyboard.py`, `bottom_reserve` | 180 px | Computed from the frame size: centered, with this much space kept free below it for the metrics and hints |
| Keyboard visible at start | `keyboard.py`, `keyboard_visible` | hidden | Whether the keyboard shows when the app starts |
| Icon button size | `keyboard.py`, `side_key_size` | 50 px | Size of the right-edge icon buttons |
| Background panel | `keyboard.py`, `panel_color`, `panel_opacity` | gray, 0.4 | Color and opacity of the panel behind the keys |
| Pinch threshold | `hand_tracker.py`, `HandTracker.DEFAULT_PINCH_RATIO` / `is_pinching(threshold=…)` | 0.17 ratio | Max thumb–index distance / hand size (wrist to middle-finger knuckle) that counts as a pinch |
| Reference palm width | `hand_tracker.py`, `HandTracker(reference_palm_width_px=…)` | 120 px | Normal apparent palm width (landmarks 5→17) used for the *relative* distance estimate |
| Distance hint range | `hand_tracker.py`, `min_palm_width_ratio`, `max_palm_width_ratio` | 0.65 / 1.45 | Smoothed palm-width ratio range before "Move closer" / "Move back" hints |
| Depth press/release delta | `hand_tracker.py`, `DEPTH_PRESS_DELTA` / `DEPTH_RELEASE_DELTA` | 0.035 / 0.015 | Forward/release z-delta (normalized MediaPipe units) for DEPTH press hysteresis |
| Depth stable frames | `hand_tracker.py`, `DEPTH_STABLE_FRAMES` | 2 | Frames required to confirm press/release |
| Repeat delay / interval | `keyboard.py`, `initial_delay`, `repeat_interval` | 1.0 s / 0.2 s | Key repeat while pinching |
| Dwell time | Settings, or `keyboard.py`, `dwell_time` | 0.8 s | How long to hold on a key in DWELL mode |
| Show metrics / gestures | Settings, or `keyboard.py`, `show_metrics`, `gestures_enabled` | ON / ON | Metrics bar and show/hide gestures |
| Gesture timing | `hand_tracker.py`, `PALMS_HOLD_SECONDS`, `FIST_HOLD_SECONDS` | 0.4 s / 1.0 s | How long to hold the open-palms / fist gesture |
| Pointing gesture | `hand_tracker.py`, `POINT_HOLD_SECONDS`, `POINT_GRACE_SECONDS` | 0.2 s / 0.3 s | How long to point before the caret follows, and how long a tracking glitch is ignored |
| Detection confidence | `hand_tracker.py`, `HandTracker(...)` | 0.7 | Lower it if the hand is hard to detect |
| Number of hands | `hand_tracker.py`, `max_hands` | 2 | Two hands for the open-palms gesture; typing follows one hand |
| Performance log | `performance.py`, `PerformanceTracker(log_file=…)` | `performance.log` | File for once-per-second FPS/processing summaries |

## 🩺 Troubleshooting

- 📵 **"Could not access webcam"**: another app may be using the camera, or the
  terminal doesn't have camera permission (macOS: System Settings → Privacy
  & Security → Camera).
- ✂️ **The keyboard is cut off**: the keyboard is about 830 px wide, so it
  needs a frame at least ~1100 px wide (the web app scales frames to 1280 px).
- 👻 **I can't see the keyboard**: it's hidden by default. Press the keyboard
  button on the right edge, press the text box, or show two open palms.
- ✊ **The keyboard hides by itself**: a right-hand fist held for 1 s hides it.
  Turn off **Hand gestures** in the settings if that happens by accident.
- 🤏 **Pinches are not detected, or fire too easily**: the pinch threshold is in
  pixels, so it depends on how far your hand is from the camera. Move closer
  or farther, or adjust `threshold` in `is_pinching`.
- 🙈 **Hand not detected**: use even lighting, keep your whole hand in the
  frame, and avoid busy backgrounds.

## ⚠️ Known limitations

- The pinch threshold is now relative to hand size, but the default ratio still
  needs tuning/calibration across real users and cameras.
- The distance hint is a relative palm-size estimate, not centimeters; palm size
  varies between users. See [docs/distance-estimation.md](docs/distance-estimation.md).
- There is no calibration step yet.
- The main letter rows do not include every symbol/punctuation key; the numpad provides digits.
- Brightness-based low-light detection is heuristic (average frame luminance), so very dark scenes or unusual camera exposure can be misclassified.
- Some browsers only allow copying right after a click. If the on-screen copy key is blocked there, use the **Copy text** button under the video.
- The keyboard is placed from the frame size, but its keys have fixed pixel
  sizes designed for 1280×720.
- The gestures are tuned on hand geometry, not tested widely yet. The fist
  gesture relies on MediaPipe's left/right label, and the palms gesture
  assumes your arms aren't crossed.
- Settings aren't saved between runs.
- The caret position on right-to-left (Arabic) lines is approximate.

## 🗺️ Roadmap

- 👆 **PRESS mode**: type by tapping the index finger in the air. See
  [docs/press-mode-plan.md](docs/press-mode-plan.md).
- 🎯 Calibration for different hand sizes and distances.
- 💾 Save settings and calibration between runs.
- 📈 Cursor smoothing.

## 🧰 Built with

- 🌐 [Streamlit](https://streamlit.io/) and [Pyodide](https://pyodide.org/)
- 🖐️ [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- 👁️ [OpenCV](https://opencv.org/)
- ⚡ [uv](https://docs.astral.sh/uv/)
