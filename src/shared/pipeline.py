import time

import cv2

from src.shared.performance import PerformanceTracker, format_metrics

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


def _draw_status_messages(frame, status, keyboard, distance_warning=None,
                          margin=20, gap=10):
    """Stack the mode indicator and the hand, lighting and distance hints
    in the bottom-right corner.

    The mode indicator always sits in the corner and hints stack above
    it, so they never overlap. Returns the left x of the column (the frame
    width if nothing was drawn), so the bottom metrics bar can stop short
    of it.
    """
    width = frame.shape[1]
    if keyboard.active_modal is not None:
        return width

    messages = [(f"Mode: {keyboard.mode} (M)", (0, 255, 0))]
    if status and status.get("low_lighting"):
        messages.append(("Low lighting", (0, 165, 255)))
    if status and status.get("no_hand"):
        # Show "No hand detected" whenever no hand is detected.
        # In dark frames we still show low lighting too so the user can tell
        # the likely cause.
        messages.append(("No hand detected", (0, 255, 255)))
    if distance_warning:
        color = (0, 255, 255) if distance_warning == "Move closer" else (0, 165, 255)
        messages.append((f"Distance: {distance_warning}", color))

    font, scale, thickness, pad, box_h = cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2, 10, 38
    right = width - margin
    bottom = frame.shape[0] - margin
    left_edge = width
    # Bottom-up, so the first message (the mode) sits in the corner.
    for text, color in messages:
        (text_w, _), _ = cv2.getTextSize(text, font, scale, thickness)
        left = right - text_w - 2 * pad
        top = bottom - box_h
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, text, (left + pad, top + 27), font, scale, color, thickness)
        left_edge = min(left_edge, left)
        bottom = top - gap
    return left_edge


_default_metrics = None


def _get_default_metrics():
    """Fallback for callers that do not inject a tracker explicitly."""
    global _default_metrics
    if _default_metrics is None:
        _default_metrics = PerformanceTracker()
    return _default_metrics


def _draw_bottom_metrics(frame, texts, margin=20, gap=10, right_limit=None):
    """Draw metric boxes left to right along the bottom of the frame.

    A box that would run past ``right_limit`` (default: the right margin)
    wraps onto a new row above.
    """
    font, scale, thickness, pad = cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2, 10
    height, width = frame.shape[:2]
    limit = width - margin if right_limit is None else min(width - margin, right_limit)

    rows = [[]]
    row_width = 0
    for text in texts:
        (text_w, _), _ = cv2.getTextSize(text, font, scale, thickness)
        box_w = text_w + 2 * pad
        if rows[-1] and margin + row_width + box_w > limit:
            rows.append([])
            row_width = 0
        rows[-1].append((text, box_w))
        row_width += box_w + gap

    box_h = 35
    bottom = height - margin
    for row in reversed(rows):
        top = bottom - box_h
        x = margin
        for text, box_w in row:
            cv2.rectangle(frame, (x, top), (x + box_w, bottom), (0, 0, 0), cv2.FILLED)
            cv2.putText(
                frame, text, (x + pad, top + 25), font, scale, (0, 255, 255), thickness
            )
            x += box_w + gap
        bottom = top - gap


def process_frame(frame, tracker, keyboard, status_tracker=None, metrics=None):
    """Run one webcam frame through tracking, typing and drawing.

    Shared by the desktop app (src/desktop) and the web app, so both
    behave the same. Returns the mirrored frame with everything drawn on it.

    ``status_tracker`` (FrameStatusTracker) and ``metrics``
    (PerformanceTracker) should persist between frames; when omitted, a
    shared per-process instance is used.
    """
    performance = metrics if metrics is not None else _get_default_metrics()

    # Frame starts are used for FPS only. Processing time below excludes
    # camera capture/WaitKey and this metrics overlay.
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

    # Hand gestures (can be turned off in settings): two open palms facing
    # the screen show the keyboard; a thumb up confirms the open modal or,
    # when there is none, hides the keyboard
    thumb_up = False
    if keyboard.gestures_enabled:
        thumb_up = tracker.shows_thumb_up(results, frame.shape)
        if tracker.update_open_palms(results) and keyboard.active_modal is None:
            keyboard.set_keyboard_visible(True)
        if tracker.update_thumb_up(results, frame.shape):
            keyboard.confirm_or_hide()
    else:
        tracker.reset_gestures()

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

    # A thumb up is a gesture, not typing: don't press the key behind it
    if thumb_up:
        hovered_key = None

    # Pointing with only the index finger moves the text caret
    keyboard.follow_finger(tracker.update_pointing(results))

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

    # Distance hint is skipped when no hand is detected (the tracker gives
    # no warning then), to avoid misleading/overlapping UI.
    warning = distance_status.get("warning") if distance_status else None
    hints_left = _draw_status_messages(
        frame, tracker_status, keyboard, distance_warning=warning
    )

    # Measure after all app work (tracking, typing and UI drawing), but
    # before the metrics overlay itself, so the overlay is not counted.
    processing_seconds = time.perf_counter() - processing_start
    fps, processing_ms = performance.update(processing_seconds, frame_start)

    # All live metrics sit in one bar at the bottom of the screen.
    metric_texts = [format_metrics(fps, processing_ms)]
    if keyboard.mode == keyboard.PINCH_MODE and pinch_ratio is not None:
        metric_texts.append(f"Pinch: {pinch_ratio:.2f} / {pinch_threshold:.2f}")
    if keyboard.mode == keyboard.DEPTH_MODE:
        metric_texts.append(keyboard.format_depth_debug(depth_state))
    if keyboard.show_metrics:
        _draw_bottom_metrics(frame, metric_texts, right_limit=hints_left - 10)

    return frame
