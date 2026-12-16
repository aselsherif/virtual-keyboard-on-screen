
import math
from pathlib import Path

# Resolved from this file, so the app works from any working directory
DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"
)


class HandTracker:

    # Pinch threshold as a ratio of hand size (thumb-index distance / hand size).
    # At arm's length on a 1280x720 frame the wrist-to-middle-knuckle distance
    # (landmarks 0 -> 9) is typically ~175 px. The old fixed 30 px threshold
    # gives 30 / 175 ~= 0.17, so 0.17 preserves the same feel for an average hand.
    DEFAULT_PINCH_RATIO = 0.17

    # Relative distance estimate (not centimeters). Uses apparent palm width
    # (landmarks 5=index knuckle, 17=pinky knuckle) in pixels.
    # Reference is a typical palm width at a comfortable arm's-length distance
    # on a 1280-wide frame; calibrate per user/camera for better hints.
    REFERENCE_PALM_WIDTH_PX = 120.0
    # Recommended working range as ratios around the reference palm width.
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
        max_hands=1,
        detection_confidence=0.7,
        presence_confidence=0.7,
        tracking_confidence=0.7,
        mark_pinch=False,
        depth_press_delta=DEPTH_PRESS_DELTA,
        depth_release_delta=DEPTH_RELEASE_DELTA,
        depth_baseline_alpha=DEPTH_BASELINE_ALPHA,
        depth_stable_frames=DEPTH_STABLE_FRAMES,
        reference_palm_width_px=REFERENCE_PALM_WIDTH_PX,
        min_palm_width_ratio=MIN_PALM_WIDTH_RATIO,
        max_palm_width_ratio=MAX_PALM_WIDTH_RATIO,
        distance_smoothing_alpha=DISTANCE_SMOOTHING_ALPHA,
        distance_hysteresis_ratio=DISTANCE_HYSTERESIS_RATIO,
    ):
        # Import MediaPipe lazily so pure-math helpers (hand size / pinch
        # ratio) and depth logic can be tested without the mediapipe runtime.
        import mediapipe as mp

        self._mp = mp
        self.base_options = mp.tasks.BaseOptions
        self.vision = mp.tasks.vision
        self.MARK_PINCH = mark_pinch

        # Distance-estimate configuration (relative, not centimeters).
        self.reference_palm_width_px = float(reference_palm_width_px)
        self.min_palm_width_ratio = float(min_palm_width_ratio)
        self.max_palm_width_ratio = float(max_palm_width_ratio)
        self.distance_smoothing_alpha = float(distance_smoothing_alpha)
        self.distance_hysteresis_ratio = float(distance_hysteresis_ratio)

        # Smoothed state for distance hinting.
        self._smoothed_palm_width = None
        self._distance_state = "ok"  # one of: ok, too_far, too_close

        # Configure the hand landmarker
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

        # Initialize the pretrained model
        self.landmarker = (
            self.vision.HandLandmarker.create_from_options(options)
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

        return results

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

    def get_palm_width(self, results, frame_shape):
        """Apparent palm width in pixels (landmarks 5 and 17).

        Landmarks 5 (index knuckle) and 17 (pinky knuckle) span the palm.
        Width/height are applied separately so non-square/aspect-ratio frames
        are handled correctly. Returns None when no valid hand is detected.
        """
        if not results.hand_landmarks:
            return None

        hand_landmarks = results.hand_landmarks[0]
        if len(hand_landmarks) <= 17:
            return None

        try:
            width_px = self._landmark_distance_px(hand_landmarks, 5, 17, frame_shape)
        except (AttributeError, TypeError, IndexError):
            return None

        if not math.isfinite(width_px) or width_px < 1:
            return None

        return width_px

    def get_distance_status(self, results, frame_shape):
        """Estimate relative hand distance and return a user-facing status.

        This is a RELATIVE estimate based on apparent palm width (landmarks
        5-17) compared to REFERENCE_PALM_WIDTH_PX. It is NOT an accurate
        measurement in centimeters; palm size also varies between users.
        The estimate is smoothed over time and warnings use hysteresis to
        avoid flicker.
        """
        palm_width = self.get_palm_width(results, frame_shape)

        if palm_width is None:
            # No hand detected: do not show misleading warnings.
            return {
                "palm_width": None,
                "smoothed_palm_width": self._smoothed_palm_width,
                "distance_ratio": None,
                "warning": None,
            }

        # Smooth palm width to reduce jitter/sudden small tracking changes.
        if self._smoothed_palm_width is None:
            self._smoothed_palm_width = palm_width
        else:
            alpha = self.distance_smoothing_alpha
            # Guard against bad config values.
            alpha = min(1.0, max(0.0, alpha))
            # If the measurement jumps unrealistically far, follow it faster
            # so the estimate recovers after tracking glitches/hand re-entry.
            prev = self._smoothed_palm_width
            if prev > 0:
                change_ratio = palm_width / prev
                if change_ratio > 2.5 or change_ratio < 0.4:
                    alpha = max(alpha, 0.6)
            self._smoothed_palm_width = (
                alpha * palm_width + (1 - alpha) * prev
            )

        smoothed = self._smoothed_palm_width
        reference = self.reference_palm_width_px if self.reference_palm_width_px > 0 else 1.0
        distance_ratio = smoothed / reference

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
            "smoothed_palm_width": smoothed,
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
