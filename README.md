# ⌨️ Virtual Keyboard ✋

Type without touching anything: a keyboard is drawn over your webcam video, and
you press its keys with your hand.

[MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
finds 21 points on your hand in every frame, and the app works out which key you
point at and when you press it. It runs as a **desktop app** or as a
**web app** (Streamlit), with the same keyboard code.

**🌐 Try it online: https://virtual-keyboard-on-screen.streamlit.app/**

## ✨ Features

- English and Arabic layouts, and a numpad
- Three ways to press a key: **PINCH**, **DWELL** and **DEPTH**
- Hand gestures to show and hide the keyboard, and to move the text cursor
- Copy, clear and settings buttons
- Warnings for no hand, low light, or a hand too near or too far
- Live speed metrics

## 🚀 Getting started

You need a webcam, **Python 3.13** or newer, and
[uv](https://docs.astral.sh/uv/) (recommended) or `pip`. The hand model is
included.

| | With uv | Without uv |
|---|---|---|
| Install | `./setup.sh` | `pip install -r requirements.txt` |
| Desktop app | `./run.sh` | `python app.py` |
| Web app | `./run_web.sh` | `streamlit run app.py` |

- **Desktop:** on macOS, the first run asks for camera access for your terminal.
  Allow it, then start the app again.
- **Web:** open http://localhost:8501 (or the online version above), wait for **Ready** and press
  **Start Camera**. The first visit downloads about 31 MB; later visits use the
  browser's cache. The video never leaves your browser.

## ✍️ How to use it

Hold one hand up about an arm's length from the camera. The keyboard starts
hidden: show it with a gesture, the keyboard button on the right edge, or by
pressing the text box. Then point at a key with your index finger and press it.

### Pressing a key

| Mode | Press | Press the same key again |
|---|---|---|
| 🤏 **PINCH** (default) | Pinch your thumb and index finger | Open your fingers and pinch again after 0.2 s, or keep pinching to repeat |
| ⏳ **DWELL** | Hold still on the key for 0.8 s | Move off the key and back |
| 👆 **DEPTH** (experimental) | Move your finger toward the camera | Pull back, then move forward again |

### Gestures

| Gesture | Result |
|---|---|
| Two open palms facing the screen, for 0.5 s | Shows the keyboard |
| Thumb up with either hand, for 0.5 s | Confirms the open window (**DONE** in the settings, **QUIT** when closing the app). With no window open, hides the keyboard |
| Only the index finger open, pointing at the text box | The text cursor follows your finger. Open your hand to leave it there |

### Shortcuts on your computer's keyboard

| Key | Action |
|---|---|
| `M` | Switch mode |
| `L` | Switch between English and Arabic |
| `S` | Open the settings |
| `Enter` | Close the settings |
| `Q` | Quit (desktop) or stop the camera (web) |

In the settings you can change the mode and the dwell time, and turn the metrics
and the open palms and thumb up gestures on or off. They reset when the app restarts.

`CAPS` switches to capital letters, and stays on until you press it again.

## ☁️ Deploy to Streamlit Community Cloud

Create an app from this repository with main file **`app.py`**, and pick
**Python 3.13** under **Advanced settings**. No secrets or system packages are
needed.

## 📁 Project structure

```
app.py               # Starts both apps
src/
├── desktop/         # Webcam loop and window
├── streamlit/       # Streamlit page, and the web page that runs in the browser
└── shared/          # Hand tracking, keyboard, drawing and metrics (both apps)
models/              # MediaPipe hand model
tests/               # Unit tests, no webcam needed
docs/                # Guides and plans
```

Run the tests with:

```bash
uv run python -m unittest discover -s tests
```

## 📚 Documentation

| Guide | What it covers |
|---|---|
| [Architecture](docs/architecture.md) | The parts of the app and how data flows. **Start here** |
| [Frame flow](docs/frame-flow.md) | What happens to each frame, step by step |
| [Metrics](docs/metrics.md) | How each number and limit is calculated |
| [Web app](docs/browser-deployment-options.md) | Why the web app runs in the browser |
| [Distance estimation](docs/distance-estimation.md) | The "Move closer / Move back" hints |
| [PRESS mode plan](docs/press-mode-plan.md) | A planned mode: tapping in the air |
| [Contributions](CONTRIBUTION.md) | Who built what |

## 🩺 Troubleshooting

- **The camera doesn't start:** close other apps that use it, and check the
  camera permission for your terminal (desktop) or browser (web). Browsers only
  allow the camera on `localhost` or HTTPS.
- **I can't see the keyboard:** it starts hidden. Show two open palms, or press
  the keyboard button or the text box.
- **The keyboard hides by itself:** a thumb up hides it. Turn off
  **Hand gestures** in the settings.
- **The hand isn't detected:** use even lighting, keep your whole hand in view
  and avoid busy backgrounds.
- **Pinches are missed, or fire too easily:** change `DEFAULT_PINCH_RATIO` in
  `src/shared/hand_tracker.py`. A higher value makes pinching easier; keep it
  below `PINCH_RELEASE_RATIO`.
- **One pinch types twice, or fast pinches are ignored:** after each press, new
  pinches are ignored for 0.2 s. Change `pinch_stall_time` in
  `src/shared/keyboard.py`.
