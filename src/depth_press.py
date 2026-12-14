"""Turn the fingertip's distance from the camera into "pressed" / "released".

DEPTH mode presses a key when the index fingertip moves toward the
camera, like tapping a key on a real keyboard. The distance comes from
HandTracker.get_fingertip_distance (cm, smaller = closer).

A press is a quick **movement**, not a position:

1. The distance is smoothed over a few frames, to hide jitter.
2. The fingertip must get `press_threshold` cm closer than the farthest
   point of the last `window` seconds. Slowly leaning in (or sitting
   closer) is too slow to count, so no fixed "resting distance" is needed.
3. Once pressed, the fingertip must come back `release_threshold` cm
   from its closest point to release, so one push types one key.

It has no MediaPipe or OpenCV code, so it can be tested without a webcam.
"""

import time
from collections import deque


class DepthReading:
    """The detector's output for one frame."""

    def __init__(
        self,
        push=None,
        pressed=False,
        resting=False,
        progress=0.0,
        distance=None
    ):
        self.push = push          # How much closer the tip just got, in cm
        self.pressed = pressed    # True while the finger is pushed in
        self.resting = resting    # True while the finger isn't moving in
        self.progress = progress  # 0 to 1: how close to a press
        self.distance = distance  # Smoothed tip distance from the camera

    def __repr__(self):
        return (
            f"DepthReading(push={self.push}, pressed={self.pressed}, "
            f"resting={self.resting}, distance={self.distance})"
        )


class DepthPressDetector:

    def __init__(
        self,
        press_threshold=2.0,     # cm closer within the window to press
        release_threshold=1.0,   # cm back from the closest point to release
        rest_threshold=0.6,      # cm: under this the finger is "resting"
        window=0.4,              # s: how quick a push must be
        smoothing=0.5            # Weight of the newest frame (0 to 1)
    ):
        self.press_threshold = press_threshold
        self.release_threshold = release_threshold
        self.rest_threshold = rest_threshold
        self.window = window
        self.smoothing = smoothing

        self.reset()

    def reset(self):
        """Forget everything, e.g. when the hand is lost."""

        self.smoothed = None
        self.recent = deque()  # (time, smoothed distance)
        self.pressed = False
        self.closest = None    # Closest distance during the current press

    def update(self, distance, now=None):
        """Feed the newest fingertip distance (cm), or None if no hand
        was found. Returns a DepthReading."""

        if distance is None:
            self.reset()
            return DepthReading()

        if now is None:
            now = time.monotonic()

        # 1. Smooth the raw value
        if self.smoothed is None:
            self.smoothed = distance
        else:
            self.smoothed += self.smoothing * (distance - self.smoothed)

        # 2. How much closer than the farthest point of the last window
        self.recent.append((now, self.smoothed))
        while self.recent[0][0] < now - self.window:
            self.recent.popleft()

        farthest = max(value for _, value in self.recent)
        push = farthest - self.smoothed

        # 3. Pressed state, with hysteresis
        if self.pressed:
            self.closest = min(self.closest, self.smoothed)
            if self.smoothed > self.closest + self.release_threshold:
                self.pressed = False
                # Measure the next push from here, not from before
                self.recent.clear()
                self.recent.append((now, self.smoothed))
                push = 0.0
        elif push > self.press_threshold:
            self.pressed = True
            self.closest = self.smoothed

        resting = not self.pressed and push < self.rest_threshold
        progress = max(0.0, min(1.0, push / self.press_threshold))

        return DepthReading(
            push=push,
            pressed=self.pressed,
            resting=resting,
            progress=progress,
            distance=self.smoothed
        )
