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
  `CAPS` and `MODE` keys.
- 🖐️ **Three ways to press a key**, switchable at any time:
  - 🤏 **PINCH**: point at a key, then pinch your thumb and index finger.
  - ⏳ **DWELL**: hold your finger still on a key until it fills up.
  - 👆 **DEPTH** ⚠️ *experimental, not stable*: point at a key, then push your
    hand toward the camera.
- 🔁 **Key repeat**: keep pinching on a key to type it repeatedly.
- 👀 **Visual feedback**: hand skeleton, fingertip cursor, highlighted key under
  the finger, dwell progress bar and the current mode.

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

Run it from the project root: the model path `models/hand_landmarker.task`
is relative.

🔐 On macOS, the first run asks for camera access for your terminal app. Allow
it, then start the app again.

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

### 👆 DEPTH mode (⚠️ experimental, not stable)

> ⚠️ **Not stable yet.** In testing, presses were weak and unreliable: many
> pushes didn't register, and the readings jump around. Use PINCH or DWELL
> for real typing. DEPTH is kept so it can be improved later.

| Action | Result |
|---|---|
| Point at a key, then quickly push your hand about 3 cm toward the camera | A yellow bar fills the key as you push; at 2 cm closer the key is typed |
| Stay pushed in | Nothing more; each push types once |
| Pull back about 1 cm, then push again | The key is typed again |
| Slowly lean in or sit closer | Nothing: a press has to be quick (within 0.4 s) |

The app measures the fingertip's real distance from the camera every frame
(`cv2.solvePnP` on MediaPipe's 3D hand shape and its on-screen points), so it
works with any hand size and at any distance. The key typed is the one the
finger was on **before** the push, so a push that drifts onto the key below
still types the right key. `Push` (how much closer the fingertip just got)
and `Distance` (from the camera) are shown next to the mode, to help tune
the thresholds.

### 🎛️ Switching modes and other controls

| Control | Action |
|---|---|
| `MODE` key on the virtual keyboard | Cycle PINCH → DWELL → DEPTH |
| `M` on your computer keyboard | Cycle PINCH → DWELL → DEPTH |
| `CAPS` | Toggle upper / lower case (on by default; green when on) |
| `BKSP` | Delete the last character |
| `CLEAR` | Delete all text |
| `SPACE` | Type a space |
| `Q` on your computer keyboard | Quit |

The current mode is shown under the text box.

## 📁 Project structure

```
virtual-keyboard/
├── models/
│   └── hand_landmarker.task   # Pretrained MediaPipe hand model
├── src/
│   ├── main.py                # Webcam loop: capture, detect, draw, display
│   ├── hand_tracker.py        # MediaPipe wrapper: landmarks, cursor, pinch, distance
│   ├── hand_distance.py       # Fingertip distance from the camera (solvePnP)
│   ├── depth_press.py         # Distance -> pressed / released (DEPTH mode)
│   └── keyboard.py            # Keyboard layout, modes, key presses, drawing
├── tests/                     # Unit tests (no webcam needed)
├── docs/
│   └── press-mode-plan.md     # Plan for a future "air tap" PRESS mode
├── setup.sh                   # Install dependencies with uv
├── run.sh                     # Start the app with uv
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
| Pinch threshold | `hand_tracker.py`, `is_pinching(threshold=…)` | 20 px | Max thumb–index distance that counts as a pinch |
| Repeat delay / interval | `keyboard.py`, `initial_delay`, `repeat_interval` | 1.0 s / 0.2 s | Key repeat while pinching |
| Dwell time | `keyboard.py`, `dwell_time` | 0.8 s | How long to hold on a key in DWELL mode |
| Depth press / release | `depth_press.py`, `press_threshold`, `release_threshold` | 2.0 / 1.0 cm | How much closer to press, and how far back to release |
| Depth push speed | `depth_press.py`, `window` | 0.4 s | The push must happen within this time; slower movement is ignored |
| Depth smoothing | `depth_press.py`, `smoothing` | 0.5 | Higher reacts faster but is noisier |
| Detection confidence | `hand_tracker.py`, `HandTracker(...)` | 0.7 | Lower it if the hand is hard to detect |
| Number of hands | `hand_tracker.py`, `max_hands` | 1 | Only the first hand is used for typing |

## 🩺 Troubleshooting

- 📵 **"Could not access webcam"**: another app may be using the camera, or the
  terminal doesn't have camera permission (macOS: System Settings → Privacy
  & Security → Camera).
- ✂️ **The keyboard is cut off**: your camera may not support 1280×720. Lower
  `position_x` / `position_y` in `main.py`.
- 🤏 **Pinches are not detected, or fire too easily**: the pinch threshold is in
  pixels, so it depends on how far your hand is from the camera. Move closer
  or farther, or adjust `threshold` in `is_pinching`.
- 👆 **DEPTH presses are missed, or fire while just pointing**: watch the
  `Push` value next to the mode while you push, then lower or raise
  `press_threshold` in `depth_press.py`.
- 🙈 **Hand not detected**: use even lighting, keep your whole hand in the
  frame, and avoid busy backgrounds.

## ⚠️ Known limitations

- DEPTH mode is experimental and not stable: a single webcam can only
  estimate depth, so presses are weak and often missed.
- The pinch threshold is a fixed pixel distance, so it depends on hand size
  and distance from the camera.
- There is no calibration step yet.
- The keyboard has letters only (no numbers, punctuation or Enter).
- Typed text appears in the app window only; it is not sent to other apps.
- The keyboard layout uses fixed pixel positions designed for 1280×720.

## 🗺️ Roadmap

- 👆 **PRESS mode**: type by tapping the index finger in the air. See
  [docs/press-mode-plan.md](docs/press-mode-plan.md).
- 🎯 Calibration for different hand sizes and distances.
- 🔢 Numbers, punctuation and Enter.
- 📈 Cursor smoothing and an FPS / latency display.

## 🧪 Tests

```bash
uv run python -m unittest discover tests
```

## 🧰 Built with

- 🖐️ [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- 👁️ [OpenCV](https://opencv.org/)
- ⚡ [uv](https://docs.astral.sh/uv/)
