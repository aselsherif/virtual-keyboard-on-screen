import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from src.shared import keyboard as keyboard_module
from src.shared import pipeline
from src.streamlit.browser_runtime import BrowserSession, results_from_hands
from test_hand_size_pinch import make_landmarks


def browser_hand(label="Left", dx=0.0):
    """A hand as JavaScript sends it: plain lists, unmirrored image."""
    return {
        "handedness": label,
        "score": 0.9,
        "landmarks": [[p.x + dx, p.y, p.z] for p in make_landmarks(scale=0.6)],
    }


class ResultsFromHandsTest(unittest.TestCase):

    def test_mirrors_x_and_swaps_handedness(self):
        hand = browser_hand("Left")
        results = results_from_hands([hand])

        tip = results.hand_landmarks[0][8]
        self.assertAlmostEqual(tip.x, 1.0 - hand["landmarks"][8][0])
        self.assertAlmostEqual(tip.y, hand["landmarks"][8][1])
        self.assertEqual(results.handedness[0][0].category_name, "Right")

    def test_no_hands(self):
        results = results_from_hands([])
        self.assertEqual(results.hand_landmarks, [])


class BrowserSessionTest(unittest.TestCase):

    def test_pixels_draws_on_the_frame(self):
        session = BrowserSession(log_file=None)
        frame = np.full((720, 1280, 3), 120, np.uint8)
        out = session.process_pixels(frame, [browser_hand()])
        self.assertEqual(out.shape, (720, 1280, 3))
        self.assertIsNotNone(session.metrics.processing_ms)

    def test_commands_record_drawing_and_restore_cv2(self):
        session = BrowserSession(log_file=None)
        session.keyboard.set_keyboard_visible(True)

        ops = session.process_commands([browser_hand()], 1280, 720, 120.0)

        kinds = {op[0] for op in ops}
        self.assertTrue({"rect", "text", "circle", "line"} <= kinds)
        self.assertIn("blend", kinds)  # the see-through key panel
        # The real cv2 and helpers are back once the frame is done
        self.assertIs(keyboard_module.cv2, cv2)
        self.assertIs(pipeline.cv2, cv2)
        self.assertIs(sys.modules["cv2"], cv2)
        self.assertEqual(pipeline.frame_brightness.__name__, "frame_brightness")

    def test_low_brightness_from_javascript_shows_warning(self):
        session = BrowserSession(log_file=None)
        texts = []
        for _ in range(60):
            ops = session.process_commands([browser_hand()], 1280, 720, 5.0)
            texts = [op[1] for op in ops if op[0] == "text"]
        self.assertTrue(any("lighting" in text.lower() for text in texts))

    def test_copy_goes_to_the_browser(self):
        session = BrowserSession(log_file=None)
        session.keyboard.typed_text = "hello"
        session.action("copy")
        self.assertEqual(session.state()["clipboard"], "hello")
        self.assertIsNone(session.state()["clipboard"])

    def test_settings_shortcuts(self):
        session = BrowserSession(log_file=None)
        session.action("settings")
        self.assertTrue(session.state()["settings_open"])
        session.action("close_settings")
        self.assertFalse(session.state()["settings_open"])

    def test_unknown_action(self):
        with self.assertRaises(ValueError):
            BrowserSession(log_file=None).action("rm -rf")


if __name__ == "__main__":
    unittest.main()
