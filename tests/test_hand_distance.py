"""HandDistanceEstimator on synthetic hands: a known 3D hand shape is
placed at a known distance, projected to the screen, and the estimator
must find that distance again. No webcam needed.
"""

import os
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from hand_distance import HandDistanceEstimator  # noqa: E402

WIDTH, HEIGHT = 1280, 720


def hand_shape():
    """21 points (meters) roughly shaped like an open right hand, palm
    facing the camera, centered on the palm."""

    wrist = [0.0, 0.05, 0.0]
    points = [wrist]
    # Thumb, index, middle, ring, little: base x and finger direction
    fingers = [(-0.035, (-0.6, -0.8)), (-0.02, (0, -1)), (0.0, (0, -1)),
               (0.02, (0, -1)), (0.038, (0.1, -1))]
    for base_x, (dx, dy) in fingers:
        for joint in range(1, 5):
            step = 0.022 * joint
            points.append([base_x + dx * step, 0.01 + dy * step,
                           -0.003 * joint])
    return np.array(points)


def project(world, distance_m, rotation_deg=(0, 0, 0), shift=(0, 0)):
    estimator = HandDistanceEstimator()
    rvec = np.radians(np.array(rotation_deg, dtype=np.float64))
    tvec = np.array([shift[0], shift[1], distance_m], dtype=np.float64)
    image, _ = cv2.projectPoints(
        world, rvec, tvec, estimator.camera_matrix(WIDTH, HEIGHT),
        np.zeros(4)
    )
    return image.reshape(-1, 2)


class HandDistanceTests(unittest.TestCase):

    def test_finds_known_distance(self):
        world = hand_shape()
        for distance in (0.4, 0.6, 0.8):
            result = HandDistanceEstimator().estimate(
                world, project(world, distance), WIDTH, HEIGHT
            )
            self.assertAlmostEqual(result["hand_cm"], distance * 100,
                                   delta=0.5)
            self.assertLess(result["error_px"], 0.5)

    def test_tilted_hand_is_not_closer(self):
        world = hand_shape()
        result = HandDistanceEstimator().estimate(
            world, project(world, 0.6, rotation_deg=(30, 25, 10),
                           shift=(0.1, -0.05)),
            WIDTH, HEIGHT
        )
        self.assertAlmostEqual(result["hand_cm"], 60, delta=0.5)

    def test_hand_push_moves_fingertip_closer(self):
        world = hand_shape()
        estimator = HandDistanceEstimator()
        before = estimator.estimate(world, project(world, 0.6),
                                    WIDTH, HEIGHT)
        after = estimator.estimate(world, project(world, 0.57),
                                   WIDTH, HEIGHT)
        self.assertAlmostEqual(before["tip_cm"] - after["tip_cm"], 3.0,
                               delta=0.3)

    def test_finger_push_moves_fingertip_closer(self):
        world = hand_shape()
        pushed = world.copy()
        pushed[6:9, 2] -= np.array([0.01, 0.02, 0.03])  # index bends in
        estimator = HandDistanceEstimator()
        before = estimator.estimate(world, project(world, 0.6),
                                    WIDTH, HEIGHT)
        after = estimator.estimate(pushed, project(pushed, 0.6),
                                   WIDTH, HEIGHT)
        self.assertAlmostEqual(before["tip_cm"] - after["tip_cm"], 3.0,
                               delta=0.5)


if __name__ == "__main__":
    unittest.main()
