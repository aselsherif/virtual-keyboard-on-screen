
import cv2
import math
import mediapipe as mp


class HandTracker:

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
        model_path="models/hand_landmarker.task",
        max_hands=1,
        detection_confidence=0.7,
        presence_confidence=0.7,
        tracking_confidence=0.7,
        mark_pinch=False
    ):

        # Access MediaPipe Tasks API
        self.base_options = mp.tasks.BaseOptions
        self.vision = mp.tasks.vision
        self.MARK_PINCH = mark_pinch
        # Configure the hand landmarker
        options = self.vision.HandLandmarkerOptions(
            base_options=self.base_options(
                model_asset_path=model_path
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

        #Initialize the press gesture variables
        self.previous_z = None
        self.press_active = False

    def detect(self, frame, timestamp_ms):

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

    def is_pinching(self, results, frame_shape, threshold=30):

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


    def is_pressing(self, results, threshold=0.03):
        if not results.hand_landmarks:
            self.previous_z = None
            self.press_active = False
            return False

        # Get the index fingertip
        index_tip = results.hand_landmarks[0][8]
        current_z = index_tip.z

        # Initialize the baseline and press state
        if self.previous_z is None:
            self.previous_z = current_z
            self.press_active = False
            return False

        # Detect movement toward the camera
        depth_change = self.previous_z - current_z

        # Update the previous depth
        self.previous_z = current_z

        # Register only one press until the finger resets
        if not self.press_active and depth_change > threshold:
            self.press_active = True
            return True

        # Allow another press after the finger returns
        if self.press_active and depth_change < 0:
            self.press_active = False

        return False

    def close(self):
        self.landmarker.close()
