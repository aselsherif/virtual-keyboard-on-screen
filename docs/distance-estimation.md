# Relative Hand Distance

The app estimates hand distance **relative to a reference**, not in centimeters.
It uses the apparent palm width between MediaPipe landmarks 5 and 17 (index and
pinky knuckles) in pixels, so apparent size changes as the hand moves closer to
or farther from the camera.

## How the estimate works

For a frame of `height x width`:

```
palm_width_px = hypot(
    (x17 - x5) * width,
    (y17 - y5) * height
)
```

Width and height are used separately, so non-square frames and different aspect
ratios are handled correctly.

The smoothed relative distance ratio is:

```
distance_ratio = smoothed_palm_width_px / reference_palm_width_px
```

- `distance_ratio > 1`: hand appears larger than the reference (closer).
- `distance_ratio < 1`: hand appears smaller than the reference (farther).

This is **not** an accurate measurement in centimeters. Palm size varies
between users, and camera FOV/resolution also affect apparent size.

## Calibration / choosing the reference palm width

`HandTracker(reference_palm_width_px=...)` sets the palm width in pixels that
should count as the "normal" distance. The default is `120 px` for a 1280-wide
frame at a comfortable arm's-length distance.

To calibrate:
1. Sit at a comfortable typing distance.
2. Show the live ratio in the UI (or log `get_distance_status()`).
3. Read the palm width when the hand is steady.
4. Pass that value as `reference_palm_width_px` (or update the class default).

Because the width is in pixels, a different frame width changes the reference:
scale it roughly with the frame width (e.g. 60 px on a 640-wide frame).

## Recommended working range and hints

Hints use the smoothed palm-width ratio (configurable):

- `Move closer` when `distance_ratio < min_palm_width_ratio` (default `0.65`).
- `Move back` when `distance_ratio > max_palm_width_ratio` (default `1.45`).

Hysteresis (`distance_hysteresis_ratio`, default `0.08`) prevents flicker: a
warning is only cleared after the ratio moves back past the margin. Missing
hands and invalid palm measurements produce no warning.

Tune the min/max ratios if users are often outside the range while typing
comfortably. Wider limits reduce warnings; narrower limits give stricter
feedback.

## Thresholds

- **Pinch:** unchanged. It already uses a hand-size-relative ratio
  (`thumb-index / wrist-to-middle-knuckle`) and is scale-independent, so palm
  distance compensation would apply it twice.
- **Depth press:** no depth mode exists on this branch; none was added.
- **Dwell:** no movement threshold exists; dwell uses a timed hover only.

## Limitations

- Palm size varies between people; the default reference works only as a
  starting point.
- The estimate is relative and affected by camera FOV, frame resolution and
  hand rotation/tilt.
- Keyboard scaling by distance was not implemented because it would require
  risky changes to key layout, hover detection and modal handling.
