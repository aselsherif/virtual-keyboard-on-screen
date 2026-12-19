import math
import sys
from pathlib import Path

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


def make_hand_for_distance(palm_scale=1.0):
    """Minimal hand with controllable palm width (landmarks 5 and 17)."""
    # Base normalized landmarks around center. Palm width is distance between
    # landmarks 5 and 17 in normalized coords: 0.2 (before scaling).
    base = [(0.5, 0.5) for _ in range(21)]
    base[0] = (0.50, 0.70)   # wrist
    base[5] = (0.40, 0.50)   # index knuckle
    base[9] = (0.50, 0.50)   # middle knuckle
    base[17] = (0.60, 0.50)  # pinky knuckle
    base[4] = (0.44, 0.32)   # thumb tip
    base[8] = (0.45, 0.30)   # index tip

    landmarks = []
    for x, y in base:
        sx = 0.5 + (x - 0.5) * palm_scale
        sy = 0.5 + (y - 0.5) * palm_scale
        landmarks.append(FakeLandmark(sx, sy))
    return landmarks


def make_distance_tracker(**overrides):
    tracker = HandTracker.__new__(HandTracker)
    tracker.reference_palm_width_px = 120.0
    tracker.reference_palm_length_px = 175.0
    tracker.min_palm_width_ratio = 0.65
    tracker.max_palm_width_ratio = 1.45
    tracker.distance_smoothing_alpha = 1.0  # deterministic by default
    tracker.distance_hysteresis_ratio = 0.08
    tracker._smoothed_distance_ratio = None
    tracker._distance_state = "ok"
    for key, value in overrides.items():
        setattr(tracker, key, value)
    return tracker


FRAME_16_9 = (720, 1280, 3)
FRAME_4_3 = (960, 1280, 3)


def test_palm_width_uses_landmarks_5_and_17():
    tracker = make_distance_tracker()
    landmarks = [FakeLandmark(0.0, 0.0) for _ in range(21)]
    landmarks[5] = FakeLandmark(0.2, 0.3)
    landmarks[17] = FakeLandmark(0.5, 0.7)
    results = FakeResults(landmarks)

    expected = math.hypot((0.5 - 0.2) * 1280, (0.7 - 0.3) * 720)
    assert math.isclose(tracker.get_palm_width(results, FRAME_16_9), expected)


def test_palm_width_accounts_for_frame_dimensions_and_aspect_ratio():
    tracker = make_distance_tracker()
    landmarks = [FakeLandmark(0.0, 0.0) for _ in range(21)]
    # Same normalized palm width, different frame aspect ratios.
    landmarks[5] = FakeLandmark(0.4, 0.5)
    landmarks[17] = FakeLandmark(0.6, 0.5)  # horizontal palm
    results = FakeResults(landmarks)

    width_16_9 = tracker.get_palm_width(results, (720, 1280, 3))
    width_4_3 = tracker.get_palm_width(results, (960, 1280, 3))
    width_portrait = tracker.get_palm_width(results, (1280, 720, 3))

    assert width_16_9 == math.hypot(0.2 * 1280, 0.0 * 720)
    assert width_4_3 == math.hypot(0.2 * 1280, 0.0 * 960)
    # Same normalized horizontal span but narrower frame => smaller pixel width.
    assert width_portrait == math.hypot(0.2 * 720, 0.0 * 1280)
    assert width_16_9 != width_portrait


def test_palm_width_missing_or_invalid_landmarks_returns_none():
    tracker = make_distance_tracker()

    assert tracker.get_palm_width(FakeResults(None), FRAME_16_9) is None

    # Not enough landmarks for index 17.
    short = [FakeLandmark(0.5, 0.5) for _ in range(10)]
    assert tracker.get_palm_width(FakeResults(short), FRAME_16_9) is None

    # Invalid/non-finite coordinates.
    bad = [FakeLandmark(0.5, 0.5) for _ in range(21)]
    bad[5] = FakeLandmark(float('nan'), 0.5)
    bad[17] = FakeLandmark(0.6, 0.5)
    assert tracker.get_palm_width(FakeResults(bad), FRAME_16_9) is None


def test_relative_distance_estimates_for_different_palm_sizes():
    tracker = make_distance_tracker(reference_palm_width_px=100.0)

    close_results = FakeResults(make_hand_for_distance(palm_scale=1.5))  # larger apparent palm
    far_results = FakeResults(make_hand_for_distance(palm_scale=0.2))    # smaller apparent palm

    close_status = tracker.get_distance_status(close_results, (1000, 1000, 3))
    # Reset smoothing/state for an independent far measurement.
    tracker._smoothed_distance_ratio = None
    tracker._distance_state = "ok"
    far_status = tracker.get_distance_status(far_results, (1000, 1000, 3))

    assert close_status["palm_width"] > far_status["palm_width"]
    assert close_status["distance_ratio"] > 1.0
    assert far_status["distance_ratio"] < 1.0


def test_distance_warning_selection_and_no_warning_without_hand():
    tracker = make_distance_tracker(reference_palm_width_px=100.0)

    far = FakeResults(make_hand_for_distance(palm_scale=0.2))  # width 40px => ratio 0.4
    far_status = tracker.get_distance_status(far, (1000, 1000, 3))
    assert far_status["warning"] == "Move closer"

    tracker._smoothed_distance_ratio = None
    tracker._distance_state = "ok"
    close = FakeResults(make_hand_for_distance(palm_scale=1.0))  # width 200px => ratio 2.0
    close_status = tracker.get_distance_status(close, (1000, 1000, 3))
    assert close_status["warning"] == "Move back"

    tracker._smoothed_distance_ratio = None
    tracker._distance_state = "ok"
    ok = FakeResults(make_hand_for_distance(palm_scale=0.5))  # 100px => ratio 1.0
    ok_status = tracker.get_distance_status(ok, (1000, 1000, 3))
    assert ok_status["warning"] is None

    no_hand = tracker.get_distance_status(FakeResults(None), (1000, 1000, 3))
    assert no_hand["warning"] is None
    assert no_hand["palm_width"] is None
    assert no_hand["palm_length"] is None


def test_smoothing_reduces_jitter():
    tracker = make_distance_tracker(reference_palm_width_px=100.0, distance_smoothing_alpha=0.25)
    results = FakeResults(make_hand_for_distance(palm_scale=0.5))  # 100px

    first = tracker.get_distance_status(results, (1000, 1000, 3))
    # Sudden jump to a much larger apparent palm.
    jump = FakeResults(make_hand_for_distance(palm_scale=1.0))  # 200px
    second = tracker.get_distance_status(jump, (1000, 1000, 3))

    assert first["distance_ratio"] == 1.0
    # Smoothed should move toward 2.0 but not equal it immediately.
    assert 1.0 < second["distance_ratio"] < 2.0


def test_hysteresis_prevents_warning_flicker():
    tracker = make_distance_tracker(
        reference_palm_width_px=100.0,
        distance_smoothing_alpha=1.0,
        min_palm_width_ratio=0.65,
        max_palm_width_ratio=1.45,
        distance_hysteresis_ratio=0.08,
    )

    # Start in "too far" zone.
    far = FakeResults(make_hand_for_distance(palm_scale=0.30))  # 60px => 0.60
    assert tracker.get_distance_status(far, (1000, 1000, 3))["warning"] == "Move closer"

    # Move slightly above min ratio (0.70) but still below min+hysteresis (0.73).
    borderline = FakeResults(make_hand_for_distance(palm_scale=0.35))  # 70px => 0.70
    assert tracker.get_distance_status(borderline, (1000, 1000, 3))["warning"] == "Move closer"

    # Move clearly past hysteresis margin.
    recovered = FakeResults(make_hand_for_distance(palm_scale=0.38))  # 76px => 0.76
    assert tracker.get_distance_status(recovered, (1000, 1000, 3))["warning"] is None


def make_palm(width_px, length_px):
    """A hand with the given 5-17 width and 0-9 length on a 1000x1000 frame."""
    landmarks = [FakeLandmark(0.5, 0.5) for _ in range(21)]
    landmarks[0] = FakeLandmark(0.5, 0.5 + length_px / 1000)
    landmarks[17] = FakeLandmark(0.5 + width_px / 1000, 0.5)
    return FakeResults(landmarks)


def distance_status(width_px, length_px):
    return make_distance_tracker().get_distance_status(
        make_palm(width_px, length_px), (1000, 1000, 3)
    )


def test_palm_length_uses_landmarks_0_and_9():
    landmarks = [FakeLandmark(0.0, 0.0) for _ in range(21)]
    landmarks[0] = FakeLandmark(0.2, 0.3)
    landmarks[9] = FakeLandmark(0.5, 0.7)
    expected = math.hypot(0.3 * 1280, 0.4 * 720)
    actual = make_distance_tracker().get_palm_length(FakeResults(landmarks), FRAME_16_9)
    assert math.isclose(actual, expected)


def test_turned_or_tilted_hand_is_not_too_far():
    # Sideways: the width shrinks. Tilted: the length shrinks.
    for size in ((50, 175), (120, 60)):
        status = distance_status(*size)
        assert math.isclose(status["distance_ratio"], 1.0)
        assert status["warning"] is None


def test_too_far_needs_both_and_too_close_needs_one():
    assert distance_status(60, 87.5)["warning"] == "Move closer"
    assert distance_status(50, 300)["warning"] == "Move back"
    assert distance_status(200, 60)["warning"] == "Move back"


def test_one_unusable_measurement_falls_back_to_the_other():
    status = distance_status(0, 175)
    assert status["palm_width"] is None
    assert math.isclose(status["distance_ratio"], 1.0)
    assert math.isclose(distance_status(120, 0)["distance_ratio"], 1.0)
