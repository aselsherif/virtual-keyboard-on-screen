import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.hand_tracker import HandTracker
from src.shared.keyboard import VirtualKeyboard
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
        self.assertTrue(t.update_open_palms(palms, now=0.55))
        self.assertFalse(t.update_open_palms(palms, now=1.0))

    def test_rearms_after_gesture_ends(self):
        t = tracker()
        palms = Results([LEFT_PALM, RIGHT_PALM])
        t.update_open_palms(palms, now=0.0)
        self.assertTrue(t.update_open_palms(palms, now=0.5))
        self.assertFalse(t.update_open_palms(Results([RIGHT_PALM]), now=0.6))
        self.assertFalse(t.update_open_palms(palms, now=0.7))
        self.assertTrue(t.update_open_palms(palms, now=1.25))

    def test_brief_flash_does_not_fire(self):
        t = tracker()
        palms = Results([LEFT_PALM, RIGHT_PALM])
        t.update_open_palms(palms, now=0.0)
        t.update_open_palms(Results([]), now=0.2)
        self.assertFalse(t.update_open_palms(palms, now=0.55))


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


FRAME = (720, 1280, 3)


def thumb_hand(thumb_tip=(600, 200), dx=0):
    """A sideways fist (in pixels) with the thumb tip at the given place."""
    points = [
        (500, 420),                              # Wrist
        (540, 370), (570, 330), (585, 265), thumb_tip,
        (660, 350), (690, 350), (650, 370), (620, 370),   # Index, curled
        (665, 385), (695, 385), (650, 400), (620, 400),
        (660, 420), (690, 420), (645, 430), (615, 430),
        (650, 450), (675, 455), (640, 460), (610, 460),
    ]
    return [FakeLandmark((x + dx) / 1280, y / 720) for x, y in points]


THUMB_UP = thumb_hand()
TUCKED = thumb_hand((640, 340))                  # Thumb resting on the fist
UP, DOWN = Results([THUMB_UP]), Results([TUCKED])


class TestThumbUpShape(unittest.TestCase):

    def test_thumb_up_with_either_hand(self):
        self.assertTrue(HandTracker.is_thumb_up(THUMB_UP, FRAME))
        self.assertTrue(HandTracker.is_thumb_up(mirrored(THUMB_UP), FRAME))

    def test_other_thumb_directions_dont_count(self):
        self.assertFalse(HandTracker.is_thumb_up(TUCKED, FRAME))
        self.assertFalse(HandTracker.is_thumb_up(thumb_hand((760, 320)), FRAME))
        self.assertFalse(HandTracker.is_thumb_up(thumb_hand((570, 560)), FRAME))

    def test_other_gestures_dont_count(self):
        for hand in (RIGHT_PALM, fist(RIGHT_PALM), pointing(RIGHT_PALM),
                     make_landmarks(pinch=True)):
            self.assertFalse(HandTracker.is_thumb_up(hand, FRAME))

    def test_found_on_the_second_hand(self):
        self.assertTrue(HandTracker.shows_thumb_up(Results([RIGHT_PALM, THUMB_UP]), FRAME))
        self.assertFalse(HandTracker.shows_thumb_up(Results([]), FRAME))


class TestThumbUpHold(unittest.TestCase):

    def test_fires_once_after_the_hold(self):
        t = tracker()
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=0.0))
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=0.25))
        self.assertTrue(t.update_thumb_up(UP, FRAME, now=0.5))
        for now in (0.75, 1.0, 1.25):
            self.assertFalse(t.update_thumb_up(UP, FRAME, now=now))

    def test_glitch_is_forgiven(self):
        t = tracker()
        t.update_thumb_up(UP, FRAME, now=0.0)
        t.update_thumb_up(UP, FRAME, now=0.25)
        self.assertFalse(t.update_thumb_up(DOWN, FRAME, now=0.35))
        self.assertTrue(t.update_thumb_up(UP, FRAME, now=0.5))
        # A glitch after it fired doesn't fire it again
        t.update_thumb_up(DOWN, FRAME, now=0.6)
        for now in (0.7, 0.95, 1.2, 1.45):
            self.assertFalse(t.update_thumb_up(UP, FRAME, now=now))

    def test_rearms_after_the_thumb_goes_down(self):
        t = tracker()
        for now in (0.0, 0.25):
            t.update_thumb_up(UP, FRAME, now=now)
        self.assertTrue(t.update_thumb_up(UP, FRAME, now=0.5))
        self.assertFalse(t.update_thumb_up(DOWN, FRAME, now=1.0))
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=1.1))
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=1.35))
        self.assertTrue(t.update_thumb_up(UP, FRAME, now=1.6))

    def test_reset_gestures_restarts_the_hold(self):
        t = tracker()
        t.update_thumb_up(UP, FRAME, now=0.0)
        t.update_thumb_up(UP, FRAME, now=0.25)
        t.reset_gestures()
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=0.5))
        self.assertFalse(t.update_thumb_up(UP, FRAME, now=0.75))
        self.assertTrue(t.update_thumb_up(UP, FRAME, now=1.0))


class TestThumbUpAction(unittest.TestCase):

    def setUp(self):
        self.kb = VirtualKeyboard()
        self.kb.set_keyboard_visible(True)

    def test_closes_the_settings_first_then_the_keyboard(self):
        self.kb.open_modal(self.kb.settings_modal)
        self.kb.confirm_or_hide()
        self.assertIsNone(self.kb.active_modal)
        self.assertTrue(self.kb.keyboard_visible)
        self.kb.confirm_or_hide()
        self.assertFalse(self.kb.keyboard_visible)

    def test_confirms_the_quit_modal(self):
        self.kb.open_modal(self.kb.quit_modal)
        self.kb.confirm_or_hide()
        self.assertTrue(self.kb.quit_requested)
        self.assertTrue(self.kb.keyboard_visible)

    def test_enter_never_hides_the_keyboard(self):
        self.kb.close_settings()
        self.assertTrue(self.kb.keyboard_visible)


if __name__ == "__main__":
    unittest.main()
