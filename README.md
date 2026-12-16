# Virtual Keyboard

![Python](https://img.shields.io/badge/python-3.13%2B-blue)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Hand%20Landmarker-orange)
![OpenCV](https://img.shields.io/badge/OpenCV-enabled-green)
![Streamlit](https://img.shields.io/badge/Streamlit-web%20app-red)

Type without touching anything. A keyboard is drawn over your webcam feed, and you type by pointing at keys with your index finger and using simple hand gestures.

The app uses Google's pretrained **MediaPipe Hand Landmarker** model to locate 21 points on your hand in every frame, and **OpenCV** to read the webcam and draw the keyboard. No custom dataset or training is required.

<!-- Add a demo GIF or screenshot here, e.g. ![Demo](docs/demo.gif) -->

## Table of Contents

- [Features](#features)
- [How It Works](#how-it-works)
- [Requirements](#requirements)
- [Setup](#setup)
- [Running](#running)
- [Web Version (Streamlit)](#web-version-streamlit)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Built With](#built-with)
- [License](#license)

## Features

- **Real-time hand tracking** from a regular webcam, using the bundled MediaPipe model.
- **On-screen QWERTY keyboard** with `SPACE`, `BKSP` (backspace), `CLEAR`, `CAPS` and `MODE` keys.
- **Two ways to press a key**, switchable at any time:
  - **PINCH:** point at a key, then pinch your thumb and index finger together.
  - **DWELL:** hold your finger still on a key until it fills up.
- **Key repeat:** keep pinching on a key to type it repeatedly.
- **Visual feedback:** hand skeleton, fingertip cursor, highlighted key under the finger, dwell progress bar and the current mode.
- **Desktop and web versions** sharing the same per-frame logic.

## How It Works

```
Webcam frame -> mirror -> MediaPipe Hand Landmarker -> 21 hand landmarks
                                                          |
                   +--------------------------------------+
                   v                                      v
       index fingertip (landmark 8)          thumb tip (4) <-> index tip (8)
         = cursor position                     distance = pinch
                   |                                      |
                   v                                      v
        key under the cursor  ------>  activation mode (PINCH / DWELL)
                                                          |
                                                          v
                                         key pressed -> typed text
```

1. **Capture:** OpenCV reads the webcam at 1280x720 and mirrors the image, so moving your hand right moves the cursor right.
2. **Detect:** MediaPipe finds the hand and returns 21 landmarks (wrist, knuckles, finger joints and fingertips).
3. **Point:** the index fingertip (landmark 8) is the cursor. The key whose rectangle contains it is the hovered key.
4. **Press:** depending on the mode, a pinch or a short hold presses the hovered key.
5. **Draw:** the keyboard, hand, cursor and typed text are drawn on the frame and displayed.

## Requirements

- macOS, Linux or Windows with a webcam
- Python **3.13** or newer
- [uv](https://docs.astral.sh/uv/) (recommended), or `pip`

Dependencies are installed automatically: `mediapipe`, `opencv-python`, `numpy`, `pygame`.

The hand model (`models/hand_landmarker.task`) is already included in the repository.

## Setup

**With uv (recommended):**

```bash
./setup.sh
```

This checks that uv is installed and runs `uv sync` to create the virtual environment and install dependencies.

**Without uv:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running

```bash
./run.sh
```

Or, without uv (from the project root, with the virtual environment active):

```bash
python src/main.py
```

The model path is resolved from the source files, so the app can be started from any folder.

> **macOS:** the first run asks for camera access for your terminal app. Allow it, then start the app again.

## Web Version (Streamlit)

The same keyboard also runs in the browser. Your browser streams the webcam to a Streamlit app using WebRTC (`streamlit-webrtc`). Each frame goes through the same code as the desktop app (`src/pipeline.py`), and the processed frame is streamed back.

### Run Locally

```bash
uv sync --extra web
./run_web.sh
```

Open [http://localhost:8501](http://localhost:8501), press **START** and allow camera access. Browsers only allow camera access on `localhost` or over HTTPS.

**Differences from the desktop app:**

| Desktop                          | Web                                                                  |
| -------------------------------- | -------------------------------------------------------------------- |
| `M` / `L` on the laptop keyboard | **Toggle PINCH / DWELL** / **Toggle EN / AR** buttons in the sidebar |
| `X (Q)` key and `Q` to quit      | Hidden; close the tab or press **STOP**                              |
| Text shown only on the video     | Also shown under the video, with a copy button                       |

Browsers often send 640x480 video. The app scales every frame to 1280 px wide, because the keyboard layout is defined in pixels for that width.

### Deploy (Streamlit Community Cloud)

1. Push the branch to GitHub and create an app with **main file `src/streamlit_app.py`**. Under **Advanced settings**, select **Python 3.13** (the default is 3.12, which this project does not support).
2. Dependencies are read from `src/requirements.txt` (next to the entry point). System libraries required by OpenCV on Linux come from `packages.txt`.
3. **Add a TURN server.** On localhost the browser connects to the app directly, but on most deployed networks this is blocked and the video stays black. Get TURN credentials from a provider (Twilio, Metered, etc.) and add them to the app's **Secrets**, following the format in `.streamlit/secrets.toml.example`.

Every frame travels from the browser to the server and back, so expect some lag on a free host. DWELL mode copes with latency better than PINCH with key repeat.

## Usage

Hold one hand up in front of the camera, palm facing it, about an arm's length away. Move your index finger over the keyboard; the key under it turns yellow.

### PINCH Mode (default)

| Action                                                         | Result                              |
| -------------------------------------------------------------- | ----------------------------------- |
| Point at a key, then pinch thumb and index fingertips together | Types the key once                  |
| Keep pinching on the same key                                  | Repeats after 1 s, then every 0.2 s |
| Release the pinch                                              | Stops                               |

### DWELL Mode

| Action                    | Result                                                   |
| ------------------------- | -------------------------------------------------------- |
| Hold your finger on a key | A yellow bar fills the key; after 0.8 s the key is typed |
| Stay on the same key      | Nothing more; each key types once                        |
| Move off the key and back | The key can be typed again                               |

### Controls

| Control                            | Action                                                   |
| ---------------------------------- | -------------------------------------------------------- |
| `MODE` key on the virtual keyboard | Switch between PINCH and DWELL                           |
| `M` on your computer keyboard      | Switch between PINCH and DWELL                           |
| `CAPS`                             | Toggle upper / lower case (on by default; green when on) |
| `BKSP`                             | Delete the last character                                |
| `CLEAR`                            | Delete all text                                          |
| `SPACE`                            | Type a space                                             |
| `Q` on your computer keyboard      | Quit                                                     |

The current mode is shown under the text box.

## Project Structure

```
virtual-keyboard-on-screen/
├── models/
│   └── hand_landmarker.task   # Pretrained MediaPipe hand model
├── src/
│   ├── main.py                # Desktop app: webcam loop and window
│   ├── streamlit_app.py       # Web app: browser webcam over WebRTC
│   ├── pipeline.py            # Per-frame logic shared by both apps
│   ├── requirements.txt       # Dependencies for the web app (deployment)
│   ├── hand_tracker.py        # MediaPipe wrapper: landmarks, cursor, pinch
│   └── keyboard.py            # Keyboard layout, modes, key presses, drawing
├── docs/
│   └── press-mode-plan.md     # Plan for a future "air tap" PRESS mode
├── setup.sh                   # Install dependencies with uv
├── run.sh                     # Start the desktop app with uv
├── run_web.sh                 # Start the web app with uv
├── packages.txt               # Linux system libraries for deployment
├── pyproject.toml             # Project and dependency definition
├── uv.lock                    # Locked dependency versions
└── requirements.txt           # Dependencies for plain pip
```

## Configuration

Settings are currently defined in code:

| Setting                 | Location                                                     | Default       | Effect                                                |
| ----------------------- | ------------------------------------------------------------ | ------------- | ----------------------------------------------------- |
| Camera resolution       | `main.py`                                                    | 1280x720      | Requested webcam resolution                           |
| Keyboard position       | `main.py`, `VirtualKeyboard(position_x=..., position_y=...)` | 100, 500      | Left offset and distance from the bottom of the frame |
| Pinch threshold         | `hand_tracker.py`, `is_pinching(threshold=...)`              | 20 px         | Max thumb-index distance that counts as a pinch       |
| Repeat delay / interval | `keyboard.py`, `initial_delay`, `repeat_interval`            | 1.0 s / 0.2 s | Key repeat while pinching                             |
| Dwell time              | `keyboard.py`, `dwell_time`                                  | 0.8 s         | How long to hold on a key in DWELL mode               |
| Detection confidence    | `hand_tracker.py`, `HandTracker(...)`                        | 0.7           | Lower it if the hand is hard to detect                |
| Number of hands         | `hand_tracker.py`, `max_hands`                               | 1             | Only the first hand is used for typing                |

## Troubleshooting

- **"Could not access webcam":** another app may be using the camera, or the terminal lacks camera permission (macOS: System Settings > Privacy & Security > Camera).
- **The keyboard is cut off:** your camera may not support 1280x720. Lower `position_x` / `position_y` in `main.py`.
- **Pinches are not detected, or trigger too easily:** the threshold is in pixels, so it depends on your distance from the camera. Move closer or farther, or adjust `threshold` in `is_pinching`.
- **Hand not detected:** use even lighting, keep your whole hand in the frame, and avoid busy backgrounds.
- **Black video on the deployed web app:** a TURN server is most likely missing (see [Deploy](#deploy-streamlit-community-cloud)).

## Known Limitations

- The pinch threshold is a fixed pixel distance, so it depends on hand size and distance from the camera.
- There is no calibration step yet.
- The keyboard has letters only (no numbers, punctuation or Enter).
- Typed text appears in the app window only; it is not sent to other applications.
- The keyboard layout uses fixed pixel positions designed for 1280x720.

## Roadmap

- [ ] **PRESS mode:** type by tapping the index finger in the air. See [docs/press-mode-plan.md](docs/press-mode-plan.md).
- [ ] Calibration for different hand sizes and distances.
- [ ] Numbers, punctuation and Enter.
- [ ] Cursor smoothing and an FPS / latency display.

## Built With

- [Streamlit](https://streamlit.io/) and [streamlit-webrtc](https://github.com/whitphx/streamlit-webrtc)
- [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- [OpenCV](https://opencv.org/)
- [uv](https://docs.astral.sh/uv/)

## License

No license has been specified yet. Add a `LICENSE` file (for example MIT) and update this section.

## Author

Maintained by [aselsherif](https://github.com/aselsherif).