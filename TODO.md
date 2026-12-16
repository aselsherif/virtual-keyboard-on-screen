# ✅ Virtual Keyboard: To-Do List

Our guide for the rest of the project. Tick items as they're done
(`- [x]`), and add new ideas to **💡 Ideas inbox** at the bottom.

**Priority:** 🔴 needed to meet the requirements · 🟠 important ·
🟢 nice to have

---

## 🎯 1. Planned features

### 👆 Depth mode (press toward the camera)

🔴 Add a third activation mode next to PINCH and DWELL.

- [x] Bring the depth logic in from `feat/arabic-keyboard` (commit
      `289c090`, `HandTracker.is_pressing`). Add it as a **third mode**
      (PINCH → DWELL → DEPTH) instead of replacing PINCH, as that commit
      does. (Reused the depth-press concept; reimplemented as a small
      state machine in `HandTracker.detect_depth_press()`.)
- [ ] Make the detection reliable. The current version compares the
      fingertip's `z` between two frames, and `z` is relative to the
      wrist and noisy. Consider:
  - [x] smoothing / stable baseline (`depth_baseline_alpha`) and stable-frame
        confirmation (`depth_stable_frames`) with press/release hysteresis
  - [ ] using the 3D world landmarks
  - [ ] the finger-bend "air tap" from
    [docs/press-mode-plan.md](docs/press-mode-plan.md)
- [x] Press the key the finger was on **before** it moved, so the press
      doesn't land on the key below. (Press fires on depth transition using the
      currently hovered key; no repeat while held.)
- [x] Show the depth value on screen to help tune the threshold.
      (DEPTH mode shows z, baseline, delta, and state.)
- [x] Use the same "release first" protection as PINCH after layout
      changes. (`guard_next_press()` / `sync_depth_release()` block stale
      presses until release.)

> An experimental, not stable version (camera distance with
> `cv2.solvePnP`) is on the `feat/depth-mode` branch. It was taken off
> `main` because presses were weak and unreliable. The new implementation
> uses relative landmark-z deltas with hysteresis; it still needs real webcam
> tuning.

### ✋ Varying hand sizes

🔴 Named as a challenge in the requirements.

- [x] Make the pinch **relative to the hand's size**. Divide the
      thumb–index distance by a hand measurement, such as wrist to middle
      knuckle (landmarks 0 → 9), instead of using a fixed
      `DEFAULT_PINCHING_DISTANCE` in pixels.
- [ ] Apply the same idea to the depth threshold. (No depth-press code exists on `main`; `get_hand_size()` is reusable for when it lands.)
- [ ] Test with small, medium and large hands (at least 3 people).

### 📏 Distance between the camera and the hand

🔴 The hand looks smaller when it's farther away, which changes every
pixel-based threshold.

- [x] Estimate the distance from the palm's size on screen, for example
      the width across the knuckles (landmarks 5 → 17). (Relative estimate only, not centimeters.)
- [ ] Scale the pinch, depth and dwell-movement thresholds by that
      estimate. (Pinch is already scale-independent and depth mode does not exist here. Dwell has no movement threshold.)
- [x] Show a hint when the hand is **too close** or **too far** ("Move
      back" or "Move closer").
- [ ] Optional: scale the keyboard with distance, so keys stay easy to
      reach.

---

## 🧩 2. Suggested by the project requirements

### ⚡ Real-time performance and latency

- [x] 🔴 Show **FPS** and **processing time per frame** on screen, and log
      them. The evaluation plan needs these numbers. (Smoothed FPS and raw
      per-frame processing ms are drawn on the video and summarized once per
      second in `performance.log`.)
- [ ] 🟠 **Smooth the cursor** (for example a One-Euro filter), so it
      doesn't jitter but still feels fast.
- [ ] 🟢 Read the camera in a separate thread, or use MediaPipe's
      `LIVE_STREAM` mode, so slow frames don't block the display.
- [ ] 🟢 Run detection on a smaller copy of the frame if FPS is low.

### 🎚️ Calibration

- [ ] 🔴 Add a short **calibration step** at startup. Measure the user's
      hand size, normal distance and comfortable pinch, and set the
      thresholds from those.
- [ ] 🟠 Save the calibration to a file, so it's reused next time.
- [ ] 🟢 Add an **interaction zone**: map a smaller area in front of the
      user to the whole keyboard, so they don't have to reach across the
      frame.

### 🖱️ Reliable key activation (hover vs. click)

- [ ] 🟠 Add **hysteresis** and **debouncing** to the pinch (separate
      press and release thresholds, and a minimum number of frames), so
      a shaky pinch doesn't type twice.
- [ ] 🟠 Stop a held pinch from typing every key the finger slides over.
- [ ] 🟠 Make CAPS, MODE, EN/AR and NUMPAD **not repeat** when a pinch is
      held.
- [ ] 🟢 Make the dwell time adjustable on screen.

### 🛡️ Robustness

- [x] 🟠 Show "No hand detected" or "Low lighting" messages when tracking
      is lost or weak. (Brightness-based low-light heuristic + no-hand grace period;
      bright frames with no hand show "No hand detected", not "Low lighting".)
- [ ] 🟢 Let the user choose the typing hand (left or right), using
      MediaPipe's handedness output.

### 🖼️ Interface

- [ ] 🟠 Make the layout **adapt to the camera resolution**. It's fixed
      to 1280×720 now and breaks on 640×480.
- [ ] 🟠 Make the text box **wrap or scroll** long text, and show a
      blinking caret. (Basic newline/wrap/last-lines scrolling added for ENTER;
      blinking caret still missing.)
- [x] 🟠 Add **ENTER** (new line) and a one-shot **SHIFT**. (One-shot SHIFT
      applies to next English letter only; SHIFT+CAPS uses XOR; special/Arabic
      keys do not consume SHIFT.)
- [ ] 🟢 Play a **click sound** on key press (`pygame` is already a
      dependency but unused).
- [ ] 🟢 Fix the window name mismatch: `namedWindow("MacBook Camera")`
      vs `imshow("Virtual Keyboard - Webcam")` in `main.py`.

### 📤 Output

- [x] 🟢 Copy the typed text to the clipboard, or type it into other apps
      (for example with `pynput`). (COPY key copies full buffer via stdlib
      OS clipboard helper; remote Streamlit uses server clipboard, so UI also
      exposes copyable text. Typing into other apps not implemented.)

---

## 📊 3. Evaluation

Follow [docs/evaluation-plan.md](docs/evaluation-plan.md).

- [ ] 🔴 Log FPS, processing times and key presses to a file.
- [ ] 🔴 Run typing tests: words per minute, error rate and false presses
      for PINCH, DWELL and DEPTH.
- [ ] 🔴 Test with different hand sizes and distances from the camera.
- [ ] 🟠 Put the results into tables and charts for the report.

---

## 🧹 4. Code quality

- [ ] 🟠 Move settings (thresholds, timings, resolution) into one
      **config file**.
- [ ] 🟠 Add **unit tests** for the key logic (hover detection, pinch,
      dwell, repeat, modal, text direction). They can run without a
      webcam.
- [ ] 🟢 Remove unused code: `clear_all`, `draw_clear_button` and
      `press_key` in `keyboard.py`.
- [ ] 🟢 Remove the unused `numpy`/`pygame` dependencies (unless the click
      sound uses `pygame`), and drop the duplicate `requirements.txt` or
      keep it in sync with `pyproject.toml`.

---

## 📝 5. Documentation and delivery

- [ ] 🟠 **Update the README.** It still says CAPS is on by default, and
      doesn't mention the numpad, the Arabic keyboard, the quit dialog or
      the pressed-key effect.
- [ ] 🟠 Record a **demo video** of typing in each mode.
- [ ] 🔴 Write the **project report**: approach, design decisions,
      evaluation results and limitations.

---

## 💡 Ideas inbox

New ideas go here first, then move into a section above once they're
clear.

- [ ] …
