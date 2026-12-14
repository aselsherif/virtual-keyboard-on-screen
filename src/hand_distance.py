"""How far the hand (and the index fingertip) is from the camera, in cm.

MediaPipe gives two views of the same hand:

* image landmarks: where each point is on screen (pixels),
* world landmarks: the hand's real 3D shape in meters, measured from the
  hand's own center (so they don't say where the camera is).

cv2.solvePnP finds the camera position that makes that 3D shape look like
those screen points. That gives the hand's real distance from the camera,
like judging how far a coin is from how big it looks, but with all 21
points, so a tilted hand isn't mistaken for a closer one.
"""

import cv2
import numpy as np

INDEX_TIP = 8


class HandDistanceEstimator:

    def __init__(self, focal_scale=1.0):
        # Focal length in pixels ~ image width for a typical laptop webcam
        # (~60 degrees field of view). Only changes in distance matter for
        # pressing, so a rough value is fine.
        self.focal_scale = focal_scale
        self.reset()

    def reset(self):
        self.rvec = None
        self.tvec = None

    def camera_matrix(self, width, height):
        focal = self.focal_scale * width
        return np.array([
            [focal, 0, width / 2],
            [0, focal, height / 2],
            [0, 0, 1],
        ], dtype=np.float64)

    def estimate(self, world_points, image_points, width, height):
        """world_points: 21x3 meters, image_points: 21x2 pixels.

        Returns a dict with hand_cm, tip_cm (distance from the camera)
        and error_px (how well the fit matches, lower is better),
        or None if the fit failed.
        """

        world = np.asarray(world_points, dtype=np.float64).reshape(-1, 3)
        image = np.asarray(image_points, dtype=np.float64).reshape(-1, 2)
        matrix = self.camera_matrix(width, height)
        no_distortion = np.zeros(4)

        if self.rvec is None:
            ok, rvec, tvec = cv2.solvePnP(
                world, image, matrix, no_distortion,
                flags=cv2.SOLVEPNP_SQPNP
            )
        else:
            # Start from the last frame's answer: steadier and faster
            ok, rvec, tvec = cv2.solvePnP(
                world, image, matrix, no_distortion,
                rvec=self.rvec.copy(), tvec=self.tvec.copy(),
                useExtrinsicGuess=True,
                flags=cv2.SOLVEPNP_ITERATIVE
            )

        if not ok or tvec[2, 0] <= 0:
            self.reset()
            return None

        self.rvec, self.tvec = rvec, tvec

        rotation, _ = cv2.Rodrigues(rvec)
        tip = rotation @ world[INDEX_TIP] + tvec[:, 0]

        projected, _ = cv2.projectPoints(
            world, rvec, tvec, matrix, no_distortion
        )
        error = np.linalg.norm(projected.reshape(-1, 2) - image, axis=1)

        return {
            "hand_cm": float(tvec[2, 0] * 100),
            "tip_cm": float(tip[2] * 100),
            "error_px": float(error.mean()),
        }

    def estimate_from_results(self, results, width, height):
        """Same, straight from MediaPipe results (first hand)."""

        if not results.hand_landmarks or not results.hand_world_landmarks:
            self.reset()
            return None

        world = [(p.x, p.y, p.z) for p in results.hand_world_landmarks[0]]
        image = [(p.x * width, p.y * height) for p in results.hand_landmarks[0]]
        return self.estimate(world, image, width, height)
