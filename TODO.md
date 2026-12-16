# ✅ Virtual Keyboard: To-Do List

Our guide for the rest of the project. Tick items as they're done
(`- [x]`), and add new ideas to **💡 Ideas inbox** at the bottom.

**Priority:** 🔴 needed to meet the requirements · 🟠 important ·
🟢 nice to have

---

## 🎯 1. Planned features

### 👆 Depth mode (press toward the camera)

🔴 Add a third activation mode next to PINCH and DWELL. (Decided that the performance is catastrophic)

- [ ] Make the detection reliable. The current version compares the
  ```
  fingertip's `z` between two frames, and `z` is relative to the
  wrist and noisy. Consider:
  ```
  - [ ] using the 3D world landmarks
  - [ ] the finger-bend "air tap" from
        [docs/press-mode-plan.md](docs/press-mode-plan.md)

> An experimental, not stable version (camera distance with
> `cv2.solvePnP`) is on the `feat/depth-mode` branch. It was taken off
> `main` because presses were weak and unreliable. The new implementation
> uses relative landmark-z deltas with hysteresis; it still needs real webcam
> tuning.

### ✋ Varying hand sizes

🔴 Named as a challenge in the requirements. (To be studied)

- [ ] Apply the same idea to the depth threshold. (No depth-press code exists on `main`; `get_hand_size()` is reusable for when it lands.)
- [ ] Test with small, medium and large hands (at least 3 people).

### 📏 Distance between the camera and the hand

🔴 The hand looks smaller when it's farther away, which changes every
pixel-based threshold.

- [ ] Scale the pinch, depth and dwell-movement thresholds by that
  ```
  estimate. (Pinch is already scale-independent and depth mode does not exist here. Dwell has no movement threshold.)
  ```
- [ ] Optional: scale the keyboard with distance, so keys stay easy to
  ```
  reach.
  ```

---

## 🧩 2. Suggested by the project requirements

### ⚡ Real-time performance and latency

- [ ] 🟠 **Smooth the cursor** (for example a One-Euro filter), so it
  ```
  doesn't jitter but still feels fast.
  ```
- [ ] 🟢 Read the camera in a separate thread, or use MediaPipe's
  ```
  `LIVE_STREAM` mode, so slow frames don't block the display.
  ```
- [ ] 🟢 Run detection on a smaller copy of the frame if FPS is low.

### 🎚️ Calibration

- [ ] 🔴 Add a short **calibration step** at startup. Measure the user's
  ```
  hand size, normal distance and comfortable pinch, and set the
  thresholds from those.
  ```
- [ ] 🟠 Save the calibration to a file, so it's reused next time.
- [ ] 🟢 Add an **interaction zone**: map a smaller area in front of the
  ```
  user to the whole keyboard, so they don't have to reach across the
  frame.
  ```

### 🖱️ Reliable key activation (hover vs. click)

- [ ] 🟠 Add **hysteresis** and **debouncing** to the pinch (separate
  ```
  press and release thresholds, and a minimum number of frames), so
  a shaky pinch doesn't type twice.
  ```
- [ ] 🟠 Stop a held pinch from typing every key the finger slides over.

### 🛡️ Robustness

- [ ] 🟢 Let the user choose the typing hand (left or right), using
  ```
  MediaPipe's handedness output.
  ```

### 🖼️ Interface

- [ ] 🟠 Make the layout **adapt to the camera resolution**. It's fixed
  ```
  to 1280×720 now and breaks on 640×480.
  ```
- [ ] 🟠 Make the text box **wrap or scroll** long text, and show a
  ```
  blinking caret. (Basic newline/wrap/last-lines scrolling added for ENTER;
  blinking caret still missing.)
  ```
- [ ] 🟢 Play a **click sound** on key press (`pygame` is already a
  ```
  dependency but unused).
  ```
- [ ] 🟢 Fix the window name mismatch: `namedWindow("MacBook Camera")`
  ```
  vs `imshow("Virtual Keyboard - Webcam")` in `main.py`.
  ```

---

## 📊 3. Evaluation

Follow [docs/evaluation-plan.md](docs/evaluation-plan.md).

- [ ] 🔴 Log FPS, processing times and key presses to a file.
- [ ] 🔴 Run typing tests: words per minute, error rate and false presses
  ```
  for PINCH, DWELL and DEPTH.
  ```
- [ ] 🔴 Test with different hand sizes and distances from the camera.
- [ ] 🟠 Put the results into tables and charts for the report.

---

## 🧹 4. Code quality

- [ ] 🟠 Move settings (thresholds, timings, resolution) into one
  ```
  **config file**.
  ```
- [ ] 🟠 Add **unit tests** for the key logic (hover detection, pinch,
  ```
  dwell, repeat, modal, text direction). They can run without a
  webcam.
  ```
- [ ] 🟢 Remove unused code: `clear_all`, `draw_clear_button` and
  ```
  `press_key` in `keyboard.py`.
  ```
- [ ] 🟢 Remove the unused `numpy`/`pygame` dependencies (unless the click
  ```
  sound uses `pygame`), and drop the duplicate `requirements.txt` or
  keep it in sync with `pyproject.toml`.
  ```

---

## 📝 5. Documentation and delivery

- [ ] 🟠 **Update the README.** It still says CAPS is on by default, and
  ```
  doesn't mention the numpad, the Arabic keyboard, the quit dialog or
  the pressed-key effect.
  ```
- [ ] 🟠 Record a **demo video** of typing in each mode.
- [ ] 🔴 Write the **project report**: approach, design decisions,
  ```
  evaluation results and limitations.
  ```

---

## 💡 Ideas inbox

New ideas go here first, then move into a section above once they're
clear.

- [ ] …
