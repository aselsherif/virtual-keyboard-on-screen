# Architecture

The app turns a webcam into a keyboard: it finds your hand in the video, works
out which key you point at, and types it when you press.

There are **two apps that share the same keyboard code**:

| | Desktop app | Web app (Streamlit) |
|---|---|---|
| Start it with | `python app.py` | `streamlit run app.py` |
| Camera is read by | OpenCV | The browser |
| Hands are found by | MediaPipe for Python | MediaPipe for JavaScript |
| Keyboard code runs in | Normal Python | Python inside the browser (Pyodide) |
| Result is shown in | A window | A web page |

## The parts

```mermaid
flowchart TD
    APP["app.py<br/>entry point for both apps"]
    APP -->|"python app.py"| DESK["src/desktop<br/>webcam loop and window"]
    APP -->|"streamlit run app.py"| WEB["src/streamlit<br/>Streamlit page and browser code"]
    DESK --> SHARED["src/shared<br/>hand measurements, keyboard, drawing, metrics"]
    WEB --> SHARED
    MODEL[("models/<br/>hand_landmarker.task")] --> DESK
    MODEL --> WEB
```

| File in `src/shared` | Its job |
|---|---|
| `pipeline.py` | Runs one frame from start to end, by calling the files below |
| `hand_tracker.py` | Finds the hand (desktop) and measures it: fingertip, pinch, distance, gestures |
| `keyboard.py` | Keys, modes, typed text, and drawing the keyboard |
| `modal.py` | The settings and "Close the app?" windows |
| `performance.py` | FPS and processing time |
| `drawing.py`, `clipboard.py` | Small helpers for drawing and copying |

## The flow of data

Both apps follow the same path. Each step makes the data smaller and more
useful.

```mermaid
flowchart LR
    A["Camera image"] --> B["21 points<br/>per hand"]
    B --> C["Finger position<br/>and pinch"]
    C --> D["Key under<br/>the finger"]
    D --> E["Typed text"]
    E --> F["Picture on<br/>the screen"]
```

1. **Camera image:** one picture from the webcam, called a *frame*.
2. **21 points:** MediaPipe marks 21 points on each hand, such as the
   fingertips, the knuckles and the wrist. These are called *landmarks*.
3. **Finger position and pinch:** simple maths on those points.
4. **Key under the finger:** the app checks which key's box contains the index
   fingertip.
5. **Typed text:** if the key is pressed, its letter is added to the text.
6. **Picture:** the keyboard, the text and the hand are drawn over the video.

The typed text, the current mode and the settings are kept in memory between
frames. They are lost when you close the app or the browser tab.

## How the Streamlit app works

The main idea: **Streamlit only delivers the files. All the work happens in the
user's browser.** The video is never sent to the server.

### Opening the page

```mermaid
flowchart TD
    A["User opens the app"] --> B["Streamlit shows ui.py<br/>a title and a frame"]
    B --> C["The frame loads the keyboard page<br/>web/index.html and app.js"]
    C --> D["Load Pyodide<br/>Python for the browser"]
    D --> E["Load NumPy and OpenCV"]
    E --> F["Download our Python files<br/>from src/"]
    F --> G["Load MediaPipe and the hand model"]
    G --> H["Ready: Start Camera is enabled"]
```

### While the camera is on

```mermaid
flowchart TD
    S["User presses Start Camera"] --> P{"Camera<br/>allowed?"}
    P -->|No| X["Show an error message"]
    P -->|Yes| V["Get a new video frame"]
    V --> M["JavaScript: MediaPipe finds the hands"]
    M -->|"hand points"| Y["Python: the keyboard code<br/>decides what to type and draw"]
    Y -->|"drawing commands"| W["JavaScript: draw the video<br/>and the keyboard on the page"]
    W --> Q{"Stop Camera<br/>pressed?"}
    Q -->|No| V
    Q -->|Yes| Z["Turn the camera off<br/>and keep the text"]
```

### Who does what

| File in `src/streamlit` | Its job |
|---|---|
| `ui.py` | The Streamlit page: a title and a frame holding the keyboard page |
| `web/app.js` | Loads everything, starts and stops the camera, runs the loop, shows the metrics |
| `web/hands.js` | Opens the camera and runs MediaPipe |
| `browser_runtime.py` | Passes the hand points from JavaScript to the shared Python code |
| `draw_recorder.py` | Turns Python's drawing calls into a list of commands |
| `web/canvas_ops.js` | Draws those commands on the page |

Why use drawing commands? Copying a full picture between JavaScript and Python
for every frame is slow. A short list such as "rectangle here, text there" is
much faster.

## Read next

- [frame-flow.md](frame-flow.md): what happens to one frame, step by step
- [metrics.md](metrics.md): how the numbers on the screen are calculated
- [browser-deployment-options.md](browser-deployment-options.md): why the web
  app runs in the browser
