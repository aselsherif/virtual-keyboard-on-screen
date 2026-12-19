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
and `175 px`, are for an average hand about 57 cm from the camera on a 1280-wide
frame.

### Where 120 px and 175 px come from

Both started as estimates. No paper gives these pixel values, because they
depend on the camera and the distance. They were later checked against published
hand measurements, which support them.

**1. Real palm size.** Cao et al. [1] located the joint centers of the hand from
CT scans and give them as fractions of hand length (HL) and hand breadth (HB).
Their wrist, index, middle and little knuckle centers are close to MediaPipe
landmarks 0, 5, 9 and 17:

```
palm width  (5-17) = hypot((0.403 + 0.264) * HB, (0.461 - 0.380) * HL)
palm length (0-9)  = 0.458 * HL
```

With the mean hand sizes measured by Hsiao et al. [2]:

| | HL | HB | Palm width (5-17) | Palm length (0-9) |
|---|---|---|---|---|
| Men (n = 855) | 197.6 mm | 97.2 mm | 66.8 mm | 90.5 mm |
| Women (n = 88) | 182.7 mm | 87.4 mm | 60.1 mm | 83.7 mm |
| Average of the two | | | **63.5 mm** | **87.1 mm** |

**2. From millimeters to pixels.** With the pinhole camera model [3]:

```
focal_px = (1280 / 2) / tan(field_of_view / 2)
size_px  = focal_px * size_mm / distance_mm
```

For a 60° horizontal field of view, `focal_px` is about 1109. At 57 cm:

| Measurement | Predicted | Used | Difference |
|---|---|---|---|
| Palm width | 123 px | 120 px | -3% |
| Palm length | 169 px | 175 px | +3% |

**Assumptions.** The 60° field of view and the 57 cm distance are our own
assumptions, not from the papers. With a 50° camera the same pixel sizes mean
about 70 cm; with a 70° camera, about 47 cm. Cao et al. scanned 15 young men, so
applying their fractions to women is an approximation, and Hsiao et al. measured
US firefighters with the fingers spread. MediaPipe's points are also not exactly
the joint centers.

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

## References

1. Y. Cao, X. Yang, Z. Lim, H. Jung, D. Park, H. You. *A Linkage Representation
   of the Human Hand Skeletal System Using CT Hand Scan Images.* Applied
   Sciences, 11(13), 5857, 2021 (Table 3). <https://doi.org/10.3390/app11135857>
2. H. Hsiao, J. Whitestone, T.-Y. Kau, B. Hildreth. *Firefighter Hand
   Anthropometry and Structural Glove Sizing: A New Perspective.* Human Factors,
   57(8), 1359-1377, 2015 (Table 2). <https://doi.org/10.1177/0018720815594933>
3. OpenCV. *Camera Calibration and 3D Reconstruction* (pinhole camera model).
   <https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html>
