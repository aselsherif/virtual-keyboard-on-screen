import sys
import types
import unittest
from pathlib import Path

import numpy as np

try:
    import cv2  # noqa: F401
except Exception:
    cv2_stub = types.ModuleType("cv2")
    cv2_stub.FONT_HERSHEY_SIMPLEX = 0
    cv2_stub.FILLED = -1

    def _noop(*args, **kwargs):
        return None

    def _text_size(text, font, scale, thickness):
        return ((len(str(text)) * 10, 10), None)

    cv2_stub.rectangle = _noop
    cv2_stub.putText = _noop
    cv2_stub.getTextSize = _text_size
    cv2_stub.COLOR_BGR2GRAY = 0

    def cvt(frame, code):
        # Return an object exposing mean() for brightness tests.
        if hasattr(frame, "mean"):
            return frame
        return frame

    cv2_stub.cvtColor = cvt
    sys.modules["cv2"] = cv2_stub

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.pipeline import FrameStatusTracker, frame_brightness


class TestHandWarnings(unittest.TestCase):
    def test_no_hand_warning_appears_and_clears(self):
        tracker = FrameStatusTracker(no_hand_on=2, no_hand_off=2)
        # bright frame, no hand
        status = None
        for _ in range(2):
            status = tracker.update(False, 120)
        self.assertTrue(status["no_hand"])
        self.assertFalse(status["low_lighting"])
        # hand returns
        status = tracker.update(True, 120)
        self.assertTrue(status["no_hand"])  # still within off threshold
        status = tracker.update(True, 120)
        self.assertFalse(status["no_hand"])

    def test_dark_frames_trigger_low_light(self):
        tracker = FrameStatusTracker(low_light_on=2, low_light_off=2,
                                     low_light_threshold=50, good_light_threshold=70)
        status = tracker.update(False, 20)
        self.assertFalse(status["low_lighting"])
        status = tracker.update(False, 20)
        self.assertTrue(status["low_lighting"])

    def test_bright_frames_do_not_trigger_low_light_when_tracking_fails(self):
        tracker = FrameStatusTracker(low_light_on=1, no_hand_on=1,
                                     low_light_threshold=50, good_light_threshold=70)
        status = tracker.update(False, 150)
        self.assertFalse(status["low_lighting"])
        self.assertTrue(status["no_hand"])
        self.assertTrue(status["tracking_lost"])

    def test_low_light_does_not_flicker_on_brief_variation(self):
        tracker = FrameStatusTracker(low_light_on=2, low_light_off=2,
                                     low_light_threshold=50, good_light_threshold=70)
        tracker.update(False, 20)
        tracker.update(False, 20)
        self.assertTrue(tracker.update(False, 20)["low_lighting"])
        # brief bright-ish fluctuation in middle band should not clear
        status = tracker.update(False, 60)
        self.assertTrue(status["low_lighting"])
        # sustained bright clears
        tracker.update(True, 120)
        status = tracker.update(True, 120)
        self.assertFalse(status["low_lighting"])

    def test_frame_brightness_uses_grayscale_mean(self):
        # Uniform gray BGR frames: their grayscale mean equals the pixel value.
        dark = np.full((48, 64, 3), 10, dtype=np.uint8)
        bright = np.full((48, 64, 3), 200, dtype=np.uint8)
        self.assertEqual(frame_brightness(dark), 10.0)
        self.assertEqual(frame_brightness(bright), 200.0)


if __name__ == "__main__":
    unittest.main()
