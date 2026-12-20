import sys
import types
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared import pipeline


class FakeResults:
    hand_landmarks = []


class FakeTracker:
    DEFAULT_PINCH_RATIO = 0.17

    def detect(self, frame, timestamp_ms):
        return FakeResults()

    def shows_thumb_up(self, results, frame_shape):
        return False

    def update_open_palms(self, results):
        return False

    def update_thumb_up(self, results, frame_shape):
        return False

    def reset_gestures(self):
        return None

    def get_index_finger_position(self, results, frame_shape):
        return None

    def update_pointing(self, results):
        return None

    def get_pinch_ratio(self, results, frame_shape):
        return 0.25

    def update_pinch(self, ratio):
        return False

    def get_depth_state(self):
        return {"available": False, "z": None, "baseline_z": None, "delta": None,
                "pressed": False, "press_event": False, "state": "released"}

    def detect_depth_press(self, results):
        return False, self.get_depth_state()

    def reset_depth_state(self, keep_baseline=False):
        return None

    def get_distance_status(self, results, frame_shape):
        return {"warning": None}

    def draw_landmarks(self, frame, results):
        return frame


class FakeKeyboard:
    PINCH_MODE = "PINCH"
    DWELL_MODE = "DWELL"
    DEPTH_MODE = "DEPTH"

    def __init__(self, mode):
        self.mode = mode
        self.gestures_enabled = False
        self.active_modal = None
        self.show_metrics = True

    def get_hovered_key(self, finger_position, frame_shape):
        return None

    def follow_finger(self, pointing):
        return None

    def update(self, hovered_key, is_pinching=False, is_depth_press=False):
        return None

    def sync_depth_release(self, is_pressed):
        return None

    def draw_text_area(self, frame):
        return None

    def draw(self, frame, hovered_key):
        return None

    def format_depth_debug(self, depth_state):
        return "Depth: z=- d=-"


class TestPinchRatioVisibility(unittest.TestCase):
    def _run(self, mode):
        captured = {}

        def fake_draw_bottom_metrics(frame, texts, margin=20, gap=10, right_limit=None):
            captured["texts"] = list(texts)

        old = pipeline._draw_bottom_metrics
        pipeline._draw_bottom_metrics = fake_draw_bottom_metrics
        try:
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            pipeline.process_frame(frame, FakeTracker(), FakeKeyboard(mode))
        finally:
            pipeline._draw_bottom_metrics = old
        return captured["texts"]

    def test_pinch_ratio_shown_only_in_pinch_mode(self):
        pinch_texts = self._run(FakeKeyboard.PINCH_MODE)
        self.assertTrue(any("Pinch:" in t for t in pinch_texts),
                        f"Expected Pinch metric in PINCH mode, got: {pinch_texts}")

        dwell_texts = self._run(FakeKeyboard.DWELL_MODE)
        self.assertFalse(any("Pinch:" in t for t in dwell_texts),
                         f"Did not expect Pinch metric in DWELL mode, got: {dwell_texts}")

        depth_texts = self._run(FakeKeyboard.DEPTH_MODE)
        self.assertFalse(any("Pinch:" in t for t in depth_texts),
                         f"Did not expect Pinch metric in DEPTH mode, got: {depth_texts}")

    def test_other_metrics_preserved(self):
        for mode in (FakeKeyboard.PINCH_MODE, FakeKeyboard.DWELL_MODE, FakeKeyboard.DEPTH_MODE):
            texts = self._run(mode)
            self.assertTrue(any(t.startswith("FPS:") for t in texts),
                            f"Expected FPS metric in {mode}, got: {texts}")
        depth_texts = self._run(FakeKeyboard.DEPTH_MODE)
        self.assertTrue(any(t.startswith("Depth:") for t in depth_texts),
                        f"Expected Depth metric in DEPTH mode, got: {depth_texts}")


if __name__ == "__main__":
    unittest.main()
