# What happens to each frame

A video is a series of pictures called **frames**. The app handles one frame at
a time, and repeats the same steps for every frame.

```mermaid
flowchart LR
    I["INPUT<br/>one camera frame"] --> C["CALCULATION<br/>find the hand, pick the key,<br/>decide if it is pressed"]
    C --> O["OUTPUT<br/>typed text and<br/>the drawn picture"]
    O -->|"next frame"| I
```

The calculation lives in `process_frame()` in `src/shared/pipeline.py`. Both
apps use it.

## 1. Input: from the camera to hand points

The two apps start differently but end with the same thing: **21 points per
hand**, as if you were looking in a mirror.

```mermaid
flowchart TD
    subgraph Desktop
        D1["OpenCV reads a frame"] --> D2["Mirror the picture"]
        D2 --> D3["MediaPipe for Python<br/>finds the hands"]
    end
    subgraph Web
        W1["Browser gives a frame"] --> W2["MediaPipe for JavaScript<br/>finds the hands"]
        W2 --> W3["Mirror the points"]
    end
    D3 --> R["21 points per hand"]
    W3 --> R
```

Each point has `x` and `y` (where it is in the picture, from 0 to 1) and `z`
(how close it is to the camera, compared with the wrist).

## 2. Calculation: from hand points to a key press

```mermaid
flowchart TD
    A["21 points per hand"] --> B["Check the show / hide gestures<br/>two open palms, or a right fist"]
    B --> C["Update the warnings<br/>no hand, low lighting"]
    C --> D["Find the index fingertip<br/>in pixels"]
    D --> E["Find the key under the fingertip"]
    E --> P["Only the index finger open, over the text box?<br/>Move the text cursor to it"]
    P --> F["Measure the pinch, the distance<br/>and, in DEPTH mode, the depth"]
    F --> G{"Is the key pressed?<br/>depends on the mode"}
    G -->|Yes| H["Do the key's action<br/>type a letter, delete, open settings"]
    G -->|No| I["Change nothing"]
```

If no hand is found, there is no fingertip and no key, so nothing is typed.
The frame is still drawn.

### How a press is decided

```mermaid
flowchart TD
    K["Finger is on a key"] --> M{"Which mode?"}
    M -->|PINCH| P{"Thumb and index finger<br/>close together?"}
    M -->|DWELL| W{"On the same key<br/>for 0.8 seconds?"}
    M -->|DEPTH| Z{"Finger moved toward<br/>the camera?"}
    P -->|Yes| T["Press the key"]
    W -->|Yes| T
    Z -->|Yes| T
```

If the answer is no, nothing is typed and the app checks again on the next
frame.

A press must not type the same letter on every frame, so each mode has a rule:

| Mode | To press the same key again |
|---|---|
| PINCH | Open your fingers and pinch again. Or keep pinching: most keys repeat after 1 second, then every 0.2 seconds |
| DWELL | Move off the key and come back |
| DEPTH | Move your finger back, then forward again |

After the keyboard appears, or a settings window opens or closes, the app also
waits for you to release first. This stops a key that just appeared under your
finger from being pressed by accident.

## 3. Output: from the result to the screen

Things are drawn in this order. Later items appear on top of earlier ones.

```mermaid
flowchart TD
    A["Text box with the typed text"] --> B["Keyboard, buttons<br/>and any open window"]
    B --> C["Hand lines and points,<br/>and the fingertip cursor"]
    C --> D["Mode and warnings<br/>bottom right"]
    D --> E["Stop the timer<br/>and update the metrics"]
    E --> F["Metrics bar<br/>bottom left"]
    F --> G{"Which app?"}
    G -->|Desktop| H["Show the picture in the window"]
    G -->|Web| I["JavaScript draws the video<br/>and the keyboard on the page"]
```

## One example

You are in PINCH mode, pointing at **H**, and you pinch:

1. The camera gives a frame.
2. MediaPipe returns 21 points for your hand.
3. The index fingertip is at `x = 0.5`, `y = 0.6`. On a 1280×720 picture that
   is pixel (640, 432).
4. That pixel is inside the **H** key.
5. The pinch value is 0.12. That is below the limit of 0.17, so it counts as a
   pinch.
6. `h` is added to the text, and the key is drawn in yellow for a moment.
7. The picture is shown, and the app moves on to the next frame.

## Where to look in the code

| Step | Code |
|---|---|
| Desktop loop | `main()` in `src/desktop/webcam.py` |
| Web loop | `processFrame()` in `src/streamlit/web/app.js` |
| All the steps in order | `process_frame()` in `src/shared/pipeline.py` |
| Hand measurements | `src/shared/hand_tracker.py` |
| Press rules and typing | `update()` and `handle_key_action()` in `src/shared/keyboard.py` |

How each measurement is calculated: [metrics.md](metrics.md).
