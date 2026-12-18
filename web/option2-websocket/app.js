// Option 2: MediaPipe JS detects the hands, the landmarks go to the Python
// server over a WebSocket (src/web_server.py), and the server sends back
// draw commands for the frame.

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

const MODEL_URL = new URL("../../models/hand_landmarker.task", import.meta.url).href;
// Relative to this page, so it also works when the app is served under a
// prefix (Streamlit Community Cloud serves it under "/~/+/")
const SOCKET_PATH = "api/keyboard/ws";
const APP_ROOT = new URL("../../", import.meta.url);

const params = new URLSearchParams(location.search);
document.body.classList.toggle("embedded", params.has("embedded"));

// Same origin by default; ?server=wss://host lets a static page use a
// server somewhere else
function socketUrl() {
  const url = new URL(SOCKET_PATH, params.has("server") ? params.get("server") : APP_ROOT);
  if (url.protocol === "https:") url.protocol = "wss:";
  if (url.protocol === "http:") url.protocol = "ws:";
  return url.href;
}

const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");
const loading = document.getElementById("loading");
const loadingText = document.getElementById("loading-text");
const startButton = document.getElementById("start");
const testButton = document.getElementById("start-test");
const statsEl = document.getElementById("stats");
const typedEl = document.getElementById("typed");
const stateLine = document.getElementById("state-line");

const timings = new Smoothed();
const renderRate = new RateCounter();
const serverRate = new RateCounter();
const brightness = new BrightnessMeter();
const loadTimes = [];

let landmarker = null;
let delegate = "";
let socket = null;
let connected = false;
let inFlight = null; // { id, sentAt } of the frame waiting for its answer
let nextId = 1;
let latestOps = [];
let skipped = 0;
let lastVideoTime = -1;
let frameCount = 0;

function connect() {
  socket = new WebSocket(socketUrl());
  socket.addEventListener("open", () => {
    connected = true;
    inFlight = null;
  });
  socket.addEventListener("close", () => {
    connected = false;
    inFlight = null;
    setTimeout(connect, 1000);
  });
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    timings.add("down", event.data.length / 1024);
    if (message.type === "frame") {
      if (inFlight && message.id === inFlight.id) {
        timings.add("rtt", performance.now() - inFlight.sentAt);
        inFlight = null;
      }
      latestOps = message.ops;
      timings.add("server", message.server_ms);
      timings.add("ops", message.ops.length);
      serverRate.tick();
    }
    showState(message.state);
  });
}

function sendFrame(hands, width, height) {
  // One frame at a time: if the server hasn't answered yet, skip this one
  // rather than queueing (a queue would only add lag)
  if (!connected) return;
  if (inFlight) {
    skipped += 1;
    return;
  }
  const id = nextId++;
  const payload = JSON.stringify({
    type: "frame",
    id,
    width,
    height,
    brightness: brightness.measure(video),
    hands,
  });
  timings.add("up", payload.length / 1024);
  inFlight = { id, sentAt: performance.now() };
  socket.send(payload);
}

function processFrame() {
  const { width, height } = frameSize(video);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }

  const t0 = performance.now();
  const hands = toHands(landmarker.detectForVideo(video, t0));
  const t1 = performance.now();
  sendFrame(hands, width, height);

  // The newest commands the server sent, over the current video frame
  drawVideoMirrored(ctx, video, width, height);
  drawOps(ctx, latestOps);
  const t2 = performance.now();

  timings.add("detect", t1 - t0);
  timings.add("draw", t2 - t1);
  renderRate.tick();

  frameCount += 1;
  if (frameCount % 5 === 0) showStats();
}

function showState(state) {
  if (!state) return;
  typedEl.textContent = state.text;
  stateLine.textContent = `Typed text · Mode: ${state.mode} · Language: ${state.language}`;
  if (state.clipboard != null) {
    navigator.clipboard.writeText(state.clipboard).catch((error) => {
      console.warn("Clipboard write failed", error);
    });
  }
  timings.add("pyFps", state.fps);
  timings.add("pyProcessing", state.processing_ms);
}

function showStats() {
  const mb = downloadedMegabytes();
  statsEl.textContent = [
    `Rendered FPS ${renderRate.rate} · Server answers/s ${serverRate.rate} · ` +
      `${connected ? "Connected" : "Disconnected"} · Skipped while waiting ${skipped}`,
    `Detect (MediaPipe JS, ${delegate}) ${timings.get("detect")} ms · ` +
      `Round trip ${timings.get("rtt")} ms (server Python ${timings.get("server")} ms) · ` +
      `Draw ${timings.get("draw")} ms`,
    `Per frame: ${timings.get("up")} KB up · ${timings.get("down")} KB down · ` +
      `${timings.get("ops", 0)} commands`,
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
  connect();
  try {
    loadingText.textContent = "Loading MediaPipe Hand Landmarker…";
    const start = performance.now();
    const created = await createHandLandmarker(MODEL_URL);
    loadTimes.push(`MediaPipe Hand Landmarker ${((performance.now() - start) / 1000).toFixed(1)} s`);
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
    if (connected) {
      socket.send(JSON.stringify({ type: "action", name: button.dataset.action }));
    }
  });
}

main();
