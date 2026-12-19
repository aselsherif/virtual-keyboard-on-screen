// The web app: MediaPipe JS detects the hands, and the same Python code as the
// desktop app (src/shared) runs in this tab with Pyodide. The server only hands
// out files; the video never leaves the browser.

import { drawOps, drawVideoMirrored } from "./canvas_ops.js";
import {
  BrightnessMeter,
  RateCounter,
  Smoothed,
  createHandLandmarker,
  downloadedMegabytes,
  frameSize,
  startCamera,
  stopCamera,
  toHands,
} from "./hands.js";

const PYODIDE_VERSION = "314.0.8";
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const SRC_URL = new URL("../src/", import.meta.url);
const MODEL_URL = new URL("../models/hand_landmarker.task", import.meta.url).href;

// The app's modules, plus the browser adapter around them
const PYTHON_FILES = [
  "streamlit/browser_runtime.py",
  "shared/clipboard.py",
  "streamlit/draw_recorder.py",
  "shared/drawing.py",
  "shared/hand_tracker.py",
  "shared/keyboard.py",
  "shared/modal.py",
  "shared/performance.py",
  "shared/pipeline.py",
];

// Glue between JS and browser_runtime.BrowserSession
const PYTHON_GLUE = `
import json
import cv2
import numpy as np
from src.streamlit.browser_runtime import BrowserSession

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
const byId = (id) => document.getElementById(id);
const overlay = byId("overlay");
const overlayText = byId("overlay-text");
const streamButton = byId("stream");
const startButton = byId("start");
const typedEl = byId("typed");
const stateLine = byId("state-line");
const renderMode = byId("render-mode");

// A 30 FPS camera leaves this long for each frame
const FRAME_BUDGET_MS = 1000 / 30;
// The first frames include the GPU's warm-up, so they aren't measured
const WARMUP_FRAMES = 5;

const timings = new Smoothed();
const renderRate = new RateCounter();
const brightness = new BrightnessMeter();
const loadTimes = []; // [label, seconds]

let py = null;
let landmarker = null;
let delegate = "";
let lastVideoTime = -1;
let frameCount = 0;
let running = false;
let nextFrame = 0;
let lastMetricsAt = 0;

async function timed(label, work) {
  overlayText.textContent = `Loading ${label}…`;
  const start = performance.now();
  const result = await work();
  loadTimes.push([label, (performance.now() - start) / 1000]);
  return result;
}

async function loadPython() {
  const { loadPyodide } = await import(`${PYODIDE_URL}pyodide.mjs`);
  const pyodide = await timed("Python (Pyodide)", () => loadPyodide({ indexURL: PYODIDE_URL }));
  await timed("NumPy and OpenCV", () => pyodide.loadPackage(["numpy", "opencv-python"]));

  await timed("Keyboard code", async () => {
    for (const folder of ["shared", "streamlit"]) pyodide.FS.mkdirTree(`/app/src/${folder}`);
    await Promise.all(PYTHON_FILES.map(async (name) => {
      const response = await fetch(new URL(name, SRC_URL), { cache: "no-cache" });
      if (!response.ok) throw new Error(`Could not load ${name}: ${response.status}`);
      pyodide.FS.writeFile(`/app/src/${name}`, await response.text());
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

  let t2;
  if (renderMode.value === "pixels") {
    // Python gets the real frame and cv2 draws on it
    workCtx.drawImage(video, 0, 0, width, height);
    const image = workCtx.getImageData(0, 0, width, height);
    const out = py.runPixels(image.data, width, height, handsJson);
    t2 = performance.now();
    const buffer = out.getBuffer("u8clamped");
    try {
      ctx.putImageData(new ImageData(buffer.data, width, height), 0, 0);
    } finally {
      buffer.release();
      out.destroy();
    }
  } else {
    // Python only gets landmarks and returns draw commands
    const level = brightness.measure(video);
    const ops = JSON.parse(py.runCommands(handsJson, width, height, level));
    t2 = performance.now();
    drawVideoMirrored(ctx, video, width, height);
    drawOps(ctx, ops);
  }

  const t3 = performance.now();

  frameCount += 1;
  renderRate.tick(t3);
  if (frameCount > WARMUP_FRAMES) {
    timings.add("detect", t1 - t0);
    timings.add("python", t2 - t1);
    timings.add("draw", t3 - t2);
    timings.add("frame", t3 - t0);
  }

  // Typed text, mode and copy requests; a few times a second is enough
  if (frameCount % 5 === 0) updateState();
  if (t3 - lastMetricsAt > 300) {
    lastMetricsAt = t3;
    showMetrics();
  }
}

function updateState() {
  const state = JSON.parse(py.stateJson());
  typedEl.textContent = state.text;
  stateLine.textContent = `Typed text · ${state.mode} · ${state.language}`;
  if (state.clipboard != null) {
    navigator.clipboard.writeText(state.clipboard).catch((error) => {
      console.warn("Clipboard write failed", error);
    });
  }
  return state;
}

function showMetrics() {
  byId("m-fps").textContent = running ? renderRate.rate : "–";
  byId("m-frame").textContent = timings.get("frame");

  // The bar is one camera frame's time; a slower frame fills all of it
  const total = timings.values.frame ?? 0;
  const scale = 100 / Math.max(FRAME_BUDGET_MS, total);
  for (const part of ["detect", "python", "draw"]) {
    byId(`m-${part}`).textContent = timings.get(part);
    byId(`bar-${part}`).style.width = `${(timings.values[part] ?? 0) * scale}%`;
  }
  byId("m-budget").textContent = total
    ? `${total.toFixed(1)} of the ${FRAME_BUDGET_MS.toFixed(0)} ms a 30 FPS camera allows`
    : "Start the camera to measure";
}

function showLoadDetails() {
  const seconds = loadTimes.reduce((sum, [, time]) => sum + time, 0);
  byId("m-load").textContent = seconds.toFixed(1);
  byId("m-delegate").textContent = delegate;

  const mb = downloadedMegabytes();
  const rows = loadTimes.map(([label, time]) => [label, `${time.toFixed(1)} s`]);
  rows.push(["Downloaded this time", `${mb.transferred} MB`]);
  rows.push(["Total size, unpacked", `${mb.size} MB`]);
  byId("load-details").replaceChildren(...rows.flatMap(([label, value]) => {
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    dd.textContent = value;
    return [dt, dd];
  }));
}

function loop() {
  if (!running) return;
  if (video.readyState >= 2 && video.currentTime !== lastVideoTime) {
    lastVideoTime = video.currentTime;
    try {
      processFrame();
    } catch (error) {
      console.error(error);
      stopStreaming(`Stopped by an error: ${error.message}`);
      return;
    }
  }
  nextFrame = requestAnimationFrame(loop);
}

async function startStreaming() {
  streamButton.disabled = startButton.disabled = true;
  overlayText.textContent = "Starting the camera…";
  try {
    await startCamera(video);
  } catch (error) {
    stopCamera(video);
    overlayText.textContent = `Could not start the camera: ${error.message}`;
    return;
  } finally {
    streamButton.disabled = startButton.disabled = false;
  }

  running = true;
  lastVideoTime = -1;
  frameCount = 0;
  timings.reset();
  renderRate.reset();
  // The camera was unplugged, or its permission was taken away
  video.srcObject.getVideoTracks()[0].addEventListener("ended", () => {
    stopStreaming("The camera was disconnected.");
  });
  overlay.hidden = true;
  streamButton.textContent = "Stop Camera";
  streamButton.classList.add("running");
  nextFrame = requestAnimationFrame(loop);
}

// Turns the camera off. The typed text and the settings are kept.
function stopStreaming(message = "Camera stopped. Your text is kept.") {
  if (!running) return;
  running = false;
  cancelAnimationFrame(nextFrame);
  stopCamera(video);
  updateState();

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  overlayText.textContent = message;
  overlay.hidden = false;
  streamButton.textContent = "Start Camera";
  streamButton.classList.remove("running");
  timings.reset();
  showMetrics();
}

async function main() {
  showMetrics();
  try {
    py = await loadPython();
    const created = await timed("Hand tracking (MediaPipe)", () => createHandLandmarker(MODEL_URL));
    landmarker = created.landmarker;
    delegate = created.delegate;
  } catch (error) {
    console.error(error);
    overlayText.textContent = `Could not load: ${error.message}`;
    return;
  }

  showLoadDetails();
  overlayText.textContent = "Ready";
  streamButton.disabled = false;
  startButton.hidden = false;
}

streamButton.addEventListener("click", () => {
  if (running) stopStreaming();
  else startStreaming();
});
startButton.addEventListener("click", startStreaming);

for (const button of document.querySelectorAll("[data-action]")) {
  button.addEventListener("click", () => runAction(button.dataset.action));
}

function runAction(name) {
  if (!py) return;
  py.action(name);
  updateState();
}

// The desktop app's hotkeys (src/desktop/webcam.py)
const HOTKEYS = {
  m: () => runAction("toggle_mode"),
  l: () => runAction("toggle_language"),
  s: () => runAction("settings"),
  q: () => stopStreaming(),
};

function onKeyDown(event) {
  if (!py || event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.target.closest?.("input, textarea, select, [contenteditable]")) return;

  if (event.key === "Enter") {
    // Closes the settings; otherwise Enter presses the focused button as usual
    if (updateState().settings_open) {
      event.preventDefault();
      runAction("close_settings");
    }
    return;
  }

  // With a non-Latin layout (e.g. Arabic), go by the key's position instead
  const letter = /^[a-z]$/i.test(event.key) ? event.key : event.code.replace("Key", "");
  HOTKEYS[letter.toLowerCase()]?.();
}

document.addEventListener("keydown", onKeyDown);
// Let the hotkeys work again after picking from the menu
renderMode.addEventListener("change", () => renderMode.blur());

// Inside Streamlit, make the frame as tall as the page so it never scrolls
if (embedded && window.frameElement) {
  const fit = () => {
    window.frameElement.style.height = `${document.body.offsetHeight}px`;
  };
  new ResizeObserver(fit).observe(document.body);

  // Key presses go to the Streamlit page until this frame is clicked
  const page = window.parent.document;
  page.addEventListener("keydown", onKeyDown);
  window.addEventListener("pagehide", () => page.removeEventListener("keydown", onKeyDown));
}

main();
