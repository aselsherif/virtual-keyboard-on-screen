import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.hand_tracker import HandTracker
from test_hand_size_pinch import FakeLandmark, make_landmarks


class Results:
    def __init__(self, hands, handedness=None):
        self.hand_landmarks = list(hands)
        self.handedness = list(handedness) if handedness else None


def shifted(hand, dx):
    return [FakeLandmark(p.x + dx, p.y, p.z) for p in hand]


def mirrored(hand):
    return [FakeLandmark(1 - p.x, p.y, p.z) for p in hand]


# The fixture hand: open, index knuckle left of pinky knuckle, i.e. a right
# hand with its palm toward the camera in the mirrored frame.
RIGHT_PALM = shifted(make_landmarks(scale=0.6), 0.25)
LEFT_PALM = mirrored(RIGHT_PALM)          # Mirror image: the left hand
RIGHT_BACK = shifted(mirrored(make_landmarks(scale=0.6)), 0.25)
LEFT_BACK = mirrored(RIGHT_BACK)


def fist(hand):
    """Curl the four fingers: tips back near the wrist."""
    hand = [FakeLandmark(p.x, p.y, p.z) for p in hand]
    wrist = hand[0]
    for tip in (8, 12, 16, 20):
        knuckle = hand[tip - 3]
        hand[tip] = FakeLandmark(
            (knuckle.x + wrist.x) / 2, (knuckle.y + wrist.y) / 2
        )
    return hand


def tracker():
    return HandTracker.__new__(HandTracker)


class TestOpenPalmShape(unittest.TestCase):

    def test_open_hand_is_open_palm(self):
        self.assertTrue(HandTracker.is_open_palm(RIGHT_PALM))
        self.assertTrue(HandTracker.is_open_palm(LEFT_PALM))

    def test_fist_is_not_open_palm(self):
        self.assertFalse(HandTracker.is_open_palm(fist(RIGHT_PALM)))

    def test_pinch_is_not_open_palm(self):
        self.assertFalse(HandTracker.is_open_palm(make_landmarks(pinch=True)))


class TestTwoOpenPalms(unittest.TestCase):

    def test_two_palms_facing_camera(self):
        self.assertTrue(HandTracker.is_two_open_palms(Results([LEFT_PALM, RIGHT_PALM])))
        # Order from MediaPipe doesn't matter
        self.assertTrue(HandTracker.is_two_open_palms(Results([RIGHT_PALM, LEFT_PALM])))

    def test_backs_of_hands_dont_count(self):
        self.assertFalse(HandTracker.is_two_open_palms(Results([LEFT_BACK, RIGHT_BACK])))
        self.assertFalse(HandTracker.is_two_open_palms(Results([LEFT_PALM, RIGHT_BACK])))

    def test_one_hand_or_a_fist_doesnt_count(self):
        self.assertFalse(HandTracker.is_two_open_palms(Results([RIGHT_PALM])))
        self.assertFalse(HandTracker.is_two_open_palms(Results([])))
        self.assertFalse(
            HandTracker.is_two_open_palms(Results([LEFT_PALM, fist(RIGHT_PALM)]))
        )

    def test_works_when_hands_are_tilted(self):
        def rotate(hand):  # 90 degrees around the wrist
            w = hand[0]
            return [FakeLandmark(w.x - (p.y - w.y), w.y + (p.x - w.x)) for p in hand]
        left = rotate(LEFT_PALM)
        right = rotate(RIGHT_PALM)
        # Keep them side by side after rotating
        right = shifted(right, 0.3)
        self.assertTrue(HandTracker.is_two_open_palms(Results([left, right])))


class TestHoldTimer(unittest.TestCase):

    def test_fires_once_after_hold(self):
        t = tracker()
        palms = Results([LEFT_PALM, RIGHT_PALM])
        self.assertFalse(t.update_open_palms(palms, now=0.0))
        self.assertFalse(t.update_open_palms(palms, now=0.2))
        self.assertTrue(t.update_open_palms(palms, now=0.45))
        self.assertFalse(t.update_open_palms(palms, now=1.0))

    def test_rearms_after_gesture_ends(self):
        t = tracker()
        palms = Results([LEFT_PALM, RIGHT_PALM])
        t.update_open_palms(palms, now=0.0)
        self.assertTrue(t.update_open_palms(palms, now=0.5))
        self.assertFalse(t.update_open_palms(Results([RIGHT_PALM]), now=0.6))
        self.assertFalse(t.update_open_palms(palms, now=0.7))
        self.assertTrue(t.update_open_palms(palms, now=1.2))

    def test_brief_flash_does_not_fire(self):
        t = tracker()
        palms = Results([LEFT_PALM, RIGHT_PALM])
        t.update_open_palms(palms, now=0.0)
        t.update_open_palms(Results([]), now=0.2)
        self.assertFalse(t.update_open_palms(palms, now=0.45))


class TestPrimaryHand(unittest.TestCase):

    def test_typing_hand_stays_first_when_second_hand_appears(self):
        t = tracker()
        typing = RIGHT_PALM
        t.order_primary_first(Results([typing]))
        results = Results([LEFT_PALM, typing], handedness=["Left", "Right"])
        t.order_primary_first(results)
        self.assertIs(results.hand_landmarks[0], typing)
        self.assertEqual(results.handedness, ["Right", "Left"])

    def test_single_hand_untouched(self):
        t = tracker()
        results = Results([LEFT_PALM])
        t.order_primary_first(results)
        self.assertIs(results.hand_landmarks[0], LEFT_PALM)


class Category:
    def __init__(self, name):
        self.category_name = name


def labelled(*pairs):
    """Results from (hand, "Right"/"Left") pairs, like MediaPipe's."""
    return Results(
        [hand for hand, _ in pairs],
        handedness=[[Category(name)] for _, name in pairs],
    )


class TestRightFist(unittest.TestCase):

    def test_fist_shape(self):
        self.assertTrue(HandTracker.is_fist(fist(RIGHT_PALM)))
        self.assertFalse(HandTracker.is_fist(RIGHT_PALM))

    def test_right_fist_fires_after_one_second(self):
        t = tracker()
        results = labelled((fist(RIGHT_PALM), "Right"))
        self.assertFalse(t.update_right_fist(results, now=0.0))
        self.assertFalse(t.update_right_fist(results, now=0.9))
        self.assertTrue(t.update_right_fist(results, now=1.0))
        self.assertFalse(t.update_right_fist(results, now=2.0))

    def test_left_fist_does_not_fire(self):
        t = tracker()
        results = labelled((fist(LEFT_PALM), "Left"))
        t.update_right_fist(results, now=0.0)
        self.assertFalse(t.update_right_fist(results, now=1.5))

    def test_right_fist_found_next_to_other_hand(self):
        t = tracker()
        results = labelled((LEFT_PALM, "Left"), (fist(RIGHT_PALM), "Right"))
        t.update_right_fist(results, now=0.0)
        self.assertTrue(t.update_right_fist(results, now=1.0))

    def test_opening_the_hand_resets_the_timer(self):
        t = tracker()
        closed = labelled((fist(RIGHT_PALM), "Right"))
        opened = labelled((RIGHT_PALM, "Right"))
        t.update_right_fist(closed, now=0.0)
        t.update_right_fist(opened, now=0.8)
        self.assertFalse(t.update_right_fist(closed, now=1.2))
        self.assertTrue(t.update_right_fist(closed, now=2.2))

    def test_no_handedness_means_no_fire(self):
        t = tracker()
        results = Results([fist(RIGHT_PALM)])
        t.update_right_fist(results, now=0.0)
        self.assertFalse(t.update_right_fist(results, now=2.0))

    def test_reset_gestures_restarts_timers(self):
        t = tracker()
        closed = labelled((fist(RIGHT_PALM), "Right"))
        t.update_right_fist(closed, now=0.0)
        t.reset_gestures()
        self.assertFalse(t.update_right_fist(closed, now=1.0))
        self.assertTrue(t.update_right_fist(closed, now=2.0))


def pointing(hand):
    """A fist with the index finger still open."""
    closed = fist(hand)
    closed[8] = hand[8]
    return closed


class TestPointing(unittest.TestCase):

    def test_shape(self):
        self.assertTrue(HandTracker.is_pointing(pointing(RIGHT_PALM)))
        self.assertTrue(HandTracker.is_pointing(pointing(LEFT_PALM)))
        self.assertFalse(HandTracker.is_pointing(RIGHT_PALM))
        self.assertFalse(HandTracker.is_pointing(fist(RIGHT_PALM)))

    def test_two_open_fingers_dont_count(self):
        hand = pointing(RIGHT_PALM)
        hand[12] = RIGHT_PALM[12]
        self.assertFalse(HandTracker.is_pointing(hand))

    def test_stays_true_after_a_short_hold(self):
        t = tracker()
        results = Results([pointing(RIGHT_PALM)])
        self.assertFalse(t.update_pointing(results, now=0.0))
        self.assertTrue(t.update_pointing(results, now=0.2))
        self.assertTrue(t.update_pointing(results, now=0.3))

    def test_glitch_is_forgiven_but_a_real_stop_is_not(self):
        t = tracker()
        point, palm = Results([pointing(RIGHT_PALM)]), Results([RIGHT_PALM])
        t.update_pointing(point, now=0.0)
        self.assertTrue(t.update_pointing(point, now=0.2))
        self.assertFalse(t.update_pointing(palm, now=0.25))
        self.assertTrue(t.update_pointing(point, now=0.3))
        self.assertFalse(t.update_pointing(palm, now=0.4))
        self.assertFalse(t.update_pointing(point, now=1.0))


if __name__ == "__main__":
    unittest.main()
