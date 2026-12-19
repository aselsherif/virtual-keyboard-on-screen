"""Drawing operations that work on the frame's pixels.

Everything else on screen is drawn with plain cv2 shapes and text. These
two operations read the pixels that are already there, so they live here
as named functions: the browser versions (draw_recorder.py) swap them for
"draw this on the canvas" commands instead of touching pixels.
"""

import cv2


def blend_rect(frame, x1, y1, x2, y2, color, opacity):
    """Paint a see-through rectangle of ``color`` over the frame."""
    region = frame[y1:y2, x1:x2]
    solid = region.copy()
    solid[:] = color
    cv2.addWeighted(solid, opacity, region, 1 - opacity, 0, dst=region)


def dim(frame, factor):
    """Darken the whole frame, keeping ``factor`` of its brightness."""
    frame[:] = (frame * factor).astype(frame.dtype)
