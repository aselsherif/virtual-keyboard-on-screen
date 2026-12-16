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
- ⌨️ **On-screen QWERTY keyboard** with `SPACE`, `BKSP` (backspace), `CLEAR`,
  `CAPS`, `SHIFT` (one-shot), `ENTER`, `COPY` and `MODE` keys.
- 🖐️ **Three ways to press a key**, switchable at any time:
  - 🤏 **PINCH**: point at a key, then pinch your thumb and index finger.
  - ⏳ **DWELL**: hold your finger still on a key until it fills up.
  - 👆 **DEPTH**: move your index finger toward the camera to press the hovered key.
- 🔁 **Key repeat**: keep pinching on a key to type it repeatedly.
- 👀 **Visual feedback**: hand skeleton, fingertip cursor, highlighted key under
  the finger, dwell progress bar and the current mode.
- ⚠️ **Status warnings**: shows `No hand detected` and `Low lighting` when
  tracking is unavailable or frames are too dark.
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
  cursor. It excludes camera capture, `cv2.waitKey()`, WebRTC transport and the
  metrics overlay itself, so it is lower than the total frame duration.
- **Logs**: a summary is written once per second to `performance.log` in the
  current working directory by both apps. Each record includes the smoothed
  FPS, window FPS, last/average/min/max processing time and frame count. Use
  the same camera and resolution when comparing runs. If the log path is not
  writable, logging is disabled rather than stopping the app.

## 📋 Requirements

- 💻 macOS, Linux or Windows with a webcam
- 🐍 Python **3.13** or newer
- ⚡ [uv](https://docs.astral.sh/uv/) (recommended), or `pip`

Dependencies (installed automatically): `mediapipe`, `opencv-python`,
`numpy`, `pygame`.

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

```bash
./run.sh
```

or, without uv (from the project root, with the virtual environment active):

```bash
python src/main.py
```

The model path is resolved from the source files, so you can start it
from any folder.

🔐 On macOS, the first run asks for camera access for your terminal app. Allow
it, then start the app again.

## 🌐 Web version (Streamlit)

The same keyboard also runs in the browser. Your browser streams the webcam
to a Streamlit app with WebRTC (`streamlit-webrtc`). Each frame goes through
the same code as the desktop app (`src/pipeline.py`), and the drawn frame is
streamed back.

### ▶️ Run locally

```bash
uv sync --extra web
./run_web.sh
```

Then open http://localhost:8501, press **START** and allow camera access.
Browsers only allow the camera on `localhost` or over HTTPS.

Differences from the desktop app:

| Desktop | Web |
|---|---|
| `M` / `L` on the laptop keyboard | **Toggle PINCH / DWELL** / **Toggle EN / AR** buttons in the sidebar |
| `X (Q)` key and `Q` to quit | Hidden; close the tab or press **STOP** |
| Text shown only on the video | Also shown under the video, with a copy button |

Browsers often send 640×480. The app scales every frame to 1280 px wide,
because the keyboard is laid out in pixels for that width.

### ☁️ Deploy (Streamlit Community Cloud)

1. Push the branch to GitHub and create an app with **main file
   `src/streamlit_app.py`**. Under **Advanced settings**, pick
   **Python 3.13**: the default is 3.12, which this project doesn't
   support.
2. Dependencies come from `src/requirements.txt` (next to the entry
   point). System libraries that OpenCV needs on Linux come from
   `packages.txt`.
3. **Add a TURN server.** On localhost the browser connects to the app
   directly. Once deployed, most networks block that, and the video stays
   black. Get TURN credentials from a provider (Twilio, Metered, …) and
   paste them into the app's **Secrets** in the format of
   `.streamlit/secrets.toml.example`.

Every frame goes from the browser to the server and back, so expect some
lag on a free host. DWELL mode copes with it better than PINCH with key
repeat.

## ✍️ How to type

Hold one hand up in front of the camera with your palm facing it, about an
arm's length away. Move your index finger over the keyboard; the key under
it turns yellow.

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
| `MODE` key on the virtual keyboard | Switch between PINCH, DWELL, and DEPTH |
| `M` on your computer keyboard | Switch between PINCH, DWELL, and DEPTH |
| `CAPS` | Toggle upper / lower case (on by default; green when on) |
| `SHIFT` | One-shot: capitalizes only the next applicable English letter, then resets |
| `ENTER` | Insert a new line |
| `BKSP` | Delete the last character |
| `COPY` | Copy the full typed text to the system clipboard |
| `CLEAR` | Delete all text |
| `SPACE` | Type a space |
| `Q` on your computer keyboard | Quit |

The current mode is shown under the text box.

### Warnings and typing notes

- `No hand detected` appears after a short grace period when MediaPipe loses the hand.
- `Low lighting` appears when average frame brightness stays below a configurable threshold.
- If the room is bright but no hand is detected, the app shows `No hand detected` (not `Low lighting`).
- `SHIFT` is one-shot: it affects the next applicable English letter only. Pressing special keys (ENTER, BKSP, SPACE, COPY, MODE, language switch, etc.) does not consume it. With CAPS on, SHIFT inverts case for that next English letter (XOR behavior).
- `COPY` copies the full text buffer, including newlines and Arabic characters. On desktop it uses the OS clipboard. On a remote Streamlit deployment, the browser code-block copy button is the reliable user clipboard path.

## 📁 Project structure

```
virtual-keyboard/
├── models/
│   └── hand_landmarker.task   # Pretrained MediaPipe hand model
├── src/
│   ├── main.py                # Desktop app: webcam loop and window
│   ├── streamlit_app.py       # Web app: browser webcam over WebRTC
│   ├── pipeline.py            # Per-frame logic shared by both apps
│   ├── clipboard.py           # Cross-platform clipboard helper (stdlib)
│   ├── performance.py         # FPS/processing metrics and periodic logging
│   ├── requirements.txt       # Dependencies for the web app (deploys)
│   ├── hand_tracker.py        # MediaPipe wrapper: landmarks, cursor, pinch
│   └── keyboard.py            # Keyboard layout, modes, key presses, drawing
├── docs/
│   ├── press-mode-plan.md     # Plan for a future "air tap" PRESS mode
│   └── distance-estimation.md # Relative palm-size distance hints and tuning
├── setup.sh                   # Install dependencies with uv
├── run.sh                     # Start the desktop app with uv
├── run_web.sh                 # Start the web app with uv
├── packages.txt               # Linux system libraries for deploys
├── pyproject.toml             # Project and dependency definition
├── uv.lock                    # Locked dependency versions
└── requirements.txt           # Dependencies for plain pip
```

## ⚙️ Configuration

Settings are currently set in code:

| Setting | Where | Default | Effect |
|---|---|---|---|
| Camera resolution | `main.py` | 1280×720 | Requested webcam resolution |
| Keyboard position | `main.py`, `VirtualKeyboard(position_x=…, position_y=…)` | 100, 500 | Left offset and distance from the bottom of the frame |
| Pinch threshold | `hand_tracker.py`, `HandTracker.DEFAULT_PINCH_RATIO` / `is_pinching(threshold=…)` | 0.17 ratio | Max thumb–index distance / hand size (wrist to middle-finger knuckle) that counts as a pinch |
| Reference palm width | `hand_tracker.py`, `HandTracker(reference_palm_width_px=…)` | 120 px | Normal apparent palm width (landmarks 5→17) used for the *relative* distance estimate |
| Distance hint range | `hand_tracker.py`, `min_palm_width_ratio`, `max_palm_width_ratio` | 0.65 / 1.45 | Smoothed palm-width ratio range before "Move closer" / "Move back" hints |
| Depth press/release delta | `hand_tracker.py`, `DEPTH_PRESS_DELTA` / `DEPTH_RELEASE_DELTA` | 0.035 / 0.015 | Forward/release z-delta (normalized MediaPipe units) for DEPTH press hysteresis |
| Depth stable frames | `hand_tracker.py`, `DEPTH_STABLE_FRAMES` | 2 | Frames required to confirm press/release |
| Repeat delay / interval | `keyboard.py`, `initial_delay`, `repeat_interval` | 1.0 s / 0.2 s | Key repeat while pinching |
| Dwell time | `keyboard.py`, `dwell_time` | 0.8 s | How long to hold on a key in DWELL mode |
| Detection confidence | `hand_tracker.py`, `HandTracker(...)` | 0.7 | Lower it if the hand is hard to detect |
| Number of hands | `hand_tracker.py`, `max_hands` | 1 | Only the first hand is used for typing |
| Performance log | `performance.py`, `PerformanceTracker(log_file=…)` | `performance.log` | File for once-per-second FPS/processing summaries |

## 🩺 Troubleshooting

- 📵 **"Could not access webcam"**: another app may be using the camera, or the
  terminal doesn't have camera permission (macOS: System Settings → Privacy
  & Security → Camera).
- ✂️ **The keyboard is cut off**: your camera may not support 1280×720. Lower
  `position_x` / `position_y` in `main.py`.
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
- On remote web deployments, OS clipboard commands copy on the server, not the user's browser; use the Streamlit code-block copy button there.
- The keyboard layout uses fixed pixel positions designed for 1280×720.

## 🗺️ Roadmap

- 👆 **PRESS mode**: type by tapping the index finger in the air. See
  [docs/press-mode-plan.md](docs/press-mode-plan.md).
- 🎯 Calibration for different hand sizes and distances.
- 🔢 Numbers, punctuation and Enter.
- 📈 Cursor smoothing and an FPS / latency display.

## 🧰 Built with

- 🌐 [Streamlit](https://streamlit.io/) and [streamlit-webrtc](https://github.com/whitphx/streamlit-webrtc)
- 🖐️ [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- 👁️ [OpenCV](https://opencv.org/)
- ⚡ [uv](https://docs.astral.sh/uv/)
