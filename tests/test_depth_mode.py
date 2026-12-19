import sys
import types
import unittest
from pathlib import Path

# Stub cv2 for environments where OpenCV isn't installed for unit tests.
try:
    import cv2  # noqa: F401
except Exception:
    cv2_stub = types.ModuleType("cv2")
    cv2_stub.FONT_HERSHEY_SIMPLEX = 0
    cv2_stub.FILLED = -1
    cv2_stub.LINE_AA = 16

    def _noop(*args, **kwargs):
        return None

    def _text_size(text, font, scale, thickness):
        return ((max(0, len(str(text))) * 10 * scale, 20 * scale), None)

    cv2_stub.rectangle = _noop
    cv2_stub.putText = _noop
    cv2_stub.getTextSize = _text_size
    cv2_stub.cvtColor = lambda frame, code: frame
    cv2_stub.COLOR_BGR2GRAY = 0
    sys.modules["cv2"] = cv2_stub

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.keyboard import VirtualKeyboard


class FakeLandmark:
    def __init__(self, x=0.5, y=0.5, z=0.0):
        self.x = x
        self.y = y
        self.z = z


class FakeResults:
    def __init__(self, index_z=None):
        if index_z is None:
            self.hand_landmarks = []
        else:
            landmarks = [FakeLandmark() for _ in range(21)]
            landmarks[8] = FakeLandmark(z=index_z)
            self.hand_landmarks = [landmarks]


def make_tracker(**kwargs):
    # Bypass mediapipe model loading for pure depth-state tests.
    from src.shared.hand_tracker import HandTracker

    tracker = HandTracker.__new__(HandTracker)
    tracker.depth_press_delta = kwargs.get("depth_press_delta", 0.035)
    tracker.depth_release_delta = kwargs.get("depth_release_delta", 0.015)
    tracker.depth_baseline_alpha = kwargs.get("depth_baseline_alpha", 0.25)
    tracker.depth_stable_frames = kwargs.get("depth_stable_frames", 2)
    tracker._depth_state = "released"
    tracker._depth_baseline_z = None
    tracker._press_candidate_frames = 0
    tracker._release_candidate_frames = 0
    tracker._depth_last = {
        "available": False,
        "z": None,
        "baseline_z": None,
        "delta": None,
        "pressed": False,
        "press_event": False,
        "state": "released",
    }
    return tracker


class TestDepthMode(unittest.TestCase):
    def test_detect_uses_instance_mp_module(self):
        # Regression for NameError: detect() referenced undefined global `mp`.
        import cv2 as cv2_mod

        from src.shared.hand_tracker import HandTracker

        class FakeImage:
            last = None

            def __init__(self, image_format=None, data=None):
                self.image_format = image_format
                self.data = data
                FakeImage.last = self

        class FakeImageFormat:
            SRGB = "SRGB"

        class FakeMP:
            Image = FakeImage
            ImageFormat = FakeImageFormat

        class FakeLandmarker:
            def __init__(self):
                self.calls = []

            def detect_for_video(self, image, timestamp_ms):
                self.calls.append((image, timestamp_ms))
                return types.SimpleNamespace(hand_landmarks=[])

        tracker = HandTracker.__new__(HandTracker)
        tracker._mp = FakeMP
        tracker.landmarker = FakeLandmarker()
        sentinel_frame = object()

        # detect() converts BGR->RGB; provide minimal cv2 attrs for the stub.
        original_cvt = cv2_mod.cvtColor
        original_code = getattr(cv2_mod, "COLOR_BGR2RGB", None)
        cv2_mod.COLOR_BGR2RGB = 4
        cv2_mod.cvtColor = lambda frame, code: ("rgb", frame, code)
        try:
            result = tracker.detect(sentinel_frame, 123)
        finally:
            cv2_mod.cvtColor = original_cvt
            if original_code is None:
                delattr(cv2_mod, "COLOR_BGR2RGB")
            else:
                cv2_mod.COLOR_BGR2RGB = original_code

        self.assertEqual(result.hand_landmarks, [])
        self.assertEqual(FakeImage.last.data, ("rgb", sentinel_frame, 4))
        self.assertEqual(FakeImage.last.image_format, "SRGB")
        self.assertEqual(tracker.landmarker.calls[0][1], 123)
    def test_neutral_position_does_not_press(self):
        t = make_tracker()
        t.detect_depth_press(FakeResults(0.0))  # baseline
        event, state = t.detect_depth_press(FakeResults(-0.005))
        self.assertFalse(event)
        self.assertFalse(state["pressed"])

    def test_press_triggers_once_then_requires_release(self):
        t = make_tracker(depth_stable_frames=2)
        t.detect_depth_press(FakeResults(0.0))  # baseline
        event, _ = t.detect_depth_press(FakeResults(-0.04))
        self.assertFalse(event)  # first stable frame
        event, state = t.detect_depth_press(FakeResults(-0.04))
        self.assertTrue(event)
        self.assertTrue(state["pressed"])

        # Holding forward does not trigger again.
        event, state = t.detect_depth_press(FakeResults(-0.045))
        self.assertFalse(event)
        self.assertTrue(state["pressed"])

        # Release (needs stable frames).
        event, state = t.detect_depth_press(FakeResults(0.0))
        self.assertFalse(event)
        self.assertTrue(state["pressed"])
        event, state = t.detect_depth_press(FakeResults(0.0))
        self.assertFalse(event)
        self.assertFalse(state["pressed"])

        # New press accepted after release.
        t.detect_depth_press(FakeResults(-0.04))
        event, _ = t.detect_depth_press(FakeResults(-0.04))
        self.assertTrue(event)

    def test_small_fluctuations_do_not_flicker(self):
        t = make_tracker(depth_press_delta=0.035, depth_release_delta=0.015, depth_stable_frames=2)
        t.detect_depth_press(FakeResults(0.0))
        for z in (-0.01, 0.0, -0.008, 0.002, -0.012, 0.001):
            event, state = t.detect_depth_press(FakeResults(z))
            self.assertFalse(event)
            self.assertFalse(state["pressed"])

    def test_missing_hand_resets_state_safely(self):
        t = make_tracker(depth_stable_frames=1)
        t.detect_depth_press(FakeResults(0.0))
        event, state = t.detect_depth_press(FakeResults(-0.05))
        self.assertTrue(event)
        self.assertTrue(state["pressed"])

        event, state = t.detect_depth_press(FakeResults(None))
        self.assertFalse(event)
        self.assertFalse(state["pressed"])
        self.assertFalse(state["available"])
        self.assertIsNone(state["z"])

        # After hand returns, baseline re-established; no stale press.
        event, state = t.detect_depth_press(FakeResults(-0.05))
        self.assertFalse(event)  # baseline init frame
        self.assertFalse(state["pressed"])

    def test_depth_mode_presses_hovered_key_once_per_press_event(self):
        kb = VirtualKeyboard()
        kb.mode = VirtualKeyboard.DEPTH_MODE
        key_a = {"label": "a"}
        key_b = {"label": "b"}

        kb.update(key_a, is_pinching=False, is_depth_press=True)
        # CAPS is off by default in this codebase.
        self.assertEqual(kb.typed_text, "a")
        # holding press (no new event) should not type again
        kb.update(key_b, is_pinching=False, is_depth_press=False)
        self.assertEqual(len(kb.typed_text), 1)

    def test_layout_change_requires_release_before_new_depth_press(self):
        kb = VirtualKeyboard()
        kb.mode = VirtualKeyboard.DEPTH_MODE
        key = {"label": "a"}
        kb.update(key, is_pinching=False, is_depth_press=True)
        self.assertEqual(kb.typed_text, "a")

        # Simulate layout change guard while finger still pressed.
        kb.guard_next_press()
        kb.sync_depth_release(True)  # still pressed
        kb.update(key, is_pinching=False, is_depth_press=True)
        self.assertEqual(kb.typed_text, "a")  # blocked

        kb.sync_depth_release(False)  # released
        kb.update(key, is_pinching=False, is_depth_press=True)
        self.assertEqual(kb.typed_text, "aa")

    def test_pinch_and_dwell_behavior_still_work(self):
        # Pinch mode.
        kb = VirtualKeyboard()
        kb.mode = VirtualKeyboard.PINCH_MODE
        key = {"label": "b"}
        kb.update(key, is_pinching=True, is_depth_press=False)
        self.assertEqual(kb.typed_text, "b")

        # Dwell mode.
        kb2 = VirtualKeyboard()
        kb2.mode = VirtualKeyboard.DWELL_MODE
        kb2.dwell_time = 0.0
        kb2.update({"label": "c"}, is_pinching=False, is_depth_press=False)
        kb2.update({"label": "c"}, is_pinching=False, is_depth_press=False)
        self.assertEqual(kb2.typed_text, "c")


if __name__ == "__main__":
    unittest.main()
