// Camera + MediaPipe Hand Landmarker (JavaScript build), shared by both
// browser prototypes. Detection runs on the user's GPU (WebGL), falling
// back to the CPU (WASM) if the GPU delegate can't start.

import {
  FilesetResolver,
  HandLandmarker,
} from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/vision_bundle.mjs";

const WASM_PATH = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/wasm";

// The keyboard is laid out in pixels for a 1280 px wide frame
export const FRAME_WIDTH = 1280;

// Same settings as HandTracker in src/hand_tracker.py
function landmarkerOptions(modelUrl, delegate) {
  return {
    baseOptions: { modelAssetPath: modelUrl, delegate },
    runningMode: "VIDEO",
    numHands: 2,
    minHandDetectionConfidence: 0.7,
    minHandPresenceConfidence: 0.7,
    minTrackingConfidence: 0.7,
  };
}

export async function createHandLandmarker(modelUrl) {
  const fileset = await FilesetResolver.forVisionTasks(WASM_PATH);
  try {
    const landmarker = await HandLandmarker.createFromOptions(
      fileset, landmarkerOptions(modelUrl, "GPU"));
    return { landmarker, delegate: "GPU" };
  } catch (error) {
    console.warn("GPU delegate failed, using CPU", error);
    const landmarker = await HandLandmarker.createFromOptions(
      fileset, landmarkerOptions(modelUrl, "CPU"));
    return { landmarker, delegate: "CPU" };
  }
}

// MediaPipe result -> the plain data browser_runtime.py expects
export function toHands(result) {
  return (result.landmarks || []).map((points, i) => {
    const category = (result.handedness || [])[i]?.[0];
    return {
      handedness: category?.categoryName ?? "",
      score: category?.score ?? 0,
      landmarks: points.map((p) => [p.x, p.y, p.z]),
    };
  });
}

export async function startCamera(video) {
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 1280 }, height: { ideal: 720 } },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();
}

// A moving test image instead of the webcam, for machines or embedded
// browsers without a camera. No hands in it, but it runs the whole loop.
export async function startTestPattern(video) {
  const canvas = document.createElement("canvas");
  canvas.width = 1280;
  canvas.height = 720;
  const ctx = canvas.getContext("2d");
  const draw = (time) => {
    const shift = (time / 20) % 1280;
    const gradient = ctx.createLinearGradient(shift - 1280, 0, shift + 1280, 720);
    gradient.addColorStop(0, "#5a6b7d");
    gradient.addColorStop(0.5, "#a7b4c2");
    gradient.addColorStop(1, "#5a6b7d");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 1280, 720);
    ctx.fillStyle = "#ffffff";
    ctx.font = "600 40px system-ui, sans-serif";
    ctx.fillText("Test pattern (no camera)", 60, 660);
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
  video.srcObject = canvas.captureStream(30);
  await video.play();
}

// Scale the camera to 1280 px wide, keeping its aspect ratio
export function frameSize(video) {
  const height = Math.round((video.videoHeight * FRAME_WIDTH) / video.videoWidth);
  return { width: FRAME_WIDTH, height };
}

// Average grayscale brightness (0-255) of a small copy of the frame, like
// frame_brightness() in src/pipeline.py, for when Python has no pixels.
export class BrightnessMeter {
  constructor() {
    this.canvas = document.createElement("canvas");
    this.canvas.width = 64;
    this.canvas.height = 36;
    this.ctx = this.canvas.getContext("2d", { willReadFrequently: true });
  }

  measure(video) {
    const { width, height } = this.canvas;
    this.ctx.drawImage(video, 0, 0, width, height);
    const data = this.ctx.getImageData(0, 0, width, height).data;
    let sum = 0;
    for (let i = 0; i < data.length; i += 4) {
      sum += 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
    }
    return sum / (data.length / 4);
  }
}

// Smoothed timings for the on-page stats line
export class Smoothed {
  constructor(alpha = 0.1) {
    this.alpha = alpha;
    this.values = {};
  }

  add(name, value) {
    if (value == null || !Number.isFinite(value)) return;
    const old = this.values[name];
    this.values[name] = old == null ? value : old + this.alpha * (value - old);
  }

  get(name, digits = 1) {
    const value = this.values[name];
    return value == null ? "–" : value.toFixed(digits);
  }
}

// Counts frames per second over the last second
export class RateCounter {
  constructor() {
    this.times = [];
  }

  tick(now = performance.now()) {
    this.times.push(now);
    while (this.times.length && now - this.times[0] > 1000) this.times.shift();
  }

  get rate() {
    return this.times.length;
  }
}

// Bytes this page has downloaded so far (scripts, WASM, model, packages)
export function downloadedMegabytes() {
  let transferred = 0;
  let size = 0;
  for (const entry of performance.getEntriesByType("resource")) {
    transferred += entry.transferSize || 0;
    size += entry.decodedBodySize || 0;
  }
  return {
    transferred: (transferred / 1e6).toFixed(1),
    size: (size / 1e6).toFixed(1),
  };
}
