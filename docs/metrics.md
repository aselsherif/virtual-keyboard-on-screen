# How the metrics are calculated

The app shows two kinds of numbers:

- **Speed:** is the app fast enough? (FPS, processing time)
- **Hand:** what is the hand doing? (pinch, distance, depth, warnings)

## One idea to know first: smoothing

Raw numbers jump around on every frame and are hard to read. So the app often
mixes a little of the **new** value with a lot of the **old** one:

```
shown value = 10% of the new value + 90% of the old value
```

Example: the app shows 30 FPS and one frame measures 25.
`0.1 × 25 + 0.9 × 30 = 29.5`. The number moves slowly instead of jumping.

This is called an *exponential moving average*. The percentage differs between
metrics, but the idea is the same.

## Speed metrics

### FPS (frames per second)

**How many frames the app handles in one second.** Higher is smoother.

```
FPS = 1 / time between two frames
```

Example: frames start 0.04 seconds apart, so `1 / 0.04 = 25 FPS`.

The result is smoothed (10% new, 90% old). Two cases are skipped because they
would give a misleading number:

- the first 3 frames, while the app is warming up
- gaps longer than 1 second, such as a hidden browser tab

### Processing time

**How long the app works on one frame**, in milliseconds (1000 ms = 1 second).
Lower is better.

```mermaid
flowchart LR
    A["Frame arrives<br/>start the timer"] --> B["Calculate<br/>and draw"]
    B --> C["Stop the timer"]
    C --> D["Draw the<br/>metrics bar"]
```

```
processing time = stop time - start time
```

It shows the latest frame without smoothing. Waiting for the camera and drawing
the metrics bar are not counted.

**What is a good value?** A 30 FPS camera sends a frame every
`1000 / 30 = 33 ms`. If the work takes less than that, the app keeps up.

> **Desktop and web are not the same here.** On the desktop, this time includes
> finding the hand. In the web app, JavaScript finds the hand before Python
> starts, so the number is much smaller. To judge the web app's speed, use
> *Time per frame* below.

### The web app's Performance panel

The panel under the video times each part of a frame:

```mermaid
flowchart LR
    A["Hand tracking<br/>MediaPipe"] --> B["Keyboard logic<br/>Python"]
    B --> C["Drawing<br/>video and keyboard"]
```

| Metric | Meaning |
|---|---|
| Frame rate | Number of frames drawn in the last second (a simple count) |
| Time per frame | Hand tracking + keyboard logic + drawing |
| Colored bar | The same three parts, compared with the 33 ms a 30 FPS camera allows |
| Hand tracking runs on | GPU (fast) or CPU (the fallback) |
| Loaded in | Seconds needed to load Python, the libraries and the model |

The three times are smoothed (10% new, 90% old), and the first 5 frames are
skipped. *Frame rate* can differ a little from the *FPS* on the video, because
one is a count and the other is a smoothed value.

## Hand metrics

These use the 21 points that MediaPipe finds on the hand. Only a few of them
are needed:

| Point | Where it is |
|---|---|
| 0 | Wrist |
| 4 | Tip of the thumb |
| 8 | Tip of the index finger |
| 5, 9, 17 | Knuckles of the index, middle and little finger |

### Pinch

**How close the thumb and index finger are, compared with the size of the hand.**

```
pinch = distance(thumb tip, index tip) / hand size
hand size = distance(wrist, middle knuckle)
```

If the result is **below 0.17**, it counts as a pinch. The screen shows both
numbers, for example `Pinch: 0.12 / 0.17`.

Three rules stop a shaky pinch from typing extra letters:

- **Two limits:** the pinch starts below 0.17 but ends only above 0.21.
- **Stall:** after a press, new pinches are ignored for 0.5 s. The key stays lit
  until then.
- **One pinch, one key:** sliding to another key while pinching types nothing.

| Fingers | Finger gap | Hand size | Pinch | Result |
|---|---|---|---|---|
| Closed | 20 px | 160 px | 0.125 | Pinch |
| Open | 60 px | 160 px | 0.375 | No pinch |

**Why divide by the hand size?** When you move away from the camera, everything
looks smaller, including the gap between your fingers. Dividing cancels that
out, so a pinch works the same near and far.

### Distance from the camera

**Is the hand too near or too far?** A hand looks smaller when it is far away,
so the app uses two sizes: the width of the palm (point 5 to point 17) and its
length (point 0 to point 9).

```
distance ratio = the larger of (palm width / 120 px) and (palm length / 175 px)
```

120 px and 175 px are typical sizes about 57 cm from the camera
([how they were checked](distance-estimation.md#where-120-px-and-175-px-come-from)).
Turning the hand makes one of them look smaller, so the app trusts the larger
result.

| Ratio | Message |
|---|---|
| Below 0.65 | Move closer |
| 0.65 to 1.45 | No message |
| Above 1.45 | Move back |

Example: the palm is 70 px wide and 100 px long. `70 / 120 = 0.58` and
`100 / 175 = 0.57`, so the app says *Move closer*. If it were 70 px wide but
175 px long, the hand is only turned sideways, and there is no message.

The ratio is smoothed (25% new, 75% old). To stop the message from
blinking at the limit, it only goes away once you are a little past it: at 0.73
for *Move closer*, and at 1.37 for *Move back*.

This is an estimate, not centimeters. People's hands have different sizes.

### Depth (DEPTH mode only)

**How far the index finger moved toward the camera.** MediaPipe gives the
fingertip a `z` value, which gets smaller as the finger moves closer.

```
movement = resting z - current z
```

```mermaid
flowchart LR
    A["Remember the<br/>resting position"] --> B{"Movement is<br/>0.035 or more<br/>for 2 frames?"}
    B -->|No| A
    B -->|Yes| C["Press the key once"]
    C --> D{"Movement is<br/>0.015 or less<br/>for 2 frames?"}
    D -->|No| D
    D -->|Yes| A
```

Example: the resting `z` is -0.05 and the finger moves to -0.09. The movement
is `-0.05 - (-0.09) = 0.04`, which is enough to press.

### Warnings

A single bad frame should not show a warning, so the app waits for several
frames in a row.

| Warning | Appears when | Goes away when |
|---|---|---|
| No hand detected | No hand for 5 frames | A hand is seen for 2 frames |
| Low lighting | Brightness below 55 for 4 frames | Brightness 70 or more for 6 frames |

**Brightness** is the average of all the pixels in gray, from 0 (black) to 255
(white).

## The log file

The desktop app also writes a summary to `performance.log` about once per
second:

| Field | Meaning |
|---|---|
| `window_seconds` | How much time this line covers |
| `frames` | Frames handled in that time |
| `fps_ema` | The smoothed FPS, as shown on the screen |
| `fps_window` | The average FPS in that time |
| `processing_ms_last` / `avg` / `min` / `max` | The latest, average, fastest and slowest processing time |

The web app doesn't write a log. Use its Performance panel instead.

## Where to look in the code

| Metric | Code |
|---|---|
| FPS, processing time, log | `src/shared/performance.py` |
| Pinch, distance, depth | `src/shared/hand_tracker.py` |
| Warnings | `FrameStatusTracker` in `src/shared/pipeline.py` |
| Performance panel | `showMetrics()` in `src/streamlit/web/app.js` |
