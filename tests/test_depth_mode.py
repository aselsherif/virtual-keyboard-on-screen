"""DEPTH mode tests. They feed fake distances, so no webcam is needed.

Run with:  uv run python -m unittest discover tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from depth_press import DepthPressDetector, DepthReading  # noqa: E402
from keyboard import VirtualKeyboard  # noqa: E402


def key(label):
    return {"label": label, "x": 0, "y": 0, "width": 60, "height": 60}


A, Z, MODE = key("A"), key("Z"), key(VirtualKeyboard.MODE)


FPS = 30


def feed(detector, distances, start=0.0):
    """Feed one distance per frame at 30 fps; returns the readings."""
    return [
        detector.update(d, now=start + i / FPS)
        for i, d in enumerate(distances)
    ]


def steady(distance, seconds):
    return [distance] * int(seconds * FPS)


def ramp(start, end, seconds):
    frames = int(seconds * FPS)
    return [start + (end - start) * (i + 1) / frames for i in range(frames)]


class DetectorTests(unittest.TestCase):

    def test_quick_push_presses_and_pull_back_releases(self):
        readings = feed(DepthPressDetector(),
                        steady(50, 1) + ramp(50, 47, 0.15) + steady(47, 0.3)
                        + ramp(47, 50, 0.15) + steady(50, 0.5))
        pressed = [r.pressed for r in readings]
        self.assertTrue(any(pressed))
        self.assertFalse(pressed[-1])
        self.assertTrue(readings[-1].resting)
        # One press, not several
        edges = sum(1 for a, b in zip(pressed, pressed[1:]) if b and not a)
        self.assertEqual(edges, 1)

    def test_slow_lean_never_presses(self):
        # 10 cm closer over 5 s: sitting closer, not pressing
        readings = feed(DepthPressDetector(), ramp(60, 50, 5))
        self.assertFalse(any(r.pressed for r in readings))

    def test_small_jitter_never_presses(self):
        jitter = [50 + d for d in [0.4, -0.3, 0.5, -0.5, 0.3, -0.2] * 20]
        readings = feed(DepthPressDetector(), jitter)
        self.assertFalse(any(r.pressed for r in readings))

    def test_staying_in_keeps_one_press(self):
        detector = DepthPressDetector()
        readings = feed(detector, steady(50, 1) + ramp(50, 47, 0.15)
                        + steady(47, 2))
        self.assertTrue(readings[-1].pressed)

    def test_two_pushes_press_twice(self):
        push = steady(50, 0.5) + ramp(50, 47, 0.15) + steady(47, 0.2) \
            + ramp(47, 50, 0.15)
        readings = feed(DepthPressDetector(), push * 2 + steady(50, 0.5))
        pressed = [r.pressed for r in readings]
        edges = sum(1 for a, b in zip(pressed, pressed[1:]) if b and not a)
        self.assertEqual(edges, 2)

    def test_works_near_and_far(self):
        for distance in (35, 80):
            readings = feed(DepthPressDetector(),
                            steady(distance, 1)
                            + ramp(distance, distance - 3, 0.15)
                            + steady(distance - 3, 0.3))
            self.assertTrue(readings[-1].pressed, distance)

    def test_losing_the_hand_resets(self):
        detector = DepthPressDetector()
        feed(detector, steady(50, 1) + ramp(50, 47, 0.15))
        reading = detector.update(None)
        self.assertFalse(reading.pressed)
        self.assertIsNone(reading.distance)
        self.assertIsNone(detector.smoothed)


def resting():
    return DepthReading(push=0.0, pressed=False, resting=True)


def moving():
    return DepthReading(push=1.2, pressed=False, resting=False)


def pushed():
    return DepthReading(push=2.5, pressed=True, resting=False)


class KeyboardDepthTests(unittest.TestCase):

    def setUp(self):
        self.keyboard = VirtualKeyboard()
        while self.keyboard.mode != VirtualKeyboard.DEPTH_MODE:
            self.keyboard.toggle_mode()

    def feed(self, *frames):
        for hovered, depth in frames:
            self.keyboard.update(hovered, False, depth)

    def test_one_push_types_one_key(self):
        self.feed((A, resting()), (A, moving()), (A, pushed()),
                  (A, pushed()), (A, pushed()), (A, resting()))
        self.assertEqual(self.keyboard.typed_text, "a")

    def test_two_pushes_type_twice(self):
        self.feed((A, resting()), (A, pushed()), (A, resting()),
                  (A, pushed()))
        self.assertEqual(self.keyboard.typed_text, "aa")

    def test_push_drifting_to_key_below_types_original_key(self):
        self.feed((A, resting()), (Z, moving()), (Z, pushed()))
        self.assertEqual(self.keyboard.typed_text, "a")

    def test_switching_into_depth_while_pushed_types_nothing(self):
        keyboard = VirtualKeyboard()
        keyboard.mode = VirtualKeyboard.DWELL_MODE
        keyboard.toggle_mode()
        self.assertEqual(keyboard.mode, VirtualKeyboard.DEPTH_MODE)
        self.keyboard = keyboard
        self.feed((A, pushed()), (A, pushed()))
        self.assertEqual(keyboard.typed_text, "")
        # After a release, it works again
        self.feed((A, resting()), (A, pushed()))
        self.assertEqual(keyboard.typed_text, "a")

    def test_mode_key_does_not_repeat_while_held(self):
        self.feed((MODE, resting()), (MODE, pushed()), (MODE, pushed()),
                  (MODE, pushed()))
        self.assertEqual(self.keyboard.mode, VirtualKeyboard.PINCH_MODE)

    def test_modal_needs_release_first(self):
        quit_key = key(VirtualKeyboard.QUIT)
        self.feed((quit_key, resting()), (quit_key, pushed()))
        self.assertIsNotNone(self.keyboard.active_modal)
        # Still pushed in: the button now under the finger isn't pressed
        cancel = key("MODAL_CANCEL")
        self.feed((cancel, pushed()), (cancel, pushed()))
        self.assertIsNotNone(self.keyboard.active_modal)

    def test_mode_cycle(self):
        keyboard = VirtualKeyboard()
        seen = [keyboard.mode]
        for _ in range(3):
            keyboard.toggle_mode()
            seen.append(keyboard.mode)
        self.assertEqual(seen, ["PINCH", "DWELL", "DEPTH", "PINCH"])

    def test_pinch_still_works(self):
        keyboard = VirtualKeyboard()
        keyboard.update(A, True)
        keyboard.update(A, False)
        self.assertEqual(keyboard.typed_text, "a")


if __name__ == "__main__":
    unittest.main()
