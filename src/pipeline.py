import time

import cv2

from performance import PerformanceTracker, format_metrics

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
    """Draw warnings below status boxes, above keyboard area.

    Returns the bottom y of the last drawn box (0 if nothing was drawn), so
    other hints can be placed below without overlapping.
    """
    if not status or keyboard.active_modal is not None:
        return 0
    messages = []
    if status.get("low_lighting"):
        messages.append(("Low lighting", (0, 165, 255)))
    if status.get("no_hand"):
        # Show "No hand detected" whenever no hand is detected.
        # In dark frames we still show low lighting too so the user can tell
        # the likely cause.
        messages.append(("No hand detected", (0, 255, 255)))

    if not messages:
        return 0

    # Place under the mode/language status boxes (y=110..145), left side.
    # In DEPTH mode move warnings down so the depth debug box stays readable.
    x = 50
    y = 220 if keyboard.mode == getattr(keyboard, "DEPTH_MODE", "DEPTH") else 180
    bottom = 0
    for text, color in messages:
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        cv2.rectangle(frame, (x - 8, y - th - 8), (x + tw + 8, y + 8), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        bottom = y + 8
        y += th + 18
    return bottom


_default_metrics = None


def _get_default_metrics():
    """Fallback for callers that do not inject a tracker explicitly."""
    global _default_metrics
    if _default_metrics is None:
        _default_metrics = PerformanceTracker()
    return _default_metrics


def _draw_performance_metrics(frame, text):
    """Draw the metrics overlay outside the measured processing time."""
    x, y = 900, 180
    (text_width, text_height), _ = cv2.getTextSize(
        text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
    )
    cv2.rectangle(
        frame,
        (x - 10, y - text_height - 10),
        (x + text_width + 10, y + 10),
        (0, 0, 0),
        cv2.FILLED
    )
    cv2.putText(
        frame,
        text,
        (x, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 255),
        2
    )


def process_frame(frame, tracker, keyboard, status_tracker=None, metrics=None):
    """Run one webcam frame through tracking, typing and drawing.

    Shared by the desktop app (main.py) and the Streamlit app, so both
    behave the same. Returns the mirrored frame with everything drawn on it.

    ``status_tracker`` (FrameStatusTracker) and ``metrics``
    (PerformanceTracker) should persist between frames; when omitted, a
    shared per-process instance is used.
    """
    performance = metrics if metrics is not None else _get_default_metrics()

    # Frame starts are used for FPS only. Processing time below excludes
    # camera capture/WaitKey/WebRTC transport and this metrics overlay.
    frame_start = time.perf_counter()
    processing_start = frame_start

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

    pinch_ratio = tracker.get_pinch_ratio(results, frame.shape)
    pinch_threshold = tracker.DEFAULT_PINCH_RATIO
    # Pinch is already hand-size-relative (thumb-index / hand size), so we do
    # not apply palm-distance compensation again to avoid double scaling.
    is_pinching = (
        pinch_ratio is not None
        and pinch_ratio < pinch_threshold
    )
    depth_press_event = False
    depth_state = tracker.get_depth_state()
    if keyboard.mode == keyboard.DEPTH_MODE:
        depth_press_event, depth_state = tracker.detect_depth_press(results)
    else:
        # Keep tracker state clean when leaving depth mode.
        if depth_state.get("available") or depth_state.get("pressed"):
            tracker.reset_depth_state(keep_baseline=False)

    distance_status = tracker.get_distance_status(results, frame.shape)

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
    status_bottom = _draw_status_messages(frame, tracker_status, keyboard)

    # Show the live pinch ratio for tuning. Placed on the status line, to
    # the right of the mode/language boxes, so it stays off the keyboard keys.
    if pinch_ratio is not None:
        cv2.putText(
            frame,
            f"Pinch: {pinch_ratio:.2f} / {pinch_threshold:.2f}",
            (430, 135),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

    # Relative distance warning (not shown when no hand is detected or when a
    # modal is open, to avoid misleading/overlapping UI).
    warning = distance_status.get("warning") if distance_status else None
    if warning and keyboard.active_modal is None:
        text = f"Distance: {warning}"
        (text_w, text_h), _ = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
        )
        x = 50
        # Stack below the hand/lighting warnings (and, in DEPTH mode, below
        # the depth debug box) so they never overlap.
        min_y = 220 if keyboard.mode == keyboard.DEPTH_MODE else 175
        y = max(min_y, status_bottom + text_h + 18)
        # Keep the hint above the keyboard area. If the layout is tight, fall
        # back to the right side of the status line.
        keys = keyboard.get_keys(frame.shape)
        keyboard_top = min(key["y"] for key in keys) if keys else frame.shape[0]
        if y + 10 > keyboard_top:
            x = 700
            y = 135
        cv2.rectangle(
            frame,
            (x - 10, y - text_h - 10),
            (x + text_w + 10, y + 10),
            (0, 0, 0),
            cv2.FILLED
        )
        color = (0, 255, 255) if warning == "Move closer" else (0, 165, 255)
        cv2.putText(
            frame,
            text,
            (x, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )

    # Measure after all app work (tracking, typing and UI drawing), but
    # before the metrics overlay itself, so the overlay is not counted.
    processing_seconds = time.perf_counter() - processing_start
    fps, processing_ms = performance.update(processing_seconds, frame_start)
    _draw_performance_metrics(frame, format_metrics(fps, processing_ms))

    return frame
