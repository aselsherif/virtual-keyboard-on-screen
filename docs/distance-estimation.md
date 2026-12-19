# Relative Hand Distance

The app estimates hand distance **relative to a reference**, not in centimeters.
It measures two parts of the palm in pixels, which look bigger as the hand
moves closer to the camera and smaller as it moves away:

| Measurement | MediaPipe landmarks | Reference |
|---|---|---|
| Palm width | 5 (index knuckle) to 17 (pinky knuckle) | 120 px |
| Palm length | 0 (wrist) to 9 (middle finger knuckle) | 175 px |

## How the estimate works

For a frame of `height x width`, the distance between landmarks `a` and `b` is:

```
size_px = hypot(
    (xb - xa) * width,
    (yb - ya) * height
)
```

Width and height are used separately, so non-square frames and different aspect
ratios are handled correctly.

Each measurement is compared with its reference, and the larger ratio is used:

```
distance_ratio = max(palm_width_px / 120, palm_length_px / 175)
```

The ratio is then smoothed over time.

- `distance_ratio > 1`: hand appears larger than the reference (closer).
- `distance_ratio < 1`: hand appears smaller than the reference (farther).

### Why two measurements, and why the larger one

Turning the hand makes a measurement look smaller even when the distance stays
the same. Turning it sideways shrinks the width but not the length; tilting it
forward or back shrinks the length but not the width. The larger ratio is the
one less affected by the turn, so:

- `Move closer` appears only when **both** measurements look small.
- `Move back` appears when **either** one looks too big.

If one measurement can't be used, the other one is used alone.

This is **not** an accurate measurement in centimeters. Palm size varies
between users, and camera FOV/resolution also affect apparent size.

## Calibration / choosing the reference sizes

`HandTracker(reference_palm_width_px=..., reference_palm_length_px=...)` sets
the sizes in pixels that count as the "normal" distance. The defaults, `120 px`
and `175 px`, are estimates for an average hand at a comfortable arm's-length
distance on a 1280-wide frame.

To calibrate:
1. Sit at a comfortable typing distance.
2. Show the live ratio in the UI (or log `get_distance_status()`).
3. Read the palm width and length when the hand is steady and facing the camera.
4. Pass both values (or update the class defaults).

Because the sizes are in pixels, a different frame width changes the references:
scale them roughly with the frame width (e.g. 60 px and 88 px on a 640-wide frame).

## Recommended working range and hints

Hints use the smoothed distance ratio (configurable):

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
- **Depth press:** unaffected. DEPTH mode uses the fingertip's `z` value instead.
- **Dwell:** no movement threshold exists; dwell uses a timed hover only.

## Limitations

- Palm size varies between people; the default reference works only as a
  starting point.
- The estimate is relative and affected by camera FOV and frame resolution.
- A hand turned sideways *and* tilted at once can still look too far.
- Keyboard scaling by distance was not implemented because it would require
  risky changes to key layout, hover detection and modal handling.
