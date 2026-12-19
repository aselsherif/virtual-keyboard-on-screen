import math
import sys
from pathlib import Path

# Make src importable when running tests from the repo root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.hand_tracker import HandTracker


class FakeLandmark:
    def __init__(self, x, y, z=0.0):
        self.x = x
        self.y = y
        self.z = z


class FakeResults:
    def __init__(self, landmarks):
        self.hand_landmarks = [landmarks] if landmarks is not None else []


def make_landmarks(scale=1.0, pinch=False):
    """Build a minimal 21-landmark hand.

    The hand is centered around (0.5, 0.5) and scaled around that point so
    the same gesture keeps the same proportions at different sizes.
    """
    # Base positions for a relaxed open hand (normalized coordinates).
    base = [
        (0.50, 0.70),  # 0 wrist
        (0.42, 0.66),
        (0.36, 0.58),
        (0.32, 0.52),
        (0.30, 0.46),  # 4 thumb tip
        (0.42, 0.52),
        (0.40, 0.42),
        (0.40, 0.34),
        (0.40, 0.26),  # 8 index tip (open: far from thumb)
        (0.50, 0.50),  # 9 middle knuckle (hand-size reference)
        (0.50, 0.40),
        (0.50, 0.32),
        (0.50, 0.24),
        (0.58, 0.52),
        (0.60, 0.42),
        (0.60, 0.34),
        (0.60, 0.26),
        (0.66, 0.56),
        (0.70, 0.48),
        (0.72, 0.42),
        (0.74, 0.36),  # 20 pinky tip
    ]

    if pinch:
        # Move thumb tip and index tip close together to form a pinch.
        base[4] = (0.44, 0.32)
        base[8] = (0.45, 0.30)

    landmarks = []
    for x, y in base:
        sx = 0.5 + (x - 0.5) * scale
        sy = 0.5 + (y - 0.5) * scale
        landmarks.append(FakeLandmark(sx, sy))
    return landmarks


FRAME = (720, 1280, 3)


def test_same_pinch_scaled_gives_same_result():
    tracker = HandTracker.__new__(HandTracker)

    ratios = []
    results_by_scale = {}
    for scale in (0.5, 1.0, 2.0):
        results = FakeResults(make_landmarks(scale=scale, pinch=True))
        ratio = tracker.get_pinch_ratio(results, FRAME)
        ratios.append(ratio)
        results_by_scale[scale] = results
        assert tracker.is_pinching(results, FRAME, threshold=HandTracker.DEFAULT_PINCH_RATIO)

    # The ratio is scale-invariant, so all scales should match closely.
    assert max(ratios) - min(ratios) < 1e-6


def test_open_hand_not_pinch_at_any_scale():
    tracker = HandTracker.__new__(HandTracker)

    for scale in (0.5, 1.0, 2.0):
        results = FakeResults(make_landmarks(scale=scale, pinch=False))
        ratio = tracker.get_pinch_ratio(results, FRAME)
        assert ratio is not None
        assert ratio > HandTracker.DEFAULT_PINCH_RATIO
        assert tracker.is_pinching(results, FRAME, threshold=HandTracker.DEFAULT_PINCH_RATIO) is False


def test_no_hand_returns_none_and_false():
    tracker = HandTracker.__new__(HandTracker)
    results = FakeResults(None)

    assert tracker.get_hand_size(results, FRAME) is None
    assert tracker.get_pinch_ratio(results, FRAME) is None
    assert tracker.is_pinching(results, FRAME) is False


def test_zero_size_hand_does_not_crash():
    tracker = HandTracker.__new__(HandTracker)

    # Wrist and middle knuckle at the same point => hand size 0.
    landmarks = [FakeLandmark(0.5, 0.5) for _ in range(21)]
    results = FakeResults(landmarks)

    assert tracker.get_hand_size(results, FRAME) is None
    assert tracker.get_pinch_ratio(results, FRAME) is None
    assert tracker.is_pinching(results, FRAME) is False


def test_hand_size_uses_width_and_height_on_non_square_frame():
    tracker = HandTracker.__new__(HandTracker)

    # Wrist at origin, middle knuckle offset by (0.1, 0.2) in normalized coords.
    landmarks = [FakeLandmark(0.0, 0.0) for _ in range(21)]
    landmarks[0] = FakeLandmark(0.0, 0.0)   # wrist
    landmarks[9] = FakeLandmark(0.1, 0.2)   # middle knuckle
    results = FakeResults(landmarks)

    # Non-square frame: width and height must be used separately.
    frame_shape = (1000, 500, 3)  # height=1000, width=500
    expected = math.hypot(0.1 * 500, 0.2 * 1000)  # hypot(50, 200)

    assert tracker.get_hand_size(results, frame_shape) == expected
