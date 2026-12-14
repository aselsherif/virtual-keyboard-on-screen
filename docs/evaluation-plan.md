# 📊 Evaluation Plan

## 🎯 Purpose

This plan describes how to evaluate the virtual keyboard against the
project requirements, and how to justify the choice of hand-tracking model.

## ❓ Do we need to benchmark different models?

**No, a full benchmark of several models isn't required.** The requirements
say:

| Requirement text | What it means for evaluation |
|---|---|
| "Use hand-landmark detection (MediaPipe Hands **or** OpenCV with a custom model)" | Either option is accepted. No comparison is asked for. |
| "No custom dataset is required if using a pretrained MediaPipe hand-landmark model" | The pretrained MediaPipe model we use is the expected route. |
| "Real-time performance is required" | We must **measure** speed (FPS and processing time per frame). |
| "Challenges: latency, calibration, reliable key activation (hover vs. click), and varying hand sizes" | We must **measure** how well the system handles each of these. |

So the evaluation focuses on **our own system**. It does two things:

1. Justify the model choice with a short, referenced comparison (section
   below), without running every model.
2. Measure speed, tracking quality and typing performance of the app, and
   compare our two activation modes, **PINCH (click)** and **DWELL
   (hover)**. That comparison maps directly onto the "hover vs. click"
   challenge.

An optional hands-on comparison against one simple baseline is described at
the end.

## 🖐️ Hand-tracking models considered

| Model / approach | What it is | Fit for this project | References |
|---|---|---|---|
| **MediaPipe Hand Landmarker** (chosen) | Google's pretrained pipeline: a palm detection model followed by a hand landmark model, returning **21 landmarks** per hand. | ✅ **Best fit.** Pretrained (no dataset needed), runs on a normal CPU, and named in the requirements. Google reports **17.12 ms (CPU) / 12.27 ms (GPU)** average latency on a Pixel 6; desktop numbers aren't published, so we measure our own. | [1], [2] |
| MediaPipe Gesture Recognizer | The same hand landmarker plus a classifier for fixed gestures: `Closed_Fist`, `Open_Palm`, `Pointing_Up`, `Thumb_Down`, `Thumb_Up`, `Victory`, `ILoveYou`. | ➖ **Not needed.** None of its built-in gestures is a pinch or a key press, so it adds nothing over the landmarker for typing. | [3] |
| MediaPipe Holistic Landmarker | Detects face (478 landmarks), body pose (33) and both hands (21 each) together. | ➖ **Too much.** We only need the hands; tracking face and body adds work with no benefit. No latency figures are published. | [4] |
| OpenPose hand model (CMU) | Research model for 21 hand keypoints, trained with multiview bootstrapping. Part of the OpenPose multi-person body, face and hand system. | ➖ **Possible, but a poor fit.** This is the classic "OpenCV with a custom model" route, but OpenPose is a large multi-person system, publishes no CPU speed figures, and is licensed for non-commercial research use only. | [5], [6] |
| RTMPose (MMPose / OpenMMLab) | Modern real-time keypoint models, including a 21-keypoint hand model (RTMPose-m, trained on the Hand5 datasets). | ➖ **Accurate, but more setup.** The hand model needs a separate detector (RTMDet-nano) before it. The paper reports **90+ FPS on an Intel i7-11700 CPU** for its body model (RTMPose-m on COCO). | [7], [8] |
| YOLO pose (Ultralytics), trained on Hand Keypoints | Detection and keypoints in one network. Ultralytics provides a **Hand Keypoints** dataset (26,768 images, 21 keypoints, labels generated with MediaPipe). | ➖ **Extra work.** No pretrained hand weights are offered: you train the model yourself. The dataset is licensed CC BY-NC-SA 4.0 (non-commercial). Its labels come from MediaPipe, so it can't be more accurate than MediaPipe by design. | [9] |
| Apple Vision hand pose | `VNDetectHumanHandPoseRequest`, Apple's built-in hand pose detection. | ➖ **Platform-locked.** Apple platforms only, and not a natural fit for a Python + OpenCV app. | [10] |
| Classic OpenCV (no learning): skin colour + contours + convex hull | Segment the hand by skin colour, find its outline, and take fingertips from the convex hull and convexity defects. | 🧪 **Useful as a baseline only.** Very fast and needs no model, but sensitive to lighting, skin tone and background, and gives no full 21-point hand. | [11], [12] |

### ✅ Decision

Use the **MediaPipe Hand Landmarker**. It is the only option that is
pretrained, gives full 21-point hands, runs in real time on a CPU, needs no
dataset or extra detector, and is the approach the requirements suggest.

## 📏 What to measure

### 1. ⚡ Speed (requirement: real-time performance)

| Metric | How | Target |
|---|---|---|
| **FPS** | Count frames per second in the main loop; report mean and minimum over 60 s. | ≥ 20 FPS (≥ 25 is good) |
| **Processing time per frame** | `time.perf_counter()` around each stage: capture, detection, drawing. Report mean and 95th percentile. | Detection < 30 ms |
| **End-to-end latency** (optional) | Film the hand and the screen together with a phone at 240 FPS; count frames between finger movement and cursor movement. | < 100 ms |

### 2. 🖐️ Tracking quality

| Metric | How | Target |
|---|---|---|
| **Detection rate** | % of frames where a hand is found while a hand is in view (60 s, moving normally). | ≥ 95 % |
| **Cursor jitter** | Hold the hand still for 5 s; standard deviation of the fingertip position, in pixels. | < 5 px |
| **Pinch distance range** | Log the thumb–index distance (pixels) when open and when pinched, at different distances from the camera. Shows how far the fixed 20 px threshold holds up. | — |

### 3. ⌨️ Typing performance (requirement: reliable key activation, hover vs. click)

Each participant types the same phrases in **PINCH** and in **DWELL** mode.
Alternate which mode goes first between participants, so practice doesn't
favour one mode.

| Metric | How |
|---|---|
| **Words per minute (WPM)** | `WPM = (characters − 1) / seconds × 60 / 5`, from the first to the last key press [13]. |
| **Error rate** | Minimum string distance between the target phrase and the typed text, divided by phrase length [14]. Compare case-insensitively (CAPS is on by default). |
| **Corrections** | Number of `BKSP` presses per phrase. |
| **Accidental presses** | Point around the keyboard **without** trying to type for 60 s; count keys that fire. |
| **User rating** | After each mode, ask: "How easy was it?" and "How tiring was it?" (1–5). |

**Phrases:** 5 short lowercase phrases without punctuation (the keyboard has
letters and space only), taken from the MacKenzie & Soukoreff phrase set
[13]. Use the same phrases for every participant.

### 4. 🧍 Robustness (requirement: calibration, varying hand sizes)

Repeat a short version of tests 2 and 3 (one phrase per mode) under these
conditions:

| Condition | Levels |
|---|---|
| Hand size | At least 3 people with clearly different hand sizes |
| Distance from camera | About 40 cm and about 80 cm |
| Lighting | Bright room, dim room |
| Background | Plain wall, busy background |

## 🛠️ Changes needed in the app

These are small additions, used for the evaluation only:

1. **FPS and timing overlay**: show FPS and detection time on screen, and
   toggle it with a key (for example `F`).
2. **Logging to CSV**: one row per frame with timestamp, FPS, stage timings,
   hand found (yes/no), fingertip x/y, thumb–index distance, mode, hovered
   key and pressed key. Turn it on with a command-line flag such as
   `--log results/run.csv`.
3. **Typing test mode**: show a target phrase above the text box, start the
   timer on the first key press, and save the phrase, typed text, time and
   `BKSP` count when the user finishes.
4. **Analysis script** (`scripts/analyze.py`): read the CSV files and print
   the tables in the "Results template" section.

## 🧪 Optional: hands-on baseline comparison

If a hands-on comparison is wanted, compare MediaPipe against **one**
baseline only: the classic OpenCV method (skin colour + contours + convex
hull) [11], [12]. It's quick to build and fits the requirements' mention of
OpenCV.

Run both on the **same recorded videos** (record 3 short clips once, then
process them offline) so the comparison is fair, and report:

| Metric | MediaPipe | OpenCV baseline |
|---|---|---|
| FPS | | |
| Detection rate (%) | | |
| Cursor jitter (px) | | |
| Works in dim light / busy background? | | |

## 📋 Results template

**Speed**

| Machine | Resolution | Mean FPS | Min FPS | Detection time mean / p95 (ms) |
|---|---|---|---|---|
| | 1280×720 | | | |

**Typing (mean ± standard deviation over participants)**

| Mode | WPM | Error rate (%) | BKSP per phrase | Accidental presses / min | Ease (1–5) | Tiredness (1–5) |
|---|---|---|---|---|---|---|
| PINCH | | | | | | |
| DWELL | | | | | | |

**Robustness**

| Condition | Detection rate (%) | Jitter (px) | Error rate PINCH (%) | Error rate DWELL (%) |
|---|---|---|---|---|
| 40 cm | | | | |
| 80 cm | | | | |
| Dim light | | | | |
| Busy background | | | | |

## ✅ Done when

- The model choice is justified with the referenced comparison table.
- FPS and processing time are measured and reported on the target machine.
- PINCH and DWELL are compared on WPM, error rate and accidental presses,
  with at least 3 participants.
- Robustness results cover distance, lighting and hand size.
- Limitations found during testing are written up (for example, whether the
  fixed 20 px pinch threshold fails at 80 cm).

## 📚 References

1. Google. *Hand landmarks detection guide* (MediaPipe Hand Landmarker).
   <https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker>
2. F. Zhang, V. Bazarevsky, et al. *MediaPipe Hands: On-device Real-time
   Hand Tracking.* CVPR Workshop on Computer Vision for AR/VR, 2020.
   <https://arxiv.org/abs/2006.10214>
3. Google. *Gesture recognition task guide* (MediaPipe Gesture Recognizer).
   <https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer>
4. Google. *Holistic landmarks detection task guide* (MediaPipe Holistic
   Landmarker).
   <https://developers.google.com/edge/mediapipe/solutions/vision/holistic_landmarker>
5. T. Simon, H. Joo, I. Matthews, Y. Sheikh. *Hand Keypoint Detection in
   Single Images using Multiview Bootstrapping.* CVPR 2017.
   <https://arxiv.org/abs/1704.07809>
6. CMU Perceptual Computing Lab. *OpenPose* (GitHub repository).
   <https://github.com/CMU-Perceptual-Computing-Lab/openpose>
7. T. Jiang, et al. *RTMPose: Real-Time Multi-Person Pose Estimation based
   on MMPose.* 2023. <https://arxiv.org/abs/2303.07399>
8. OpenMMLab. *RTMPose project* in MMPose (GitHub).
   <https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose>
9. Ultralytics. *Hand Keypoints dataset.*
   <https://docs.ultralytics.com/datasets/pose/hand-keypoints/>
10. Apple. *VNDetectHumanHandPoseRequest* (Vision framework documentation).
    <https://developer.apple.com/documentation/vision/vndetecthumanhandposerequest>
11. OpenCV. *Contours: More Functions* (convexity defects) tutorial.
    <https://docs.opencv.org/4.x/d5/d45/tutorial_py_contours_more_functions.html>
12. P. Kakumanu, S. Makrogiannis, N. Bourbakis. *A survey of skin-color
    modeling and detection methods.* Pattern Recognition, 40(3), 2007.
13. I. S. MacKenzie, R. W. Soukoreff. *Phrase sets for evaluating text entry
    techniques.* CHI 2003 Extended Abstracts.
14. R. W. Soukoreff, I. S. MacKenzie. *Metrics for text entry research: an
    evaluation of MSD and KSPC, and a new unified error metric.* CHI 2003.
