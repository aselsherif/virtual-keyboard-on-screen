import time

import cv2

from performance import PerformanceTracker, format_metrics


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


def process_frame(frame, tracker, keyboard, metrics=None):
    """Run one webcam frame through tracking, typing and drawing.

    Shared by the desktop app (main.py) and the Streamlit app, so both
    behave the same. Returns the mirrored frame with everything drawn on it.

    ``metrics`` should be a persistent PerformanceTracker; when omitted, one
    is created per process so state survives between frames.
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

    distance_status = tracker.get_distance_status(results, frame.shape)

    keyboard.update(
        hovered_key,
        is_pinching
    )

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
        y = 175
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
