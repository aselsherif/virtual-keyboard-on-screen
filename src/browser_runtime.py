"""Run the keyboard on hand landmarks detected in the browser.

In both browser prototypes, MediaPipe's JavaScript build finds the hands in
the user's browser. This module takes those landmarks and runs them through
the same Python code as the desktop app (``process_frame``):

- Option 1 (web/option1-pyodide): this module runs in the browser too,
  inside Pyodide.
- Option 2 (web/option2-websocket): this module runs on the server, and the
  landmarks arrive over a WebSocket (web_server.py).

The landmarks JavaScript sends are plain data, one dict per hand::

    {"handedness": "Left", "score": 0.98, "landmarks": [[x, y, z], ...21]}

detected on the *unmirrored* camera image.
"""

import json

# Imported here, not on first use: Streamlit drops changed modules from
# sys.modules when the app's files change, and a late import would then
# patch fresh copies of keyboard/pipeline while frames still run through
# the ones already loaded (and nothing would be recorded).
from draw_recorder import DrawRecorder
from hand_tracker import HandTracker
from keyboard import VirtualKeyboard
from performance import PerformanceTracker
from pipeline import FrameStatusTracker, process_frame

# The keyboard is laid out in pixels for a 1280 px wide frame
FRAME_WIDTH = 1280

ACTIONS = ("toggle_keyboard", "toggle_mode", "toggle_language", "copy", "clear", "settings")


class Landmark:
    __slots__ = ("x", "y", "z")

    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z


class Category:
    __slots__ = ("category_name", "score")

    def __init__(self, category_name, score):
        self.category_name = category_name
        self.score = score


class HandResults:
    """Shaped like MediaPipe's Python ``HandLandmarkerResult``."""

    def __init__(self, hand_landmarks, handedness):
        self.hand_landmarks = hand_landmarks
        self.handedness = handedness
        self.hand_world_landmarks = []


def results_from_hands(hands):
    """Browser landmarks -> a result the Python code can read.

    The Python app detects on the mirrored frame. JavaScript detects on the
    camera image as it is, so mirror x and swap Left/Right to match:
    MediaPipe labels hands assuming a mirrored (selfie) image.
    """
    swap = {"Left": "Right", "Right": "Left"}
    hand_landmarks = []
    handedness = []
    for hand in hands or []:
        hand_landmarks.append(
            [Landmark(1.0 - float(x), float(y), float(z))
             for x, y, z in hand["landmarks"]]
        )
        label = hand.get("handedness", "")
        handedness.append(
            [Category(swap.get(label, label), float(hand.get("score", 0.0)))]
        )
    return HandResults(hand_landmarks, handedness)


class BrowserHandTracker(HandTracker):
    """A HandTracker fed with landmarks instead of running MediaPipe."""

    def _create_landmarker(self, *args, **kwargs):
        return None

    def set_hands(self, hands):
        self._pending_results = results_from_hands(hands)

    def detect(self, frame, timestamp_ms):
        results = getattr(self, "_pending_results", None) or HandResults([], [])
        self._pending_results = None
        self.order_primary_first(results)
        return results

    def close(self):
        pass


class BrowserKeyboard(VirtualKeyboard):
    """Copies to the user's browser clipboard instead of the machine's."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.clipboard_outbox = []

    def copy_typed_text(self):
        # JavaScript picks this up with the frame's state and copies it
        self.clipboard_outbox.append(self.typed_text)
        self.set_copy_feedback("Copied!")
        return True


class BrowserSession:
    """One user's keyboard: tracker, keyboard, status and metrics."""

    def __init__(self, log_file=None):
        self.tracker = BrowserHandTracker(mark_pinch=True)
        self.keyboard = BrowserKeyboard(show_quit_key=False)
        self.status_tracker = FrameStatusTracker()
        self.metrics = PerformanceTracker(log_file=log_file)
        self._recorder = None

    def _run(self, frame):
        return process_frame(
            frame,
            self.tracker,
            self.keyboard,
            status_tracker=self.status_tracker,
            metrics=self.metrics,
        )

    def process_pixels(self, frame_bgr, hands):
        """Draw on the real camera frame with cv2 (desktop-identical)."""
        self.tracker.set_hands(hands)
        return self._run(frame_bgr)

    def process_commands(self, hands, width, height, brightness):
        """Run a frame without pixels; return its drawing as commands."""
        if self._recorder is None:
            self._recorder = DrawRecorder()
        self.tracker.set_hands(hands)
        return self._recorder.record(self._run, width, height, brightness)

    def action(self, name):
        """Buttons on the page (the desktop app's laptop shortcuts)."""
        keyboard = self.keyboard
        if name == "toggle_keyboard":
            keyboard.set_keyboard_visible(not keyboard.keyboard_visible)
        elif name == "toggle_mode":
            keyboard.toggle_mode()
        elif name == "toggle_language":
            keyboard.toggle_language()
        elif name == "copy":
            keyboard.copy_typed_text()
        elif name == "clear":
            keyboard.clear_all()
        elif name == "settings":
            if keyboard.active_modal is None:
                keyboard.open_modal(keyboard.settings_modal)
        else:
            raise ValueError(f"Unknown action: {name}")

    def state(self):
        """What the page shows next to the canvas, plus text to copy."""
        keyboard = self.keyboard
        clipboard = keyboard.clipboard_outbox[-1] if keyboard.clipboard_outbox else None
        keyboard.clipboard_outbox.clear()
        return {
            "text": keyboard.typed_text,
            "mode": keyboard.mode,
            "language": keyboard.language,
            "fps": self.metrics.fps,
            "processing_ms": self.metrics.smoothed_processing_ms,
            "clipboard": clipboard,
        }

    def state_json(self):
        return json.dumps(self.state())
