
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
        mark_pinch=False
    ):
        # Import MediaPipe lazily so pure-math helpers (hand size / pinch
        # ratio) can be tested without the webcam/runtime dependencies.
        import mediapipe as mp

        # Access MediaPipe Tasks API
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

    def detect(self, frame, timestamp_ms):
        import cv2
        import mediapipe as mp

        # Convert OpenCV BGR image to RGB
        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        # Create MediaPipe image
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

    def get_hand_size(self, results, frame_shape):
        """Distance in pixels from wrist (0) to middle-finger knuckle (9).

        Uses frame width/height separately because frames are not square.
        Returns None when no hand is detected or the size is too small to
        use as a stable reference.
        """
        if not results.hand_landmarks:
            return None

        hand_landmarks = results.hand_landmarks[0]
        wrist = hand_landmarks[0]
        middle_knuckle = hand_landmarks[9]

        height, width = frame_shape[:2]

        wrist_x = wrist.x * width
        wrist_y = wrist.y * height
        middle_x = middle_knuckle.x * width
        middle_y = middle_knuckle.y * height

        size = math.hypot(middle_x - wrist_x, middle_y - wrist_y)
        if size < 1:
            return None

        return size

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
