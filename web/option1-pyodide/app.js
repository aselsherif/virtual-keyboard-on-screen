// Option 1: MediaPipe JS detects the hands, and the existing Python code
// (src/*.py) runs in this tab with Pyodide. No server-side work at all.

import { drawOps, drawVideoMirrored } from "../shared/canvas_ops.js";
import {
  BrightnessMeter,
  RateCounter,
  Smoothed,
  createHandLandmarker,
  downloadedMegabytes,
  frameSize,
  startCamera,
  startTestPattern,
  toHands,
} from "../shared/hands.js";

const PYODIDE_VERSION = "314.0.8";
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const SRC_URL = new URL("../../src/", import.meta.url);
const MODEL_URL = new URL("../../models/hand_landmarker.task", import.meta.url).href;

// The app's modules, plus the browser adapter around them
const PYTHON_FILES = [
  "browser_runtime.py",
  "clipboard.py",
  "draw_recorder.py",
  "drawing.py",
  "hand_tracker.py",
  "keyboard.py",
  "modal.py",
  "performance.py",
  "pipeline.py",
];

// Glue between JS and browser_runtime.BrowserSession
const PYTHON_GLUE = `
import json
import cv2
import numpy as np
from browser_runtime import BrowserSession

session = BrowserSession(log_file=None)
_buffers = {}

def run_commands(hands_json, width, height, brightness):
    ops = session.process_commands(json.loads(hands_json), width, height, brightness)
    return json.dumps(ops)

def run_pixels(js_rgba, width, height, hands_json):
    # One copy in (JS -> WASM), cv2 draws, one copy out (WASM -> canvas)
    if _buffers.get("shape") != (height, width):
        _buffers["shape"] = (height, width)
        _buffers["rgba"] = np.empty((height, width, 4), np.uint8)
        _buffers["out"] = np.empty((height, width, 4), np.uint8)
    rgba, out = _buffers["rgba"], _buffers["out"]
    js_rgba.assign_to(rgba)
    frame = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)
    drawn = session.process_pixels(frame, json.loads(hands_json))
    cv2.cvtColor(drawn, cv2.COLOR_BGR2RGBA, dst=out)
    return out

def action(name):
    session.action(name)

def state_json():
    return session.state_json()
`;

const embedded = new URLSearchParams(location.search).has("embedded");
document.body.classList.toggle("embedded", embedded);

const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");
const workCanvas = document.createElement("canvas");
const workCtx = workCanvas.getContext("2d", { willReadFrequently: true });
const loading = document.getElementById("loading");
const loadingText = document.getElementById("loading-text");
const startButton = document.getElementById("start");
const testButton = document.getElementById("start-test");
const statsEl = document.getElementById("stats");
const typedEl = document.getElementById("typed");
const stateLine = document.getElementById("state-line");
const renderMode = document.getElementById("render-mode");

const timings = new Smoothed();
const renderRate = new RateCounter();
const brightness = new BrightnessMeter();
const loadTimes = [];

let py = null;
let landmarker = null;
let delegate = "";
let lastVideoTime = -1;
let frameCount = 0;

async function timed(label, work) {
  loadingText.textContent = `${label}…`;
  const start = performance.now();
  const result = await work();
  loadTimes.push(`${label} ${((performance.now() - start) / 1000).toFixed(1)} s`);
  return result;
}

async function loadPython() {
  const { loadPyodide } = await import(`${PYODIDE_URL}pyodide.mjs`);
  const pyodide = await timed("Loading Pyodide", () => loadPyodide({ indexURL: PYODIDE_URL }));
  await timed("Loading NumPy + OpenCV", () => pyodide.loadPackage(["numpy", "opencv-python"]));

  await timed("Loading the app's Python files", async () => {
    pyodide.FS.mkdirTree("/app");
    await Promise.all(PYTHON_FILES.map(async (name) => {
      const response = await fetch(new URL(name, SRC_URL));
      if (!response.ok) throw new Error(`Could not load ${name}: ${response.status}`);
      pyodide.FS.writeFile(`/app/${name}`, await response.text());
    }));
    pyodide.runPython("import sys; sys.path.insert(0, '/app')");
    pyodide.runPython(PYTHON_GLUE);
  });

  const globals = pyodide.globals;
  return {
    runCommands: globals.get("run_commands"),
    runPixels: globals.get("run_pixels"),
    action: globals.get("action"),
    stateJson: globals.get("state_json"),
  };
}

function processFrame() {
  const { width, height } = frameSize(video);
  for (const target of [canvas, workCanvas]) {
    if (target.width !== width || target.height !== height) {
      target.width = width;
      target.height = height;
    }
  }

  const t0 = performance.now();
  const hands = toHands(landmarker.detectForVideo(video, t0));
  const handsJson = JSON.stringify(hands);
  const t1 = performance.now();

  if (renderMode.value === "pixels") {
    // Python gets the real frame and cv2 draws on it
    workCtx.drawImage(video, 0, 0, width, height);
    const image = workCtx.getImageData(0, 0, width, height);
    const out = py.runPixels(image.data, width, height, handsJson);
    const t2 = performance.now();
    const buffer = out.getBuffer("u8clamped");
    try {
      ctx.putImageData(new ImageData(buffer.data, width, height), 0, 0);
    } finally {
      buffer.release();
      out.destroy();
    }
    const t3 = performance.now();
    timings.add("python", t2 - t1);
    timings.add("draw", t3 - t2);
  } else {
    // Python only gets landmarks and returns draw commands
    const level = brightness.measure(video);
    const ops = JSON.parse(py.runCommands(handsJson, width, height, level));
    const t2 = performance.now();
    drawVideoMirrored(ctx, video, width, height);
    drawOps(ctx, ops);
    const t3 = performance.now();
    timings.add("python", t2 - t1);
    timings.add("draw", t3 - t2);
    timings.add("ops", ops.length);
  }

  timings.add("detect", t1 - t0);
  timings.add("frame", performance.now() - t0);
  renderRate.tick();

  // Typed text, mode and copy requests; a few times a second is enough
  frameCount += 1;
  if (frameCount % 5 === 0) updateState();
}

function updateState() {
  const state = JSON.parse(py.stateJson());
  typedEl.textContent = state.text;
  stateLine.textContent = `Typed text · Mode: ${state.mode} · Language: ${state.language}`;
  if (state.clipboard != null) {
    navigator.clipboard.writeText(state.clipboard).catch((error) => {
      console.warn("Clipboard write failed", error);
    });
  }
  timings.add("pyFps", state.fps);
  timings.add("pyProcessing", state.processing_ms);
  showStats();
}

function showStats() {
  const mb = downloadedMegabytes();
  const commands = renderMode.value === "commands" ? ` · ${timings.get("ops", 0)} commands` : "";
  statsEl.textContent = [
    `Rendered FPS ${renderRate.rate} · Frame ${timings.get("frame")} ms (detect + Python + draw)`,
    `Detect (MediaPipe JS, ${delegate}) ${timings.get("detect")} ms · ` +
      `Python ${timings.get("python")} ms · Draw ${timings.get("draw")} ms${commands}`,
    `Python's own metrics: FPS ${timings.get("pyFps")} · processing ${timings.get("pyProcessing")} ms`,
    `Loaded: ${loadTimes.join(" · ")}`,
    `Downloaded: ${mb.transferred} MB over the network (${mb.size} MB uncompressed, incl. cache)`,
  ].join("\n");
}

function loop() {
  if (video.readyState >= 2 && video.currentTime !== lastVideoTime) {
    lastVideoTime = video.currentTime;
    try {
      processFrame();
    } catch (error) {
      console.error(error);
      statsEl.textContent = `Error: ${error.message}`;
      return;
    }
  }
  requestAnimationFrame(loop);
}

async function main() {
  try {
    py = await loadPython();
    const created = await timed("Loading MediaPipe Hand Landmarker", () => createHandLandmarker(MODEL_URL));
    landmarker = created.landmarker;
    delegate = created.delegate;
  } catch (error) {
    console.error(error);
    loadingText.textContent = `Could not load: ${error.message}`;
    return;
  }

  showStats();
  loadingText.textContent = `Ready. ${loadTimes.join(" · ")}`;
  startButton.hidden = false;
  testButton.hidden = false;
}

async function startSource(start) {
  startButton.disabled = testButton.disabled = true;
  try {
    await start(video);
  } catch (error) {
    loadingText.textContent = `Camera error: ${error.message}. Try the test pattern.`;
    startButton.disabled = testButton.disabled = false;
    return;
  }
  loading.hidden = true;
  requestAnimationFrame(loop);
}

startButton.addEventListener("click", () => startSource(startCamera));
testButton.addEventListener("click", () => startSource(startTestPattern));

for (const button of document.querySelectorAll("[data-action]")) {
  button.addEventListener("click", () => {
    if (!py) return;
    py.action(button.dataset.action);
    updateState();
  });
}

main();
