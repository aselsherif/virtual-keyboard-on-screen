import time

import cv2


def process_frame(frame, tracker, keyboard):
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
    is_pinching = (
        pinch_ratio is not None
        and pinch_ratio < pinch_threshold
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

    return frame
