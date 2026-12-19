import logging
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.performance import PerformanceTracker, format_metrics


class ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)


class TestFormatMetrics(unittest.TestCase):
    def test_formats_fps_and_processing_time(self):
        self.assertEqual(
            format_metrics(28.54, 12.36),
            "FPS: 28.5 | Processing: 12.4 ms"
        )

    def test_handles_missing_fps(self):
        self.assertEqual(
            format_metrics(None, 8.0),
            "FPS: -- | Processing: 8.0 ms"
        )


class TestPerformanceTracker(unittest.TestCase):
    def make_tracker(self, **kwargs):
        kwargs.setdefault("log_file", None)
        kwargs.setdefault("log_interval_seconds", 100.0)
        return PerformanceTracker(**kwargs)

    def test_warmup_and_ema_smoothing(self):
        tracker = self.make_tracker(
            fps_alpha=0.5,
            warmup_frames=1,
            max_frame_interval_seconds=10.0,
        )

        first = tracker.update(0.010, frame_start=0.0)
        self.assertIsNone(first[0])
        self.assertTrue(math.isclose(first[1], 10.0))

        second = tracker.update(0.020, frame_start=1.0)
        self.assertTrue(math.isclose(second[0], 1.0))

        third = tracker.update(0.030, frame_start=1.2)
        # Instant FPS is 5.0; EMA with alpha 0.5 from 1.0 gives 3.0.
        self.assertTrue(math.isclose(third[0], 3.0))
        self.assertTrue(math.isclose(third[1], 30.0))

    def test_startup_and_paused_intervals_do_not_lower_fps(self):
        tracker = self.make_tracker(
            fps_alpha=1.0,
            warmup_frames=2,
            max_frame_interval_seconds=1.0,
        )

        tracker.update(0.01, frame_start=0.0)
        # Long startup delay: skipped by warmup_frames.
        tracker.update(0.01, frame_start=5.0)
        self.assertIsNone(tracker.fps)

        tracker.update(0.01, frame_start=5.1)
        self.assertTrue(math.isclose(tracker.fps, 10.0))

        # Paused app/hidden tab: too long to be a real frame interval.
        tracker.update(0.01, frame_start=100.0)
        self.assertTrue(math.isclose(tracker.fps, 10.0))

    def test_logs_one_periodic_summary_with_fps_and_processing_time(self):
        handler = ListHandler()
        logger = logging.getLogger("test.performance.metrics")
        logger.handlers.clear()
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)

        tracker = PerformanceTracker(
            logger=logger,
            fps_alpha=1.0,
            warmup_frames=0,
            log_interval_seconds=1.0,
        )

        tracker.update(0.010, frame_start=0.0)
        tracker.update(0.020, frame_start=0.5)
        tracker.update(0.030, frame_start=1.0)

        summaries = [
            record.getMessage() for record in handler.records
            if record.getMessage().startswith("performance window")
        ]
        self.assertEqual(len(summaries), 1)
        message = summaries[0]
        self.assertIn("fps_ema=2.00", message)
        self.assertIn("processing_ms_last=30.00", message)
        self.assertIn("processing_ms_avg=20.00", message)
        self.assertIn("processing_ms_min=10.00", message)
        self.assertIn("processing_ms_max=30.00", message)


if __name__ == "__main__":
    unittest.main()
