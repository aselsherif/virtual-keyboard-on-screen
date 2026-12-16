import time

import cv2


# Brightness/quality thresholds are configurable and intentionally simple.
# Mean grayscale brightness is in [0, 255].
LOW_LIGHT_BRIGHTNESS_THRESHOLD = 55.0
GOOD_LIGHT_BRIGHTNESS_THRESHOLD = 70.0
LOW_LIGHT_FRAMES_ON = 4
LOW_LIGHT_FRAMES_OFF = 6
NO_HAND_FRAMES_ON = 5
NO_HAND_FRAMES_OFF = 2


def frame_brightness(frame):
    """Average grayscale brightness (0-255). Lightweight for real-time use."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(gray.mean())


class FrameStatusTracker:
    """Temporal smoothing for hand/lighting warnings to avoid flicker."""

    def __init__(
        self,
        low_light_on=LOW_LIGHT_FRAMES_ON,
        low_light_off=LOW_LIGHT_FRAMES_OFF,
        no_hand_on=NO_HAND_FRAMES_ON,
        no_hand_off=NO_HAND_FRAMES_OFF,
        low_light_threshold=LOW_LIGHT_BRIGHTNESS_THRESHOLD,
        good_light_threshold=GOOD_LIGHT_BRIGHTNESS_THRESHOLD,
    ):
        self.low_light_on = max(1, int(low_light_on))
        self.low_light_off = max(1, int(low_light_off))
        self.no_hand_on = max(1, int(no_hand_on))
        self.no_hand_off = max(1, int(no_hand_off))
        self.low_light_threshold = float(low_light_threshold)
        self.good_light_threshold = float(good_light_threshold)

        self._low_light = False
        self._low_light_count = 0
        self._good_light_count = 0
        self._no_hand = False
        self._no_hand_count = 0
        self._hand_seen_count = 0

    def update(self, hand_detected, brightness):
        """Update warning state.

        Returns dict with:
        - low_lighting: bool (frame is genuinely dark for sustained period)
        - no_hand: bool (no hand detected for sustained period)
        - tracking_lost: bool (bright enough but no hand detected)
        """
        is_dark = brightness < self.low_light_threshold
        is_bright_enough = brightness >= self.good_light_threshold

        # Low lighting hysteresis/smoothing.
        if is_dark:
            self._low_light_count += 1
            self._good_light_count = 0
            if not self._low_light and self._low_light_count >= self.low_light_on:
                self._low_light = True
        elif is_bright_enough:
            self._good_light_count += 1
            self._low_light_count = 0
            if self._low_light and self._good_light_count >= self.low_light_off:
                self._low_light = False
        else:
            # Middle band: keep current state to avoid flicker.
            self._low_light_count = 0
            self._good_light_count = 0

        # No-hand smoothing.
        if hand_detected:
            self._hand_seen_count += 1
            self._no_hand_count = 0
            if self._no_hand and self._hand_seen_count >= self.no_hand_off:
                self._no_hand = False
        else:
            self._no_hand_count += 1
            self._hand_seen_count = 0
            if not self._no_hand and self._no_hand_count >= self.no_hand_on:
                self._no_hand = True

        tracking_lost = self._no_hand and not self._low_light and is_bright_enough
        return {
            "brightness": brightness,
            "low_lighting": self._low_light,
            "no_hand": self._no_hand,
            "tracking_lost": tracking_lost,
        }


_default_status_tracker = None


def _get_status_tracker():
    global _default_status_tracker
    if _default_status_tracker is None:
        _default_status_tracker = FrameStatusTracker()
    return _default_status_tracker


def _draw_status_messages(frame, status, keyboard):
    """Draw warnings below status boxes, above keyboard area."""
    if not status or keyboard.active_modal is not None:
        return
    messages = []
    if status.get("low_lighting"):
        messages.append(("Low lighting", (0, 165, 255)))
    if status.get("no_hand"):
        # Show "No hand detected" whenever no hand is detected.
        # In dark frames we still show low lighting too so the user can tell
        # the likely cause.
        messages.append(("No hand detected", (0, 255, 255)))

    if not messages:
        return

    # Place under the mode/language status boxes (y=110..145), left side.
    # In DEPTH mode move warnings down so the depth debug box stays readable.
    x = 50
    y = 220 if keyboard.mode == getattr(keyboard, "DEPTH_MODE", "DEPTH") else 180
    for text, color in messages:
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        cv2.rectangle(frame, (x - 8, y - th - 8), (x + tw + 8, y + 8), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        y += th + 18


def process_frame(frame, tracker, keyboard, status_tracker=None):
    """Run one webcam frame through tracking, typing and drawing.

    Shared by the desktop app (main.py) and the Streamlit app, so both
    behave the same. Returns the mirrored frame with everything drawn on it.
    """

    # Flip the frame horizontally (mirror effect)
    frame = cv2.flip(frame, 1)

    # Generate monotonically increasing timestamp
    timestamp_ms = time.monotonic_ns() // 1_000_000

    # Detect hands
    results = tracker.detect(
        frame,
        timestamp_ms
    )

    hand_detected = bool(results.hand_landmarks)
    brightness = frame_brightness(frame)
    tracker_status = (status_tracker or _get_status_tracker()).update(
        hand_detected, brightness
    )

    # Get index fingertip position
    finger_position = tracker.get_index_finger_position(
        results,
        frame.shape
    )

    hovered_key = keyboard.get_hovered_key(
        finger_position,
        frame.shape
    )

    is_pinching = tracker.is_pinching(
        results,
        frame.shape
    )
    depth_press_event = False
    depth_state = tracker.get_depth_state()
    if keyboard.mode == keyboard.DEPTH_MODE:
        depth_press_event, depth_state = tracker.detect_depth_press(results)
    else:
        # Keep tracker state clean when leaving depth mode.
        if depth_state.get("available") or depth_state.get("pressed"):
            tracker.reset_depth_state(keep_baseline=False)

    keyboard.update(
        hovered_key,
        is_pinching=is_pinching,
        is_depth_press=depth_press_event,
    )
    if keyboard.mode == keyboard.DEPTH_MODE:
        keyboard.sync_depth_release(depth_state.get("pressed", False))

    # Text area first, so a modal can dim it
    keyboard.draw_text_area(frame)
    keyboard.draw(frame, hovered_key)

    # Draw the hand (and the thumb dot) and the cursor last,
    # so they stay visible over the keyboard and any modal
    tracker.draw_landmarks(
        frame,
        results
    )

    if finger_position:

        x, y = finger_position

        cv2.circle(
            frame,
            (x, y),
            15,
            (255, 0, 0),
            cv2.FILLED
        )

        cv2.putText(
            frame,
            f"X: {x}, Y: {y}",
            (x + 20, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

    keyboard.draw_depth_debug(frame, depth_state if keyboard.mode == keyboard.DEPTH_MODE else None)
    _draw_status_messages(frame, tracker_status, keyboard)

    return frame
