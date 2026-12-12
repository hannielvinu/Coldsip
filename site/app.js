/* Coldsip Copilot: reads an AC label by camera, asks by voice, plays the user's real night from the Coldsip model.
   No keys, no server: data/*.json is exported from model/export_site_data.py. */
const $ = (id) => document.getElementById(id);
const TARIFF = 8, EF = 0.727, PRICE_FACTORY = 4500, PRICE_KIT = 7800;
const S = { voice: true, label: {}, city: null, room: null, people: null, data: null, night: [], mode: 'dry', auto: false, timer: null };

// ---------- voice
const synth = window.speechSynthesis;
function speak(text, el) {
  if (el) el.textContent = text;
  return new Promise((res) => {
    if (!S.voice || !synth) return setTimeout(res, Math.min(2500, 40 * text.length));
    synth.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-IN'; u.rate = 1.02;
    const v = synth.getVoices().find((x) => /en-IN/i.test(x.lang)) || synth.getVoices().find((x) => /^en/i.test(x.lang));
    if (v) u.voice = v;
    let done = false; const fin = () => { if (!done) { done = true; res(); } };
    u.onend = fin; u.onerror = fin; setTimeout(fin, 900 + 75 * text.length);
    synth.speak(u);
  });
}
const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
function listen() {
  return new Promise((res) => {
    if (!Rec) return res(null);
    const r = new Rec(); r.lang = 'en-IN'; r.interimResults = false; r.maxAlternatives = 3;
    let got = null;
    r.onresult = (e) => { got = Array.from(e.results[0]).map((a) => a.transcript).join(' | '); };
    r.onerror = () => res(null); r.onend = () => res(got);
    try { r.start(); } catch (e) { res(null); }
  });
}
function toast(t) { const el = $('toast'); el.textContent = t; el.classList.add('show'); setTimeout(() => el.classList.remove('show'), 3500); }
function show(id) { document.querySelectorAll('.step').forEach((s) => s.classList.toggle('active', s.id === id)); window.scrollTo({ top: 0, behavior: 'smooth' }); }
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- step 1: camera + OCR
let stream = null;
async function openCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 } } });
    $('video').srcObject = stream; $('video').hidden = false; $('sampleImg').hidden = true; await $('video').play();
    return true;
  } catch (e) { $('ocrStatus').textContent = 'Camera not available here. Use the sample label or skip.'; return false; }
}
function stopCamera() { if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; } }
let tessP = null;
function loadTesseract() {
  if (window.Tesseract) return Promise.resolve(true);
  if (!tessP) tessP = new Promise((res) => {
    const s = document.createElement('script');
    s.src = 'https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js';
    s.onload = () => res(true); s.onerror = () => res(false); document.head.appendChild(s);
  });
  return tessP;
}
function parseLabel(t) {
  const L = {}; const s = t.replace(/\s+/g, ' ');
  let m = s.match(/(\d(?:\.\d)?)\s*(?:TR|Ton|T\))/i); if (m) L.tons = parseFloat(m[1]);
  m = s.match(/(\d{1,2}\.\d)\s*kW/i); if (m) { L.kw = parseFloat(m[1]); if (!L.tons) L.tons = Math.round(L.kw / 3.517 * 2) / 2; }
  m = s.match(/R\s?-?(32|410\s?A|22|290)/i); if (m) L.ref = 'R' + m[1].replace(/\s/g, '').toUpperCase();
  m = s.match(/(\d)\s*Star/i); if (m) L.stars = +m[1];
  return L;
}
async function readLabel(useSample) {
  const wrap = document.querySelector('.camwrap'); const cv = $('canvas'); const ctx = cv.getContext('2d');
  $('ocrStatus').textContent = 'Reading the label…'; wrap.classList.add('scanning');
  if (useSample) { stopCamera(); $('video').hidden = true; $('sampleImg').hidden = false; await new Promise((r) => ($('sampleImg').complete ? r() : ($('sampleImg').onload = r))); }
  const src = useSample ? $('sampleImg') : $('video');
  const w = useSample ? 1280 : src.videoWidth, h = useSample ? 960 : src.videoHeight;
  cv.width = w; cv.height = h; ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, w, h); ctx.drawImage(src, 0, 0, w, h);
  const ok = await loadTesseract();
  let L = {};
  if (ok) {
    try { const r = await window.Tesseract.recognize(cv, 'eng'); L = parseLabel(r.data.text); }
    catch (e) { $('ocrStatus').textContent = 'Could not read the label. Continuing with a 1.5-ton AC.'; }
  } else { $('ocrStatus').textContent = 'Text reader could not load (offline?). Continuing with a 1.5-ton AC.'; }
  wrap.classList.remove('scanning');
  S.label = L; emit('label', { label: L, sample: !!useSample });
  const chips = [];
  if (L.tons) chips.push(`${L.tons} ton`); if (L.kw) chips.push(`${L.kw} kW`); if (L.ref) chips.push(L.ref); if (L.stars) chips.push(`${L.stars} star`);
  $('ocrOut').innerHTML = chips.map((c) => `<span>✓ ${c}</span>`).join('');
  if (chips.length) $('ocrStatus').textContent = useSample ? 'Read from the sample label (not your AC).' : 'Read from your label.';
  const sayIt = chips.length ? `Got it. A ${L.tons || 1.5} ton${L.ref ? ', ' + L.ref : ''}${L.stars ? ', ' + L.stars + ' star' : ''} split AC.` : 'I could not read it clearly, so I will assume a one and a half ton split AC.';
  await speak(sayIt, $('sayCam'));
  stopCamera(); await wait(600); askAll();
}

// ---------- step 2: questions
const Q = [
  { key: 'city', q: 'Which city do you live in?', opts: [['Mumbai', ['mumbai', 'bombay']], ['Chennai', ['chennai', 'madras']], ['Kolkata', ['kolkata', 'calcutta']], ['Delhi', ['delhi']], ['Ahmedabad', ['ahmedabad', 'amdavad']]] },
  { key: 'room', q: 'Is this AC in a bedroom at night, or a living room in the day?', opts: [['bedroom', ['bed', 'night', 'sleep']], ['living', ['living', 'hall', 'day']]], labels: { bedroom: 'Bedroom, at night', living: 'Living room, by day' } },
  { key: 'people', q: 'How many people are usually in the room?', opts: [['1', ['one', '1', 'alone', 'myself']], ['2', ['two', '2', 'couple']], ['3', ['three', '3']], ['4', ['four', '4', 'more', 'five', 'family']]], labels: { 4: '4 or more' } },
];
const AUTO_ANSWERS = { city: 'Mumbai', room: 'bedroom', people: '2' };
function matchAnswer(q, text) {
  if (!text) return null; const t = text.toLowerCase();
  for (const [v, words] of q.opts) if (words.some((w) => t.includes(w))) return v;
  return null;
}
function askOne(q) {
  return new Promise(async (resolve) => {
    $('qText').textContent = q.q; $('heard').textContent = '';
    $('qChips').innerHTML = q.opts.map(([v]) => `<button data-v="${v}">${(q.labels && q.labels[v]) || v}</button>`).join('');
    let answered = false;
    const finish = (v, how) => { if (answered) return; answered = true; $('heard').textContent = `${how}: ${(q.labels && q.labels[v]) || v}`; S[q.key] = q.key === 'people' ? +v : v; emit('answer', { key: q.key, value: v, how }); setTimeout(resolve, 700); };
    $('qChips').querySelectorAll('button').forEach((b) => (b.onclick = () => finish(b.dataset.v, 'You chose')));
    $('micBtn').onclick = async () => { $('heard').textContent = 'Listening…'; const t = await listen(); const v = matchAnswer(q, t); if (v) finish(v, 'I heard'); else $('heard').textContent = t ? `I heard "${t}". Please tap an answer.` : 'Voice is not available here. Please tap an answer.'; };
    await speak(q.q);
    if (S.auto) { await wait(700); finish(AUTO_ANSWERS[q.key], 'Demo answer'); return; }
    if (Rec && S.voice) { $('heard').textContent = 'Listening… (or tap)'; const t = await listen(); const v = matchAnswer(q, t); if (v) finish(v, 'I heard'); else if (!answered) $('heard').textContent = t ? `I heard "${t}". Please tap an answer.` : ''; }
  });
}
async function askAll() {
  show('s-ask');
  for (const q of Q) await askOne(q);
  await loadAndPlay();
}

// ---------- step 3: the night
async function loadAndPlay() {
  const f = `data/${S.city}_${S.room}_${S.people}.json`;
  try { const r = await fetch(f); if (!r.ok) throw new Error(r.status); S.data = await r.json(); }
  catch (e) { toast('Could not load the data for this room (offline?). Nothing was guessed.'); show('s-start'); return; }
  const rows = S.data.rows; // [mo,d,h,DB,DP,RH,Wn,Ws,Wd,L]
  const groups = []; let cur = [];
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i], p = rows[i - 1];
    const cont = p && ((r[2] === p[2] + 1) || (p[2] === 23 && r[2] === 0));
    if (!cont && cur.length) { groups.push(cur); cur = []; }
    cur.push(r);
  }
  if (cur.length) groups.push(cur);
  let full = groups.filter((g) => g.length >= (S.room === 'bedroom' ? 8 : 12));
  const monsoon = full.filter((g) => g[0][0] >= 6 && g[0][0] <= 9); if (monsoon.length >= 5) full = monsoon;
  const mean = (g) => g.reduce((a, r) => a + r[5], 0) / g.length;
  full.sort((a, b) => mean(b) - mean(a));
  S.night = full[Math.floor(full.length * 0.2)] || groups[0]; // a humid monsoon night, not the extreme one (80th percentile)
  const months = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const n0 = S.night[0];
  emit('night', { city: S.city, room: S.room, people: S.people, month: n0[0], day: n0[1], mode: S.mode });
  $('nightTitle').textContent = `A humid ${S.room === 'bedroom' ? 'night' : 'day'} in ${S.city}: ${n0[1]} ${months[n0[0]]} (typical-year weather)`;
  show('s-night');
  await speak(`Here is a typical humid ${S.room === 'bedroom' ? 'night' : 'day'} in ${S.city}. On the left, your AC today. On the right, the same AC with Coldsip.`);
  await play();
}
function setMode(m) { if (S.mode !== m) emit('mode', { mode: m }); S.mode = m; document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('on', t.dataset.mode === m)); }
function spawnDrop() {
  const g = $('drops'); const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  c.setAttribute('cx', 80 + Math.random() * 60); c.setAttribute('cy', 60 + Math.random() * 40); c.setAttribute('r', 3); c.setAttribute('class', 'drop-anim');
  g.appendChild(c);
  c.animate([{ transform: 'translate(0,0)', opacity: 1 }, { transform: `translate(${120 - Math.random() * 20}px,-${40 + Math.random() * 20}px)`, opacity: 0 }], { duration: 1400, easing: 'ease-in' }).onfinish = () => c.remove();
}
async function play() {
  clearInterval(S.timer); $('drops').innerHTML = '';
  const night = S.night; let i = 0, litres = 0, mouldHrs = 0;
  const seasonMould = S.data.rows.filter((r) => r[5] > 60).length;
  $('mouldN').textContent = `${seasonMould.toLocaleString('en-IN')} h`;
  return new Promise((resolve) => {
    const step = () => {
      if (i >= night.length) { clearInterval(S.timer); resolve(sum()); return; }
      const r = night[i];
      const rhN = r[5], rhC = S.mode === 'dry' ? 50 : r[5], wN = r[6], wC = S.mode === 'dry' ? r[8] : r[7];
      litres += r[9]; if (rhN > 60) mouldHrs++;
      $('gN').style.width = rhN + '%'; $('gN').classList.toggle('bad', rhN > 60); $('rhN').textContent = rhN.toFixed(0) + '%';
      $('gC').style.width = rhC + '%'; $('gC').classList.toggle('bad', rhC > 60); $('rhC').textContent = rhC.toFixed(0) + '%';
      $('wN').textContent = wN + ' W'; $('wC').textContent = wC + ' W';
      $('wS').textContent = `${r[7]} W (−${Math.round(100 * (1 - r[7] / r[6]))}%)`;
      $('mould').setAttribute('opacity', Math.min(1, mouldHrs / night.length + 0.1 * (rhN > 60)));
      $('litres').textContent = litres.toFixed(1) + ' L';
      $('clock').textContent = String(r[2]).padStart(2, '0') + ':00';
      $('outdoor').textContent = `outside ${r[3]} °C, dew point ${r[4]} °C`;
      $('tl').style.width = ((i + 1) / night.length * 100) + '%';
      for (let k = 0; k < 4; k++) setTimeout(spawnDrop, k * 300);
      i++;
    };
    step(); S.timer = setInterval(step, 1500);
  });
  function sum() {
    const avgN = night.reduce((a, r) => a + r[5], 0) / night.length;
    const hrs = night.filter((r) => r[5] > 60).length;
    return { avgN, hrs, litres };
  }
}

// ---------- step 4: season + plan
function season(data) {
  const R = (data || S.data).rows; const kN = R.reduce((a, r) => a + r[6], 0) / 1000, kS = R.reduce((a, r) => a + r[7], 0) / 1000;
  const saved = kN - kS; return { kN, kS, saved, pct: 100 * saved / kN, rs: saved * TARIFF, co2: saved * EF, mould: R.filter((r) => r[5] > 60).length, hours: R.length };
}
async function showPlan() {
  const s = season(); const tons = S.label.tons || 1.5;
  emit('season', { city: S.city, room: S.room, people: S.people, rs: s.rs, pct: s.pct, mould: s.mould, co2: s.co2, hours: s.hours, tons });
  $('tSave').textContent = '₹' + Math.round(s.rs).toLocaleString('en-IN');
  $('tPct').textContent = s.pct.toFixed(0) + '%';
  $('tMould').textContent = s.mould.toLocaleString('en-IN');
  $('tCO2').textContent = Math.round(s.co2) + ' kg';
  const pf = PRICE_FACTORY / s.rs, pk = PRICE_KIT / s.rs;
  const other = S.room === 'bedroom' ? 'living' : 'bedroom';
  let o = null; try { const r = await fetch(`data/${S.city}_${other}_${S.people}.json`); if (r.ok) o = season(await r.json()); } catch (e) {}
  const otherLine = o ? `<b>${other === 'living' ? 'The same AC in a living room by day' : 'The same AC in a bedroom at night'}:</b> ₹${Math.round(o.rs).toLocaleString('en-IN')} a season, factory-fit pays back in about ${(PRICE_FACTORY / o.rs).toFixed(1)} years.` : '';
  const valueLine = S.room === 'bedroom' && pf > 5 ? `<b>Honest note:</b> in a room used only at night, electricity alone pays back slowly; the reason to choose it here is a bedroom held below the mould line (${s.mould.toLocaleString('en-IN')} risky hours avoided).` : '';
  $('planList').innerHTML = [
    `<b>Your AC:</b> ${tons}-ton split${S.label.ref ? ', ' + S.label.ref : ''}${S.label.stars ? ', ' + S.label.stars + ' star' : ''}. Coldsip fits it: the absorber clips onto the indoor unit's top grille, the re-dryer onto the outdoor fan outlet.`,
    `<b>New AC:</b> choose Coldsip factory-fitted (about ₹${PRICE_FACTORY.toLocaleString('en-IN')} extra; pays back in about ${pf.toFixed(1)} years for this room).`,
    `<b>This AC:</b> a service-centre kit (about ₹${PRICE_KIT.toLocaleString('en-IN')} installed; about ${pk.toFixed(1)} years). Indoor: two flare joints. Outdoor: two brazed joints and a recharge.`,
    otherLine, valueLine,
    `<b>Nothing changes for you:</b> same remote, one "Dry sleep" mode, no water to refill, filter wash as today.`,
  ].filter(Boolean).map((x) => `<li>${x}</li>`).join('');
  $('planNote').textContent = `Season = ${s.hours.toLocaleString('en-IN')} AC hours from typical-year weather. Savings at the same humidity as your AC today; Dry sleep mode instead keeps 50% humidity for about the same bill. Prices are estimates.`;
  show('s-plan');
  await speak(`Over a typical season, at the same humidity, Coldsip saves you about ${Math.round(s.rs)} rupees and ${s.pct.toFixed(0)} percent of the electricity. Or choose dry sleep and keep the room at fifty percent, below the mould line, all season.`);
}

// ---------- wiring
$('voiceBtn').onclick = () => { S.voice = !S.voice; if (!S.voice && synth) synth.cancel(); $('voiceBtn').textContent = S.voice ? '🔊 Voice on' : '🔇 Voice off'; $('voiceBtn').setAttribute('aria-pressed', S.voice); };
document.querySelectorAll('.tab').forEach((t) => (t.onclick = () => { setMode(t.dataset.mode); play(); }));
$('startBtn').onclick = async () => { S.auto = false; show('s-cam'); const ok = await openCamera(); await speak(ok ? "Hi, I'm Coldsip. Point your camera at the label on your AC's indoor unit, then tap read." : "Hi, I'm Coldsip. I can't open the camera here, so tap use a sample label, or skip.", $('sayCam')); };
$('readBtn').onclick = () => (stream ? readLabel(false) : readLabel(true));
$('sampleBtn').onclick = () => readLabel(true);
$('skipCam').onclick = () => { stopCamera(); askAll(); };
$('replayBtn').onclick = () => play();
$('planBtn').onclick = () => showPlan();
$('againBtn').onclick = () => { setMode('dry'); show('s-start'); };
$('autoBtn').onclick = async () => {
  S.auto = true; show('s-cam');
  await speak("Hi, I'm Coldsip. Let me read this AC's label.", $('sayCam'));
  await readLabel(true);
};
const _loadAndPlay = loadAndPlay;
loadAndPlay = async function () { await _loadAndPlay(); if (S.auto) { await wait(1200); await showPlan(); } };
if (new URLSearchParams(location.search).get('auto') === '1') window.addEventListener('load', () => setTimeout(() => $('autoBtn').click(), 600));

// ---------- hand gestures
S.gest = false;
const G = () => window.ColdsipGestures;
async function setGestures(on) {
  S.gest = on; $('gestBtn').textContent = on ? '✋ Gestures on' : '✋ Gestures off'; $('gestBtn').setAttribute('aria-pressed', on);
  if (!G()) { toast('Gesture module is still loading. Try again in a second.'); S.gest = false; return; }
  if (on) { const ok = await G().startGestures(); if (!ok) { S.gest = false; $('gestBtn').textContent = '✋ Gestures off'; } else speak('Gestures on. Show an open palm to continue, or hold up fingers to pick an answer.'); }
  else G().stopGestures();
}
$('gestBtn').onclick = () => setGestures(!S.gest);
function activeStep() { const s = document.querySelector('.step.active'); return s ? s.id : ''; }
window.addEventListener('coldsip-gesture', (e) => {
  const { name, fingers } = e.detail; const st = activeStep(); emit('gesture', { name, fingers, step: st });
  if (st === 's-start') { if (name === 'Thumb_Up') $('autoBtn').click(); else if (name === 'Open_Palm') $('startBtn').click(); return; }
  if (st === 's-cam') { if (name === 'Thumb_Up') $('sampleBtn').click(); else if (name === 'Open_Palm') $('skipCam').click(); return; }
  if (st === 's-ask') { const b = $('qChips').querySelectorAll('button'); const n = fingers || (name === 'Pointing_Up' ? 1 : name === 'Victory' ? 2 : 0); if (n >= 1 && n <= b.length) { b[n - 1].click(); toast(`✋ ${n} → ${b[n - 1].textContent}`); } return; }
  if (st === 's-night') { if (name === 'Closed_Fist') { const m = S.mode === 'dry' ? 'same' : 'dry'; setMode(m); play(); toast(m === 'dry' ? 'Dry sleep: 50% humidity' : 'Save money: same humidity'); } else if (name === 'Open_Palm' || name === 'Thumb_Up') $('planBtn').click(); return; }
  if (st === 's-plan') { if (name === 'Open_Palm') $('againBtn').click(); }
});
// the label camera and the gesture camera can't run together on most phones
const _openCamera = openCamera;
openCamera = async function () { if (S.gest && G()) G().pauseGestures(true); return _openCamera(); };
const _stopCamera = stopCamera;
stopCamera = function () { _stopCamera(); if (S.gest && G()) G().startGestures(); };
if (new URLSearchParams(location.search).get('gestures') === '1') window.addEventListener('load', () => setTimeout(() => setGestures(true), 800));

// ---------- link to the big screen (two-device mode): open with ?room=<code>
const ROOM = new URLSearchParams(location.search).get('room');
S.link = null; S.who = null;
function emit(type, data) { if (S.link && S.link.open) { try { S.link.send({ type, ...data }); } catch (e) {} } }
function linkBar(text, ok) { const b = $('linkBar'); b.hidden = false; b.textContent = text; b.classList.toggle('ok', !!ok); }
if (ROOM) window.addEventListener('load', () => {
  if (!window.Peer) { linkBar('Could not load the link library. This phone still works on its own.', false); return; }
  linkBar(`Connecting to screen ${ROOM}…`, false);
  const peer = new window.Peer();
  peer.on('open', () => {
    const conn = peer.connect('coldsip-' + ROOM, { reliable: true });
    const t = setTimeout(() => { if (!conn.open) linkBar(`Screen ${ROOM} not found. Check the code on the screen; this phone still works on its own.`, false); }, 9000);
    conn.on('open', () => { clearTimeout(t); S.link = conn; emit('hello', { ua: navigator.userAgent.slice(0, 60) }); linkBar(`Connected to screen ${ROOM}`, true); });
    conn.on('data', (d) => { if (d && d.type === 'welcome') { S.who = d.who; linkBar(`Connected to screen ${ROOM} as ${d.who}`, true); } });
    conn.on('close', () => linkBar('The screen disconnected. This phone still works on its own.', false));
  });
  peer.on('error', (e) => linkBar('Could not reach the screen (' + (e.type || 'network') + '). This phone still works on its own.', false));
});
