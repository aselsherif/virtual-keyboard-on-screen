
import math
import time
from pathlib import Path

# Resolved from this file, so the app works from any working directory
DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2] / "models" / "hand_landmarker.task"
)


class HandTracker:

    # Pinch threshold as a ratio of hand size (thumb-index distance / hand size).
    # At arm's length on a 1280x720 frame the wrist-to-middle-knuckle distance
    # (landmarks 0 -> 9) is typically ~175 px. The old fixed 30 px threshold
    # gives 30 / 175 ~= 0.17, so 0.17 preserves the same feel for an average hand.
    DEFAULT_PINCH_RATIO = 0.17
    # Once pinched, the fingers must open past this to count as released, so
    # a value wobbling around the press limit isn't read as several pinches.
    PINCH_RELEASE_RATIO = 0.21

    # Relative distance estimate (not centimeters). Uses apparent palm width
    # (landmarks 5=index knuckle, 17=pinky knuckle) in pixels.
    # Reference is a typical palm width about 57 cm from the camera on a
    # 1280-wide frame; calibrate per user/camera for better hints. Checked
    # against published hand sizes: see docs/distance-estimation.md.
    REFERENCE_PALM_WIDTH_PX = 120.0
    # Second measurement: palm length (landmarks 0=wrist, 9=middle knuckle)
    # at that same distance. Turning the hand sideways shrinks the width but
    # not the length; tilting it forward or back does the opposite.
    REFERENCE_PALM_LENGTH_PX = 175.0
    # Recommended working range, as ratios to the reference sizes above.
    # Too far: palm looks smaller than min ratio; too close: larger than max.
    MIN_PALM_WIDTH_RATIO = 0.65
    MAX_PALM_WIDTH_RATIO = 1.45
    # Smoothing/hysteresis to avoid jittery distance warnings.
    DISTANCE_SMOOTHING_ALPHA = 0.25
    DISTANCE_HYSTERESIS_RATIO = 0.08

    # Depth-press defaults (normalized MediaPipe landmark z units).
    # z is relative to the hand/wrist in MediaPipe and is noisy; these are
    # conservative starting points and may need tuning per camera/user.
    DEPTH_PRESS_DELTA = 0.035
    DEPTH_RELEASE_DELTA = 0.015
    DEPTH_BASELINE_ALPHA = 0.25
    DEPTH_STABLE_FRAMES = 2

    # Two-open-palms gesture (shows the keyboard). A finger counts as
    # extended when its tip is this much farther from the wrist than its
    # middle joint (PIP); curled fingers come out below 1.
    FINGER_EXTENDED_RATIO = 1.15
    # Hold the gesture this long before it fires (avoids passing hands).
    PALMS_HOLD_SECONDS = 0.5
    # Fingers count as curled when the tip is no farther from the wrist
    # than this times the PIP joint.
    FINGER_CURLED_RATIO = 1.0
    # Thumb up (confirms a modal, or hides the keyboard). The thumb must
    # point up within this angle, and its tip must be this much higher than
    # the rest of the hand (as a ratio of hand size, landmarks 0 -> 9).
    THUMB_UP_MAX_TILT_DEGREES = 40.0
    THUMB_UP_MIN_RISE_RATIO = 0.25
    THUMB_UP_HOLD_SECONDS = 0.5
    # A tracking glitch this short doesn't restart the hold.
    THUMB_UP_GRACE_SECONDS = 0.3
    # Pointing with only the index finger (moves the text caret): how long
    # to hold it before it counts, and how long a lost shape is forgiven.
    POINT_HOLD_SECONDS = 0.2
    POINT_GRACE_SECONDS = 0.3

    # Connections between the 21 hand landmarks
    HAND_CONNECTIONS = [
        (0, 1), (1, 2), (2, 3), (3, 4),
        (0, 5), (5, 6), (6, 7), (7, 8),
        (5, 9), (9, 10), (10, 11), (11, 12),
        (9, 13), (13, 14), (14, 15), (15, 16),
        (13, 17), (17, 18), (18, 19), (19, 20),
        (0, 17)
    ]

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH,
        max_hands=2,  # 2 for the open-palms gesture; typing uses one
        detection_confidence=0.7,
        presence_confidence=0.7,
        tracking_confidence=0.7,
        mark_pinch=False,
        depth_press_delta=DEPTH_PRESS_DELTA,
        depth_release_delta=DEPTH_RELEASE_DELTA,
        depth_baseline_alpha=DEPTH_BASELINE_ALPHA,
        depth_stable_frames=DEPTH_STABLE_FRAMES,
        reference_palm_width_px=REFERENCE_PALM_WIDTH_PX,
        reference_palm_length_px=REFERENCE_PALM_LENGTH_PX,
        min_palm_width_ratio=MIN_PALM_WIDTH_RATIO,
        max_palm_width_ratio=MAX_PALM_WIDTH_RATIO,
        distance_smoothing_alpha=DISTANCE_SMOOTHING_ALPHA,
        distance_hysteresis_ratio=DISTANCE_HYSTERESIS_RATIO,
    ):
        self.MARK_PINCH = mark_pinch

        # Distance-estimate configuration (relative, not centimeters).
        self.reference_palm_width_px = float(reference_palm_width_px)
        self.reference_palm_length_px = float(reference_palm_length_px)
        self.min_palm_width_ratio = float(min_palm_width_ratio)
        self.max_palm_width_ratio = float(max_palm_width_ratio)
        self.distance_smoothing_alpha = float(distance_smoothing_alpha)
        self.distance_hysteresis_ratio = float(distance_hysteresis_ratio)

        # Smoothed state for distance hinting.
        self._smoothed_distance_ratio = None
        self._distance_state = "ok"  # one of: ok, too_far, too_close

        # Initialize the pretrained model
        self.landmarker = self._create_landmarker(
            model_path,
            max_hands,
            detection_confidence,
            presence_confidence,
            tracking_confidence,
        )

        # Depth press state (index fingertip landmark 8, relative z).
        self.depth_press_delta = float(depth_press_delta)
        self.depth_release_delta = float(depth_release_delta)
        self.depth_baseline_alpha = float(depth_baseline_alpha)
        self.depth_stable_frames = max(1, int(depth_stable_frames))
        self._depth_state = "released"  # released | pressed
        self._depth_baseline_z = None
        self._press_candidate_frames = 0
        self._release_candidate_frames = 0
        self._depth_last = {
            "available": False,
            "z": None,
            "baseline_z": None,
            "delta": None,
            "pressed": False,
            "press_event": False,
            "state": "released",
        }

    def _create_landmarker(
        self,
        model_path,
        max_hands,
        detection_confidence,
        presence_confidence,
        tracking_confidence,
    ):
        """Create the MediaPipe hand landmarker.

        A subclass can return something else here: the browser versions
        (browser_runtime.py) get the landmarks from MediaPipe's JavaScript
        build instead, so they skip the Python runtime entirely.
        """
        # Import MediaPipe lazily so pure-math helpers (hand size / pinch
        # ratio) and depth logic can be tested without the mediapipe runtime.
        import mediapipe as mp

        self._mp = mp
        self.base_options = mp.tasks.BaseOptions
        self.vision = mp.tasks.vision

        options = self.vision.HandLandmarkerOptions(
            base_options=self.base_options(
                model_asset_path=str(model_path)
            ),
            running_mode=self.vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=detection_confidence,
            min_hand_presence_confidence=presence_confidence,
            min_tracking_confidence=tracking_confidence
        )
        return self.vision.HandLandmarker.create_from_options(options)

    def detect(self, frame, timestamp_ms):
        import cv2
        import mediapipe as mp

        # Convert OpenCV BGR image to RGB
        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        # Create MediaPipe image
        mp = getattr(self, "_mp", None)
        if mp is None:
            import mediapipe as mp
            self._mp = mp
        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        # Run hand detection
        results = self.landmarker.detect_for_video(
            mp_image,
            timestamp_ms
        )

        self.order_primary_first(results)
        return results

    def order_primary_first(self, results):
        """Keep the typing hand at index 0.

        Everything else (cursor, pinch, depth, distance) reads hand 0, but
        with two hands MediaPipe's order isn't stable. The typing hand is
        the one whose index fingertip is closest to where it was last frame.
        """
        hands = results.hand_landmarks
        if not hands:
            self._last_primary_tip = None
            return

        last = getattr(self, "_last_primary_tip", None)
        primary = 0
        if len(hands) > 1 and last is not None:
            primary = min(
                range(len(hands)),
                key=lambda i: math.hypot(
                    hands[i][8].x - last[0], hands[i][8].y - last[1]
                ),
            )

        if primary != 0:
            # Reorder every per-hand list the same way
            for name in ("hand_landmarks", "handedness", "hand_world_landmarks"):
                items = getattr(results, name, None)
                if items is not None and len(items) == len(hands):
                    items.insert(0, items.pop(primary))

        tip = results.hand_landmarks[0][8]
        self._last_primary_tip = (tip.x, tip.y)

    @staticmethod
    def _distance(a, b):
        return math.hypot(a.x - b.x, a.y - b.y)

    @classmethod
    def is_open_palm(cls, landmarks):
        """All four fingers and the thumb stretched out."""

        wrist = landmarks[0]
        for pip, tip in ((6, 8), (10, 12), (14, 16), (18, 20)):
            if (
                cls._distance(wrist, landmarks[tip])
                < cls.FINGER_EXTENDED_RATIO * cls._distance(wrist, landmarks[pip])
            ):
                return False

        # Thumb out: its tip is farther from the pinky knuckle than its
        # middle joint (a tucked thumb crosses the palm toward the pinky)
        return (
            cls._distance(landmarks[4], landmarks[17])
            > cls._distance(landmarks[3], landmarks[17])
        )

    @classmethod
    def is_pointing(cls, landmarks):
        """Only the index finger is open; the thumb is ignored."""

        wrist = landmarks[0]
        index_open = (
            cls._distance(wrist, landmarks[8])
            >= cls.FINGER_EXTENDED_RATIO * cls._distance(wrist, landmarks[6])
        )
        return index_open and all(
            cls._distance(wrist, landmarks[tip])
            <= cls.FINGER_CURLED_RATIO * cls._distance(wrist, landmarks[pip])
            for pip, tip in ((10, 12), (14, 16), (18, 20))
        )

    def update_pointing(self, results, now=None):
        """True on every frame the typing hand points, once held briefly.

        False as soon as the shape is lost, so opening the hand stops the
        caret at once. A short loss (a tracking glitch) doesn't restart the
        hold.
        """
        now = time.monotonic() if now is None else now
        hands = results.hand_landmarks

        if not hands or not self.is_pointing(hands[0]):
            last = getattr(self, "_point_last", None)
            if last is None or now - last > self.POINT_GRACE_SECONDS:
                self._point_since = None
            return False

        last = getattr(self, "_point_last", None)
        if (
            getattr(self, "_point_since", None) is None
            or now - last > self.POINT_GRACE_SECONDS
        ):
            self._point_since = now
        self._point_last = now
        return now - self._point_since >= self.POINT_HOLD_SECONDS

    @classmethod
    def is_thumb_up(cls, landmarks, frame_shape):
        """The four fingers curled in and the thumb pointing up."""
        wrist = landmarks[0]
        if any(
            cls._distance(wrist, landmarks[tip])
            > cls.FINGER_CURLED_RATIO * cls._distance(wrist, landmarks[pip])
            for pip, tip in ((6, 8), (10, 12), (14, 16), (18, 20))
        ):
            return False

        # In pixels, so the angle is right on a frame that isn't square
        height, width = frame_shape[:2]
        points = [(p.x * width, p.y * height) for p in landmarks]
        base, tip = points[2], points[4]

        # y grows downward, so "higher" means a smaller y
        tilt = math.degrees(math.atan2(abs(tip[0] - base[0]), base[1] - tip[1]))
        if tilt > cls.THUMB_UP_MAX_TILT_DEGREES:
            return False

        # A plain fist also has its thumb up, but next to the fingers
        hand_size = math.dist(points[0], points[9])
        highest = min(y for i, (_, y) in enumerate(points) if i not in (1, 2, 3, 4))
        return highest - tip[1] >= cls.THUMB_UP_MIN_RISE_RATIO * hand_size > 0

    @classmethod
    def shows_thumb_up(cls, results, frame_shape):
        """True while either hand is a thumb up."""
        return any(
            cls.is_thumb_up(hand, frame_shape)
            for hand in results.hand_landmarks or []
        )

    def update_thumb_up(self, results, frame_shape, now=None):
        """True once, when a thumb up has been held long enough.

        A short loss (a tracking glitch) doesn't restart the hold. Fires
        again only after the thumb goes down and up again.
        """
        now = time.monotonic() if now is None else now
        last = getattr(self, "_thumb_last", None)
        if last is None or now - last > self.THUMB_UP_GRACE_SECONDS:
            self._thumb_since = None
            self._thumb_fired = False

        if not self.shows_thumb_up(results, frame_shape):
            return False

        self._thumb_last = now
        if self._thumb_since is None:
            self._thumb_since = now
        if not self._thumb_fired and now - self._thumb_since >= self.THUMB_UP_HOLD_SECONDS:
            self._thumb_fired = True
            return True
        return False

    def reset_gestures(self):
        """Forget gestures in progress (e.g. while gestures are turned off)."""
        self._palms_since = None
        self._palms_fired = False
        self._thumb_since = None
        self._thumb_last = None
        self._thumb_fired = False

    @staticmethod
    def palm_orientation(landmarks):
        """Sign of wrist->index knuckle x wrist->pinky knuckle (2D cross).

        In the mirrored frame, a right hand with its palm toward the camera
        gives > 0 and a left hand < 0; showing the back of the hand flips
        the sign. Works whichever way the hand is tilted.
        """
        wrist, index, pinky = landmarks[0], landmarks[5], landmarks[17]
        return (
            (index.x - wrist.x) * (pinky.y - wrist.y)
            - (index.y - wrist.y) * (pinky.x - wrist.x)
        )

    @classmethod
    def is_two_open_palms(cls, results):
        """Two hands, both open, both palms facing the camera.

        The hand on the right of the (mirrored) frame is taken as the right
        hand, so MediaPipe's handedness labels aren't needed; it assumes
        the arms aren't crossed.
        """
        hands = results.hand_landmarks or []
        if len(hands) != 2:
            return False

        left, right = sorted(hands, key=lambda hand: hand[0].x)
        return (
            cls.is_open_palm(left)
            and cls.is_open_palm(right)
            and cls.palm_orientation(right) > 0
            and cls.palm_orientation(left) < 0
        )

    def update_open_palms(self, results, now=None):
        """True once, when two open palms have been held long enough.

        Fires again only after the gesture ends and starts over.
        """
        now = time.monotonic() if now is None else now

        if not self.is_two_open_palms(results):
            self._palms_since = None
            self._palms_fired = False
            return False

        if getattr(self, "_palms_since", None) is None:
            self._palms_since = now
            self._palms_fired = False

        if (
            not self._palms_fired
            and now - self._palms_since >= self.PALMS_HOLD_SECONDS
        ):
            self._palms_fired = True
            return True
        return False

    def draw_landmarks(self, frame, results):
        import cv2

        height, width, _ = frame.shape

        for hand_landmarks in results.hand_landmarks:

            # Convert normalized coordinates to pixels
            points = []

            for landmark in hand_landmarks:
                x = int(landmark.x * width)
                y = int(landmark.y * height)

                points.append((x, y))

            # Draw connections
            for start, end in self.HAND_CONNECTIONS:
                cv2.line(
                    frame,
                    points[start],
                    points[end],
                    (0, 255, 0),
                    2
                )

            # Draw landmarks
            for point in points:
                cv2.circle(
                    frame,
                    point,
                    5,
                    (0, 0, 255),
                    cv2.FILLED
                )

            # Highlight index fingertip (landmark 8)
            cv2.circle(
                frame,
                points[8],
                10,
                (255, 0, 0),
                cv2.FILLED
            )

            if self.MARK_PINCH:
                cv2.circle(
                    frame,
                    points[4],
                    10,
                    (212, 190, 142),
                    cv2.FILLED
                )

        return frame


    def get_index_finger_position(self, results, frame_shape):

        if not results.hand_landmarks:
            return None

        # Get the first detected hand
        hand_landmarks = results.hand_landmarks[0]

        # Get index fingertip (landmark 8)
        index_finger = hand_landmarks[8]

        # Get frame dimensions
        height, width, _ = frame_shape

        # Convert normalized coordinates to pixels
        x = int(index_finger.x * width)
        y = int(index_finger.y * height)

        return x, y

    def get_index_finger_z(self, results):
        """Raw MediaPipe landmark z for index fingertip (8), or None.

        MediaPipe z is relative (roughly wrist-centered, scaled like x) and is
        not a calibrated physical distance in centimeters.
        """
        if not results or not results.hand_landmarks:
            return None
        hand_landmarks = results.hand_landmarks[0]
        if len(hand_landmarks) <= 8:
            return None
        try:
            z = float(hand_landmarks[8].z)
        except (TypeError, ValueError, AttributeError):
            return None
        if not math.isfinite(z):
            return None
        return z

    def reset_depth_state(self, keep_baseline=False):
        """Reset transient depth press state (safe when tracking is lost)."""
        self._depth_state = "released"
        if not keep_baseline:
            self._depth_baseline_z = None
        self._press_candidate_frames = 0
        self._release_candidate_frames = 0
        self._depth_last = {
            "available": False,
            "z": None,
            "baseline_z": self._depth_baseline_z,
            "delta": None,
            "pressed": False,
            "press_event": False,
            "state": "released",
        }

    def get_depth_state(self):
        return dict(self._depth_last)

    def detect_depth_press(
        self,
        results,
        press_delta=None,
        release_delta=None,
    ):
        """Detect a depth press from index-finger z movement toward camera.

        Returns (press_event, state_dict).
        - press_event is True only on the transition into pressed.
        - while pressed, caller should wait for release before next press.
        - baseline updates only while released and not in a press candidate.
        """
        if press_delta is None:
            press_delta = self.depth_press_delta
        if release_delta is None:
            release_delta = self.depth_release_delta
        press_delta = float(press_delta)
        release_delta = float(release_delta)
        if release_delta > press_delta:
            release_delta = press_delta

        z = self.get_index_finger_z(results)
        if z is None:
            had_state = self._depth_baseline_z is not None or self._depth_state != "released"
            self.reset_depth_state(keep_baseline=False)
            self._depth_last["available"] = False
            return False, self.get_depth_state()

        if self._depth_baseline_z is None:
            self._depth_baseline_z = z

        baseline = self._depth_baseline_z
        # Positive when finger moves toward camera (z becomes smaller/more negative).
        delta = baseline - z
        press_event = False

        if self._depth_state == "released":
            if delta >= press_delta:
                self._press_candidate_frames += 1
                if self._press_candidate_frames >= self.depth_stable_frames:
                    self._depth_state = "pressed"
                    self._press_candidate_frames = 0
                    self._release_candidate_frames = 0
                    press_event = True
            else:
                # Do not adapt baseline while the finger is moving forward;
                # that would absorb the press motion and hide real presses.
                # Allow slow baseline adaptation only near neutral.
                near_neutral = delta <= (release_delta * 0.5)
                self._press_candidate_frames = 0
                if near_neutral:
                    alpha = min(1.0, max(0.0, self.depth_baseline_alpha))
                    self._depth_baseline_z = (1 - alpha) * baseline + alpha * z
                    baseline = self._depth_baseline_z
                    delta = baseline - z
        else:
            # Pressed: require release hysteresis before allowing another press.
            if delta <= release_delta:
                self._release_candidate_frames += 1
                if self._release_candidate_frames >= self.depth_stable_frames:
                    self._depth_state = "released"
                    self._release_candidate_frames = 0
                    # Re-anchor baseline after release to adapt slowly.
                    alpha = min(1.0, max(0.0, self.depth_baseline_alpha))
                    self._depth_baseline_z = (1 - alpha) * baseline + alpha * z
                    baseline = self._depth_baseline_z
                    delta = baseline - z
            else:
                self._release_candidate_frames = 0

        state = {
            "available": True,
            "z": z,
            "baseline_z": baseline,
            "delta": delta,
            "pressed": self._depth_state == "pressed",
            "press_event": press_event,
            "press_candidate": self._press_candidate_frames > 0,
            "state": self._depth_state,
        }
        self._depth_last = state
        return press_event, state

    def _landmark_distance_px(self, hand_landmarks, index_a, index_b, frame_shape):
        """Pixel distance between two landmarks, using frame width/height."""
        height, width = frame_shape[:2]
        a = hand_landmarks[index_a]
        b = hand_landmarks[index_b]
        ax = a.x * width
        ay = a.y * height
        bx = b.x * width
        by = b.y * height
        return math.hypot(bx - ax, by - ay)

    def get_hand_size(self, results, frame_shape):
        """Distance in pixels from wrist (0) to middle-finger knuckle (9).

        Uses frame width/height separately because frames are not square.
        Returns None when no hand is detected or the size is too small to
        use as a stable reference.
        """
        if not results.hand_landmarks:
            return None

        hand_landmarks = results.hand_landmarks[0]
        size = self._landmark_distance_px(hand_landmarks, 0, 9, frame_shape)
        if size < 1:
            return None

        return size

    def _palm_span_px(self, results, index_a, index_b, frame_shape):
        """Pixels between two palm landmarks, or None if not measurable.

        Width/height are applied separately so non-square/aspect-ratio frames
        are handled correctly.
        """
        if not results.hand_landmarks:
            return None

        hand_landmarks = results.hand_landmarks[0]
        if len(hand_landmarks) <= max(index_a, index_b):
            return None

        try:
            span_px = self._landmark_distance_px(
                hand_landmarks, index_a, index_b, frame_shape
            )
        except (AttributeError, TypeError, IndexError):
            return None

        if not math.isfinite(span_px) or span_px < 1:
            return None

        return span_px

    def get_palm_width(self, results, frame_shape):
        """Apparent palm width in pixels: index (5) to pinky knuckle (17)."""
        return self._palm_span_px(results, 5, 17, frame_shape)

    def get_palm_length(self, results, frame_shape):
        """Apparent palm length in pixels: wrist (0) to middle knuckle (9)."""
        return self._palm_span_px(results, 0, 9, frame_shape)

    def get_distance_status(self, results, frame_shape):
        """Estimate relative hand distance and return a user-facing status.

        This is a RELATIVE estimate: the apparent palm width (landmarks 5-17)
        and palm length (0-9) are each compared to their reference size. It
        is NOT an accurate measurement in centimeters; palm size also varies
        between users. Turning the hand can only make a measurement look
        smaller, so the larger of the two ratios is used. The estimate is
        smoothed over time and warnings use hysteresis to avoid flicker.
        """
        palm_width = self.get_palm_width(results, frame_shape)
        palm_length = self.get_palm_length(results, frame_shape)

        ratios = [
            size / (reference if reference > 0 else 1.0)
            for size, reference in (
                (palm_width, self.reference_palm_width_px),
                (palm_length, self.reference_palm_length_px),
            )
            if size is not None
        ]

        if not ratios:
            # No hand detected: do not show misleading warnings.
            return {
                "palm_width": None,
                "palm_length": None,
                "distance_ratio": None,
                "warning": None,
            }

        # Smooth the ratio to reduce jitter/sudden small tracking changes.
        ratio = max(ratios)
        prev = self._smoothed_distance_ratio
        if prev is None:
            distance_ratio = ratio
        else:
            # Guard against bad config values.
            alpha = min(1.0, max(0.0, self.distance_smoothing_alpha))
            # If the measurement jumps unrealistically far, follow it faster
            # so the estimate recovers after tracking glitches/hand re-entry.
            if prev > 0 and not 0.4 <= ratio / prev <= 2.5:
                alpha = max(alpha, 0.6)
            distance_ratio = alpha * ratio + (1 - alpha) * prev
        self._smoothed_distance_ratio = distance_ratio

        min_ratio = self.min_palm_width_ratio
        max_ratio = self.max_palm_width_ratio
        hyst = max(0.0, self.distance_hysteresis_ratio)

        # Hysteresis: only clear a warning after moving back past the margin.
        if self._distance_state == "too_far":
            if distance_ratio >= min_ratio + hyst:
                self._distance_state = "ok"
        elif self._distance_state == "too_close":
            if distance_ratio <= max_ratio - hyst:
                self._distance_state = "ok"
        else:
            if distance_ratio < min_ratio:
                self._distance_state = "too_far"
            elif distance_ratio > max_ratio:
                self._distance_state = "too_close"
            else:
                self._distance_state = "ok"

        warning = None
        if self._distance_state == "too_far":
            warning = "Move closer"
        elif self._distance_state == "too_close":
            warning = "Move back"

        return {
            "palm_width": palm_width,
            "palm_length": palm_length,
            "distance_ratio": distance_ratio,
            "warning": warning,
        }

    def get_pinch_ratio(self, results, frame_shape):
        """Thumb-index distance divided by hand size, or None if unavailable."""
        if not results.hand_landmarks:
            return None

        hand_size = self.get_hand_size(results, frame_shape)
        if hand_size is None:
            return None

        hand_landmarks = results.hand_landmarks[0]
        thumb_tip = hand_landmarks[4]
        index_tip = hand_landmarks[8]

        height, width = frame_shape[:2]

        thumb_x = thumb_tip.x * width
        thumb_y = thumb_tip.y * height
        index_x = index_tip.x * width
        index_y = index_tip.y * height

        distance = math.hypot(index_x - thumb_x, index_y - thumb_y)
        return distance / hand_size

    def update_pinch(self, ratio):
        """True while pinching, with separate press and release limits.

        Starts below DEFAULT_PINCH_RATIO and ends above PINCH_RELEASE_RATIO,
        or as soon as the hand is lost (ratio is None).
        """
        limit = (
            self.PINCH_RELEASE_RATIO
            if getattr(self, "_pinch_held", False)
            else self.DEFAULT_PINCH_RATIO
        )
        self._pinch_held = ratio is not None and ratio < limit
        return self._pinch_held

    def is_pinching(self, results, frame_shape, threshold=DEFAULT_PINCH_RATIO):
        """True when the thumb-index pinch ratio is below the threshold.

        The threshold is a ratio (thumb-index distance / hand size), not pixels,
        so the same gesture works for different hand sizes and camera distances.
        """
        ratio = self.get_pinch_ratio(results, frame_shape)
        if ratio is None:
            return False

        return ratio < threshold

    def close(self):
        self.landmarker.close()
