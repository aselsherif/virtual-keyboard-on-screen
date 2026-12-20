import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared import keyboard as keyboard_module
from src.shared.hand_tracker import HandTracker
from src.shared.keyboard import VirtualKeyboard

A = {"label": "a"}
B = {"label": "b"}


class TestPinchStall(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        patcher = mock.patch.object(
            keyboard_module.time, "monotonic", lambda: self.now
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.kb = VirtualKeyboard(show_quit_key=True)

    def step(self, at, key, pinching):
        self.now = 100.0 + at
        self.kb.update(key, is_pinching=pinching)

    def test_pinch_during_stall_is_dropped(self):
        self.step(0.0, A, True)
        self.step(0.1, A, False)
        self.step(0.15, A, True)
        self.assertEqual(self.kb.typed_text, "a")
        # Still held when the stall ends: no late letter, no repeat
        self.step(0.6, A, True)
        self.step(2.0, A, True)
        self.assertEqual(self.kb.typed_text, "a")

    def test_pinch_after_stall_types(self):
        self.step(0.0, A, True)
        self.step(0.1, A, False)
        self.step(0.25, B, True)
        self.assertEqual(self.kb.typed_text, "ab")

    def test_new_pinch_works_after_a_dropped_one(self):
        self.step(0.0, A, True)
        self.step(0.1, A, False)
        self.step(0.15, A, True)
        self.step(0.6, A, False)
        self.step(0.7, B, True)
        self.assertEqual(self.kb.typed_text, "ab")

    def test_sliding_to_another_key_types_nothing(self):
        self.step(0.0, A, True)
        self.step(0.7, B, True)
        self.step(3.0, B, True)
        self.assertEqual(self.kb.typed_text, "a")

    def test_pinch_started_beside_a_key_presses_the_first_one(self):
        self.step(0.0, None, True)
        self.step(0.1, A, True)
        self.step(0.2, B, True)
        self.assertEqual(self.kb.typed_text, "a")

    def test_holding_still_repeats(self):
        self.step(0.0, A, True)
        self.step(0.9, A, True)
        self.assertEqual(self.kb.typed_text, "a")
        self.step(1.05, A, True)
        self.step(1.1, A, True)
        self.step(1.3, A, True)
        self.assertEqual(self.kb.typed_text, "aaa")

    def test_stall_also_follows_a_repeat(self):
        self.step(0.0, A, True)
        self.step(1.05, A, True)
        self.step(1.1, A, False)
        self.step(1.2, A, True)
        self.assertEqual(self.kb.typed_text, "aa")

    def test_key_stays_lit_during_the_stall(self):
        self.step(0.0, A, True)
        self.step(0.1, A, False)
        self.now = 100.19
        self.assertTrue(self.kb.is_key_active(A))
        self.now = 100.25
        self.assertFalse(self.kb.is_key_active(A))


class TestPinchRelease(unittest.TestCase):
    def test_wobble_around_the_limit_is_one_pinch(self):
        tracker = HandTracker.__new__(HandTracker)
        ratios = (0.30, 0.18, 0.16, 0.18, 0.20, 0.16, 0.22, 0.18, 0.16, None)
        self.assertEqual(
            [tracker.update_pinch(r) for r in ratios],
            [False, False, True, True, True, True, False, False, True, False],
        )


if __name__ == "__main__":
    unittest.main()
