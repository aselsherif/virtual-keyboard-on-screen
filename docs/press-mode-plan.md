# Plan: "Press" activation mode (air tap)

## Goal

Add a third activation mode, **PRESS**, next to the existing **PINCH** and
**DWELL** modes. In PRESS mode the user points at a key and quickly **bends
the index finger down and back up**, the way you tap a real key. One tap
presses one key.

The MODE key (and the `M` shortcut) will cycle through all three modes:

```
PINCH  ->  DWELL  ->  PRESS  ->  PINCH ...
```

PINCH and DWELL stay exactly as they are today.

## Why a finger bend (and not "push toward the camera")

MediaPipe Hands gives 21 landmarks per hand, but no "press" signal. The
options considered:

| Approach | Verdict |
|---|---|
| **Index finger bend angle** (landmarks 5-6-8) | **Chosen.** Uses the hand's shape only, so it doesn't depend on hand size, distance from the camera or lighting. Feels like tapping a key. |
| Hand moving toward the camera (hand looks bigger) | Works, but noisier and tiring to do repeatedly. |
| Fingertip depth (`z` of landmark 8) | `z` is relative to the wrist and noisy. Too unreliable on its own. |
| MediaPipe Gesture Recognizer | Its built-in gestures don't include a press. A custom one needs a dataset and training. |

## How the detection works

### 1. Measure how bent the index finger is

Compute the angle at the index finger's middle joint (PIP, landmark 6),
between the knuckle (landmark 5) and the fingertip (landmark 8):

```
angle = angle between vectors (6 -> 5) and (6 -> 8)
```

* Straight finger: about 170-180°
* Tapping (bent): drops to about 120-140°

Use the 3D **world landmarks** (`results.hand_world_landmarks`) for this.
They are in meters and don't shrink when the hand is turned sideways. Fall
back to the 2D image landmarks if world landmarks are missing.

### 2. Turn the angle into a tap (simple state machine)

Two thresholds, so a finger that sits near one value doesn't flicker
between states:

```
READY_ANGLE = 160   # finger counts as straight above this
PRESS_ANGLE = 140   # finger counts as pressed below this
```

States:

```
          angle > READY_ANGLE
   ┌──────────────────────────────┐
   ▼                              │
 READY ── angle < PRESS_ANGLE ──► PRESSED
 (fires the key once on this edge)
```

* The key fires **once**, on the READY → PRESSED transition.
* To press again, the finger must straighten past `READY_ANGLE` first.
* Between the two thresholds nothing changes.
* If the hand is lost, go back to READY without firing.

### 3. Press the key that was pointed at *before* the tap

Bending the finger moves the fingertip, which is the cursor, so it can drift
onto the key below. To avoid that:

* While in READY, remember the hovered key on every frame (`ready_key`).
* On the tap, press `ready_key`, not the key under the cursor at that moment.

This keeps the logic simple: it doesn't need timestamps or history buffers.

## Code changes

### `src/shared/hand_tracker.py`

Add one method:

```python
def get_index_bend_angle(self, results):
    """Angle in degrees at the index PIP joint (5-6-8).
    About 180 when straight, smaller when bent. None if no hand."""
```

`is_pinching` and everything else stay unchanged.

### `src/shared/keyboard.py`

* Add `PRESS_MODE = "PRESS"`.
* Add settings and state in `__init__`:
  ```python
  self.press_ready_angle = 160
  self.press_angle = 140
  self.press_state = "READY"   # or "PRESSED"
  self.ready_key = None
  ```
* Add `update_press(self, key, bend_angle)`, which runs the state machine
  above and calls `handle_key_action(self.ready_key)` on a tap.
* `update(key, is_pinching, bend_angle=None)`: dispatch to `update_press`
  when in PRESS mode.
* `toggle_mode()`: cycle PINCH → DWELL → PRESS → PINCH, and reset the press
  state (`press_state = "PRESSED"` so a finger that is already bent doesn't
  fire immediately; it has to straighten first).
* `draw_mode()`: in PRESS mode, also show the live angle, e.g.
  `Mode: PRESS (M to toggle)  Angle: 152`. This is needed for tuning the
  thresholds on real hands.
* Visual feedback: briefly fill the pressed key (about 150 ms) so the user
  sees that the tap registered.

### `src/desktop/webcam.py`

* Compute `bend_angle = tracker.get_index_bend_angle(results)` every frame.
* Pass it to `keyboard.update(hovered_key, is_pinching, bend_angle)`.

No new dependencies.

## Tuning

Thresholds to calibrate on real hands, using the angle shown on screen:

| Setting | Start value | Raise it if... | Lower it if... |
|---|---|---|---|
| `press_ready_angle` | 160° | the user's "straight" finger reads below it | — |
| `press_angle` | 140° | taps are missed (finger doesn't bend enough) | keys fire while just pointing |

Test with at least two people with different hand sizes, at about 40 cm and
about 80 cm from the camera.

## Testing

**Simulation (no webcam).** Feed `update_press` a sequence of fake angles and
hovered keys and check that:

1. 175° → 130° on key `A` types `A` once.
2. Staying at 130° doesn't type again.
3. 130° → 150° → 130° (never straight again) doesn't type again.
4. 130° → 170° → 130° types again.
5. A tap that drifts from `A` to `Z` while bending types `A`.
6. Switching into PRESS mode with the finger already bent types nothing.
7. Losing the hand mid-tap types nothing.

**Manual (with webcam).**

* Type a short sentence ("HELLO WORLD") in PRESS mode and count the
  wrong and missed keys.
* Point around the keyboard without tapping for 30 s: no keys should fire.
* Check that PINCH and DWELL still behave exactly as before.

## Risks

| Risk | Mitigation |
|---|---|
| The finger bends naturally while moving between keys and fires a key | Two thresholds; tune `press_angle` lower if it happens. |
| The angle is noisy when the finger points straight at the camera | 3D world landmarks; optionally average the angle over the last 2-3 frames. |
| Users find the tap tiring | Keep PINCH and DWELL available; PRESS is an extra option. |

## Out of scope

* Calibration screen (thresholds are set in code for now).
* Using a different cursor point (e.g. the knuckle) for PRESS mode.
* Custom-trained gestures.

## Open questions

1. Should PRESS auto-repeat when the finger stays bent (like holding PINCH),
   or always one key per tap? **Proposed: one key per tap.**
2. Should the default mode stay PINCH? **Proposed: yes.**

## Done when

* PRESS is reachable from the MODE key and `M`, and the label shows it.
* One tap types exactly one key, on the key that was pointed at.
* The simulation checks above pass.
* PINCH and DWELL behave exactly as before.
