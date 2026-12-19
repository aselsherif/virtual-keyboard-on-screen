"""Turn the app's cv2 drawing into commands a browser canvas can draw.

The keyboard, modals, status messages and hand skeleton are all drawn with
a few cv2 calls (rectangle, line, circle, putText) plus the two pixel
operations in drawing.py. While ``DrawRecorder.record()`` runs a frame, those
calls are swapped for recorders, so nothing is drawn: each call becomes a
small list such as ``["rect", x1, y1, x2, y2, "#rrggbb", thickness]``.

JavaScript (web/canvas_ops.js) draws the commands over the video. Python
never needs the camera pixels, so they are never copied into WASM.

Text layout still uses the real ``cv2.getTextSize``, so keys and labels
sit where they do in the desktop app. The width cv2 measured is sent with
each text command so the browser can stretch its own font to match.
"""

import sys

import numpy as np

from src.shared import drawing
from src.shared import hand_tracker
from src.shared import keyboard
from src.shared import modal
from src.shared import pipeline

# Modules that did ``import cv2`` at the top; hand_tracker also imports it
# inside methods, which sys.modules covers.
_CV2_MODULES = (keyboard, modal, pipeline, hand_tracker, drawing)


def _color(color):
    """cv2 BGR(A) color -> CSS hex."""
    b, g, r = (int(round(float(c))) for c in tuple(color)[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


def _point(point):
    return int(round(float(point[0]))), int(round(float(point[1])))


def _bind(args, kwargs, names, defaults):
    """Positional + keyword cv2-style arguments -> dict by name."""
    values = dict(defaults)
    values.update(zip(names, args))
    values.update(kwargs)
    return values


class _RecordingCV2:
    """Stands in for the cv2 module while a frame is recorded."""

    def __init__(self, real_cv2, ops):
        self._real = real_cv2
        self._ops = ops

    def __getattr__(self, name):
        # Constants, getTextSize, cvtColor, ... come from the real module
        return getattr(self._real, name)

    def flip(self, src, flip_code, *args, **kwargs):
        # The stand-in frame has no pixels; coordinates are already mirrored
        return src

    def rectangle(self, *args, **kwargs):
        a = _bind(args, kwargs, ("img", "pt1", "pt2", "color", "thickness"),
                  {"thickness": 1})
        self._ops.append(
            ["rect", *_point(a["pt1"]), *_point(a["pt2"]),
             _color(a["color"]), int(a["thickness"])]
        )
        return a["img"]

    def line(self, *args, **kwargs):
        a = _bind(args, kwargs, ("img", "pt1", "pt2", "color", "thickness"),
                  {"thickness": 1})
        self._ops.append(
            ["line", *_point(a["pt1"]), *_point(a["pt2"]),
             _color(a["color"]), int(a["thickness"])]
        )
        return a["img"]

    def circle(self, *args, **kwargs):
        a = _bind(args, kwargs, ("img", "center", "radius", "color", "thickness"),
                  {"thickness": 1})
        self._ops.append(
            ["circle", *_point(a["center"]), int(a["radius"]),
             _color(a["color"]), int(a["thickness"])]
        )
        return a["img"]

    def putText(self, *args, **kwargs):
        a = _bind(
            args, kwargs,
            ("img", "text", "org", "fontFace", "fontScale", "color", "thickness"),
            {"thickness": 1},
        )
        text = str(a["text"])
        (width, height), _ = self._real.getTextSize(
            text, a["fontFace"], a["fontScale"], int(a["thickness"])
        )
        self._ops.append(
            ["text", text, *_point(a["org"]), int(width), int(height),
             _color(a["color"]), int(a["thickness"])]
        )
        return a["img"]


class DrawRecorder:
    """Runs one frame of the app and returns its drawing as commands."""

    def __init__(self):
        import cv2

        self._real_cv2 = cv2
        self._real_blend_rect = drawing.blend_rect
        self._real_dim = drawing.dim
        self._real_brightness = pipeline.frame_brightness

    def record(self, run_frame, width, height, brightness):
        """Call ``run_frame(frame)`` and return the commands it drew.

        ``frame`` is a stand-in with the right shape but no pixels, and the
        brightness check returns ``brightness`` (measured by JavaScript).
        """
        ops = []
        fake_cv2 = _RecordingCV2(self._real_cv2, ops)
        # A read-only, zero-sized-in-memory frame: shape only
        frame = np.broadcast_to(np.zeros((1, 1, 3), np.uint8), (height, width, 3))

        def blend_rect(_frame, x1, y1, x2, y2, color, opacity):
            ops.append(["blend", int(x1), int(y1), int(x2), int(y2),
                        _color(color), float(opacity)])

        def dim(_frame, factor):
            ops.append(["dim", float(factor)])

        saved_modules = {m: m.cv2 for m in _CV2_MODULES if hasattr(m, "cv2")}
        saved_sys = sys.modules.get("cv2")
        try:
            for module in saved_modules:
                module.cv2 = fake_cv2
            sys.modules["cv2"] = fake_cv2
            drawing.blend_rect = blend_rect
            drawing.dim = dim
            pipeline.frame_brightness = lambda _frame: float(brightness)

            run_frame(frame)
        finally:
            for module, real in saved_modules.items():
                module.cv2 = real
            if saved_sys is not None:
                sys.modules["cv2"] = saved_sys
            drawing.blend_rect = self._real_blend_rect
            drawing.dim = self._real_dim
            pipeline.frame_brightness = self._real_brightness

        return ops
