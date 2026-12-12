// Coldsip Copilot: hand-gesture control (MediaPipe Gesture Recognizer, runs on the device; model bundled in vendor/).
// Emits window events: new CustomEvent('coldsip-gesture', {detail: {name, fingers}}) once a gesture is held ~0.7 s.
import { FilesetResolver, GestureRecognizer, DrawingUtils } from './vendor/vision_bundle.mjs';

const HOLD_MS = 700, COOLDOWN_MS = 1400;
let rec = null, stream = null, running = false, last = { key: null, since: 0 }, coolUntil = 0;
const ui = {};

function countFingers(lm) {
  if (!lm) return 0;
  const up = (tip, pip) => lm[tip].y < lm[pip].y - 0.02;
  let n = [[8, 6], [12, 10], [16, 14], [20, 18]].filter(([t, p]) => up(t, p)).length;
  const palmW = Math.hypot(lm[5].x - lm[17].x, lm[5].y - lm[17].y);
  if (Math.hypot(lm[4].x - lm[5].x, lm[4].y - lm[5].y) > 0.75 * palmW) n += 1;  // thumb out
  return n;
}

async function init() {
  if (rec) return true;
  try {
    const fs = await FilesetResolver.forVisionTasks('./vendor/wasm');
    rec = await GestureRecognizer.createFromOptions(fs, {
      baseOptions: { modelAssetPath: './vendor/gesture_recognizer.task', delegate: 'GPU' },
      runningMode: 'VIDEO', numHands: 1,
    });
    return true;
  } catch (e) {
    try {  // retry on CPU (some phones have no WebGL2)
      const fs = await FilesetResolver.forVisionTasks('./vendor/wasm');
      rec = await GestureRecognizer.createFromOptions(fs, { baseOptions: { modelAssetPath: './vendor/gesture_recognizer.task', delegate: 'CPU' }, runningMode: 'VIDEO', numHands: 1 });
      return true;
    } catch (e2) { console.warn('gesture init failed', e2); return false; }
  }
}

function loop() {
  if (!running) return;
  const v = ui.video;
  if (v.readyState >= 2) {
    const now = performance.now();
    const r = rec.recognizeForVideo(v, now);
    const ctx = ui.canvas.getContext('2d');
    ui.canvas.width = v.videoWidth; ui.canvas.height = v.videoHeight;
    ctx.clearRect(0, 0, ui.canvas.width, ui.canvas.height);
    let name = null, fingers = 0;
    if (r.landmarks && r.landmarks.length) {
      const du = new DrawingUtils(ctx);
      du.drawConnectors(r.landmarks[0], GestureRecognizer.HAND_CONNECTIONS, { color: '#6fb3ff', lineWidth: 3 });
      du.drawLandmarks(r.landmarks[0], { color: '#ff8a4c', radius: 3 });
      fingers = countFingers(r.landmarks[0]);
      const g = r.gestures && r.gestures[0] && r.gestures[0][0];
      if (g && g.score > 0.55 && g.categoryName !== 'None') name = g.categoryName;
    }
    const key = name || (fingers ? 'F' + fingers : null);
    if (key !== last.key) last = { key, since: now };
    const held = key ? Math.min(1, (now - last.since) / HOLD_MS) : 0;
    ui.ring.style.setProperty('--p', held);
    ui.label.textContent = key ? labelFor(name, fingers) : 'Show your hand';
    if (key && held >= 1 && now > coolUntil) {
      coolUntil = now + COOLDOWN_MS; last.since = now + COOLDOWN_MS;
      window.dispatchEvent(new CustomEvent('coldsip-gesture', { detail: { name, fingers } }));
      ui.box.classList.add('fired'); setTimeout(() => ui.box.classList.remove('fired'), 400);
    }
  }
  requestAnimationFrame(loop);
}
function labelFor(name, f) {
  return ({ Open_Palm: '✋ open palm', Thumb_Up: '👍 thumbs up', Closed_Fist: '✊ fist', Victory: '✌️ two', Pointing_Up: '☝️ one', ILoveYou: '🤟', Thumb_Down: '👎' }[name] || '') + (f ? `  · ${f} finger${f > 1 ? 's' : ''}` : '');
}

export async function startGestures() {
  if (running && stream) return true;
  ui.box = document.getElementById('gbox'); ui.video = document.getElementById('gvideo');
  ui.canvas = document.getElementById('gcanvas'); ui.label = document.getElementById('glabel'); ui.ring = document.getElementById('gring');
  ui.box.hidden = false; ui.label.textContent = 'Loading hand tracking…';
  if (!(await init())) { ui.label.textContent = 'Hand tracking is not supported on this device.'; return false; }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 640 } } });
  } catch (e) { ui.label.textContent = 'Camera blocked: allow it to use gestures.'; return false; }
  ui.video.srcObject = stream; await ui.video.play();
  running = true; requestAnimationFrame(loop); return true;
}
export function stopGestures() {
  running = false; if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
  if (ui.box) ui.box.hidden = true;
}
export function pauseGestures(p) { if (p) { running = false; if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; } } }
window.ColdsipGestures = { startGestures, stopGestures, pauseGestures, countFingers };
