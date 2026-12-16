"""Lightweight FPS and per-frame processing-time metrics.

The desktop and Streamlit apps both call ``pipeline.process_frame``. This
module keeps the metric state and periodic logging separate from that pipeline
so the calculations can be tested without a webcam.
"""

import logging
import time
from pathlib import Path

DEFAULT_LOG_FILE = "performance.log"
DEFAULT_FPS_ALPHA = 0.1
DEFAULT_PROCESSING_ALPHA = 0.2
DEFAULT_WARMUP_FRAMES = 3
DEFAULT_MAX_FRAME_INTERVAL_SECONDS = 1.0
DEFAULT_LOG_INTERVAL_SECONDS = 1.0

_LOGGER_NAME = "virtual_keyboard.performance"
_configured_log_paths = set()


def _clamp_unit(value, default):
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = default
    return min(1.0, max(0.0, value))


def _configure_file_logger(log_file):
    """Return a logger that writes periodic summaries to ``log_file``.

    Logging failures must not stop the camera loop (for example on a hosted
    filesystem), so an unusable path simply disables file logging.
    """
    if not log_file:
        return None

    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    try:
        path = Path(log_file).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        key = str(path)

        if key not in _configured_log_paths:
            existing = [
                handler for handler in logger.handlers
                if isinstance(handler, logging.FileHandler)
                and getattr(handler, "baseFilename", None) == key
            ]
            if not existing:
                handler = logging.FileHandler(path, encoding="utf-8")
                handler.setFormatter(logging.Formatter(
                    "%(asctime)s %(levelname)s %(message)s"
                ))
                logger.addHandler(handler)
            _configured_log_paths.add(key)
    except OSError:
        # Preserve app behaviour if the location is not writable.
        return None

    return logger


class PerformanceTracker:
    """Track smoothed FPS and raw per-frame processing time.

    ``update`` is called once per processed frame. FPS is an exponential moving
    average of ``1 / (frame_start - previous_frame_start)``. The first
    ``warmup_frames`` frames and pauses longer than
    ``max_frame_interval_seconds`` are ignored so startup and hidden-tab
    delays do not drag the displayed value down.

    Processing time is supplied by the caller in seconds and is measured with
    ``time.perf_counter()`` around the per-frame work. The latest raw value is
    kept for display; a smoothed value and window statistics are used for
    periodic evaluation logs.
    """

    def __init__(
        self,
        *,
        fps_alpha=DEFAULT_FPS_ALPHA,
        processing_alpha=DEFAULT_PROCESSING_ALPHA,
        warmup_frames=DEFAULT_WARMUP_FRAMES,
        max_frame_interval_seconds=DEFAULT_MAX_FRAME_INTERVAL_SECONDS,
        log_interval_seconds=DEFAULT_LOG_INTERVAL_SECONDS,
        log_file=DEFAULT_LOG_FILE,
        logger=None,
    ):
        self.fps_alpha = _clamp_unit(fps_alpha, DEFAULT_FPS_ALPHA)
        self.processing_alpha = _clamp_unit(
            processing_alpha, DEFAULT_PROCESSING_ALPHA
        )
        self.warmup_frames = max(0, int(warmup_frames))
        self.max_frame_interval_seconds = max(
            0.0, float(max_frame_interval_seconds)
        )
        self.log_interval_seconds = max(0.05, float(log_interval_seconds))

        self.fps = None
        self.processing_ms = None
        self.smoothed_processing_ms = None

        self._last_frame_start = None
        self._frame_count = 0
        self._window_start = None
        self._window_frames = 0
        self._window_fps_samples = 0
        self._window_processing_sum = 0.0
        self._window_processing_min = None
        self._window_processing_max = None

        self.logger = logger if logger is not None else _configure_file_logger(
            log_file
        )

    def update(self, processing_seconds, frame_start=None):
        """Record one frame and return ``(fps, processing_ms)``."""
        now = time.perf_counter() if frame_start is None else float(frame_start)
        processing_ms = max(0.0, float(processing_seconds) * 1000.0)

        self.processing_ms = processing_ms
        if self.smoothed_processing_ms is None:
            self.smoothed_processing_ms = processing_ms
        else:
            self.smoothed_processing_ms = (
                self.processing_alpha * processing_ms
                + (1 - self.processing_alpha) * self.smoothed_processing_ms
            )

        self._frame_count += 1

        if self._window_start is None:
            self._window_start = now

        if self._last_frame_start is not None:
            interval = now - self._last_frame_start
            interrupted = (
                self.max_frame_interval_seconds > 0
                and interval > self.max_frame_interval_seconds
            )
            if interrupted:
                # A paused app/hidden tab is not a slow frame; restart the
                # logging window so it is not averaged into normal runs.
                self._reset_window(now)
            elif (
                interval > 0
                and self._frame_count > self.warmup_frames
            ):
                instant_fps = 1.0 / interval
                if self.fps is None:
                    self.fps = instant_fps
                else:
                    self.fps = (
                        self.fps_alpha * instant_fps
                        + (1 - self.fps_alpha) * self.fps
                    )
                self._window_fps_samples += 1

        self._last_frame_start = now
        self._record_processing(processing_ms)
        self._maybe_log(now)

        return self.fps, self.processing_ms

    def _record_processing(self, processing_ms):
        self._window_frames += 1
        self._window_processing_sum += processing_ms
        if (
            self._window_processing_min is None
            or processing_ms < self._window_processing_min
        ):
            self._window_processing_min = processing_ms
        if (
            self._window_processing_max is None
            or processing_ms > self._window_processing_max
        ):
            self._window_processing_max = processing_ms

    def _reset_window(self, now):
        self._window_start = now
        self._window_frames = 0
        self._window_fps_samples = 0
        self._window_processing_sum = 0.0
        self._window_processing_min = None
        self._window_processing_max = None

    def _maybe_log(self, now):
        if self.logger is None:
            return

        elapsed = now - self._window_start
        if elapsed < self.log_interval_seconds:
            return

        avg_processing = (
            self._window_processing_sum / self._window_frames
            if self._window_frames else 0.0
        )
        window_fps = (
            self._window_fps_samples / elapsed
            if self._window_fps_samples and elapsed > 0 else "n/a"
        )
        fps_ema = "n/a" if self.fps is None else f"{self.fps:.2f}"

        self.logger.info(
            "performance window_seconds=%.2f frames=%d fps_ema=%s "
            "fps_window=%s processing_ms_last=%.2f "
            "processing_ms_avg=%.2f processing_ms_min=%.2f "
            "processing_ms_max=%.2f",
            elapsed,
            self._window_frames,
            fps_ema,
            (
                f"{window_fps:.2f}"
                if isinstance(window_fps, float) else window_fps
            ),
            self.processing_ms,
            avg_processing,
            self._window_processing_min or 0.0,
            self._window_processing_max or 0.0,
        )
        self._reset_window(now)


def format_metrics(fps, processing_ms):
    """Return the on-screen text, for example ``FPS: 28.5 | Processing: 12.4 ms``."""
    fps_text = "--" if fps is None else f"{fps:.1f}"
    processing_text = "--" if processing_ms is None else f"{processing_ms:.1f}"
    return f"FPS: {fps_text} | Processing: {processing_text} ms"
