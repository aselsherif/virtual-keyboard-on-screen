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

    is_pinching = tracker.is_pinching(
        results,
        frame.shape
    )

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

    processing_seconds = time.perf_counter() - processing_start
    fps, processing_ms = performance.update(processing_seconds, frame_start)
    _draw_performance_metrics(frame, format_metrics(fps, processing_ms))

    return frame
