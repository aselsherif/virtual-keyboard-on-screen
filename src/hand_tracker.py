
import cv2
import math
from pathlib import Path

# Resolved from this file, so the app works from any working directory
DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"
)


class HandTracker:

    DEFAULT_PINCHING_DISTANCE = 30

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
    ):

        # Access MediaPipe Tasks API (lazy import so depth logic can be tested
        # without the mediapipe runtime).
        import mediapipe as mp

        self._mp = mp
        self.base_options = mp.tasks.BaseOptions
        self.vision = mp.tasks.vision
        self.MARK_PINCH = mark_pinch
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

    def is_pinching(self, results, frame_shape, threshold = DEFAULT_PINCHING_DISTANCE):

        if not results.hand_landmarks:
            return False

        hand_landmarks = results.hand_landmarks[0]

        thumb_tip = hand_landmarks[4]
        index_tip = hand_landmarks[8]

        height, width, _ = frame_shape

        thumb_x = int(thumb_tip.x * width)
        thumb_y = int(thumb_tip.y * height)

        index_x = int(index_tip.x * width)
        index_y = int(index_tip.y * height)

        distance = math.hypot(
            index_x - thumb_x,
            index_y - thumb_y
        )

        return distance < threshold

    def close(self):
        self.landmarker.close()
