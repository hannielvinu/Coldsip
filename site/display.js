// Coldsip Live: the big screen. Phones join with the code / QR; the model runs live on current weather.
import * as M from './model.mjs';
const $ = (id) => document.getElementById(id);
const CITIES = { Mumbai: [19.076, 72.877], Chennai: [13.083, 80.27], Kolkata: [22.573, 88.364], Delhi: [28.614, 77.209], Ahmedabad: [23.023, 72.571] };
const MONTHS = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const judges = new Map(); let nJudge = 0, timer = null;
const fmtT = () => new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
function feed(html) { const li = document.createElement('li'); li.innerHTML = `<span>${fmtT()}</span> ${html}`; $('feed').prepend(li); }
const cache = {};
async function data(city, room, people) { const k = `${city}_${room}_${people}`; if (!cache[k]) { const r = await fetch(`data/${k}.json`); if (!r.ok) throw new Error('data ' + k); cache[k] = await r.json(); } return cache[k]; }

// ---------- live model on current weather
async function liveWeather() {
  const names = Object.keys(CITIES);
  const url = 'https://api.open-meteo.com/v1/forecast?latitude=' + names.map((n) => CITIES[n][0]).join(',') + '&longitude=' + names.map((n) => CITIES[n][1]).join(',') + '&current=temperature_2m,dew_point_2m&timezone=Asia%2FKolkata';
  try {
    const r = await fetch(url, { cache: 'no-store' }); const j = await r.json();
    const arr = Array.isArray(j) ? j : [j];
    if (!arr[0] || !arr[0].current) throw new Error(j.reason || 'no data');
    return { src: 'live', when: arr[0].current.time, rows: names.map((n, i) => ({ city: n, DB: arr[i].current.temperature_2m, DP: arr[i].current.dew_point_2m })) };
  } catch (e) {
    // fail closed: typical-year weather for this date and hour, clearly labelled
    const now = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000); const mo = now.getMonth() + 1, d = now.getDate(), h = now.getHours();
    const room = h >= 9 && h <= 21 ? 'living' : 'bedroom'; const rows = [];
    for (const n of names) {
      const D = await data(n, room, 2); let best = null, bd = 1e9;
      for (const r of D.rows) { const dd = Math.abs((r[0] - mo) * 31 + (r[1] - d)) * 24 + Math.abs(r[2] - h); if (dd < bd) { bd = dd; best = r; } }
      rows.push({ city: n, DB: best[3], DP: best[4], typical: `${best[1]} ${MONTHS[best[0]]} ${String(best[2]).padStart(2, '0')}:00` });
    }
    return { src: 'typical', why: e.message, rows };
  }
}
async function refreshLive() {
  const w = await liveWeather(); const ist = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000), h = ist.getHours();
  const room = h >= 9 && h <= 21 ? 'living' : 'bedroom';
  $('srcTag').textContent = w.src === 'live' ? `live weather · ${w.when.slice(11)} IST` : 'typical-year weather (live feed unavailable)';
  $('srcTag').classList.toggle('live', w.src === 'live');
  $('liveTable').tBodies[0].innerHTML = w.rows.map((r) => {
    const x = M.hour(r.DB, r.DP, h, room, 2);
    const save = Math.round(100 * (1 - x.W_same / x.W_normal));
    return `<tr><td><b>${r.city}</b></td><td>${r.DB.toFixed(0)}° · dew ${r.DP.toFixed(0)}°</td><td><b class="${x.RH_normal > 60 ? 'bad' : ''}">${x.RH_normal.toFixed(0)}%</b></td><td><b class="good">50%</b></td><td><b class="${save >= 0 ? 'good' : 'bad'}">${save >= 0 ? '−' + save : '+' + (-save)}%</b></td><td>${x.feasible ? '<span class="ok">✓</span> ' + x.T_regen.toFixed(0) + ' °C' : '✗ buffer'}</td></tr>`;
  }).join('');
  $('liveNote').textContent = `A ${room === 'living' ? 'living room by day' : 'bedroom at night'}, 2 people, computed now in this browser with the Coldsip model (the same equations as the report). Normal AC = holds 26 °C and lets humidity drift.` + (w.src === 'typical' ? ` Live weather failed (${w.why}); showing typical-year weather for this date and hour.` : '');
  feed(`🌦 model re-ran on ${w.src === 'live' ? 'live' : 'typical-year'} weather for 5 cities`);
}

// ---------- stage: replay the active phone's night
function spawnDrop() {
  const g = $('drops'); const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  c.setAttribute('cx', 80 + Math.random() * 60); c.setAttribute('cy', 60 + Math.random() * 40); c.setAttribute('r', 3); c.setAttribute('class', 'drop-anim'); g.appendChild(c);
  c.animate([{ transform: 'translate(0,0)', opacity: 1 }, { transform: `translate(${110 + Math.random() * 20}px,-${40 + Math.random() * 20}px)`, opacity: 0 }], { duration: 1400, easing: 'ease-in' }).onfinish = () => c.remove();
}
async function playNight(ev, who) {
  const D = await data(ev.city, ev.room, ev.people);
  const night = D.rows.filter((r) => (r[0] === ev.month && r[1] === ev.day && (ev.room === 'living' || r[2] >= 22)) || (ev.room === 'bedroom' && r[2] <= 5 && ((r[0] === ev.month && r[1] === ev.day + 1) || (r[1] === 1 && r[0] === ev.month + 1))));
  $('stageTitle').textContent = `${who}: a humid ${ev.room === 'bedroom' ? 'night' : 'day'} in ${ev.city}, ${ev.day} ${MONTHS[ev.month]} (${ev.people} ${ev.people > 1 ? 'people' : 'person'})`;
  clearInterval(timer); $('drops').innerHTML = ''; let i = 0, L = 0, mould = 0;
  const step = () => {
    if (i >= night.length) { clearInterval(timer); return; }
    const r = night[i], dry = (window.__mode || ev.mode) !== 'same';
    const rhN = r[5], rhC = dry ? 50 : r[5], wC = dry ? r[8] : r[7]; L += r[9]; if (rhN > 60) mould++;
    $('gN').style.width = rhN + '%'; $('gN').classList.toggle('bad', rhN > 60); $('rhN').textContent = rhN.toFixed(0) + '%';
    $('gC').style.width = rhC + '%'; $('rhC').textContent = rhC.toFixed(0) + '%';
    $('wN').textContent = r[6] + ' W'; $('wC').textContent = wC + ' W'; $('litres').textContent = L.toFixed(1) + ' L';
    $('mould').setAttribute('opacity', Math.min(1, mould / night.length));
    $('clock').textContent = String(r[2]).padStart(2, '0') + ':00'; $('outdoor').textContent = `outside ${r[3]} °C, dew point ${r[4]} °C`;
    $('tl').style.width = ((i + 1) / night.length * 100) + '%'; for (let k = 0; k < 4; k++) setTimeout(spawnDrop, k * 300); i++;
  };
  step(); timer = setInterval(step, 1500);
}

// ---------- judges' wall
function renderWall() {
  const done = [...judges.values()].filter((j) => j.season);
  $('cards').innerHTML = [...judges.values()].map((j) => `<div class="card"><div class="who">📱 ${j.name}${j.connected ? '' : ' (left)'}</div>` +
    (j.season ? `<div class="what">${j.season.city}, ${j.season.room === 'bedroom' ? 'bedroom at night' : 'living room by day'}, ${j.season.people} ${j.season.people > 1 ? 'people' : 'person'}${j.label && j.label.tons ? ', ' + j.label.tons + '-ton AC' : ''}</div><div class="num">₹${Math.round(j.season.rs).toLocaleString('en-IN')} a season · ${j.season.pct.toFixed(0)}% less power</div><div class="what">${j.season.mould.toLocaleString('en-IN')} mould-risk hours avoided</div>`
      : `<div class="what">${j.status || 'connected'}</div>`) + '</div>').join('') || '<p class="fine">Waiting for phones…</p>';
  if (done.length) {
    const rs = done.reduce((a, j) => a + j.season.rs, 0), co2 = done.reduce((a, j) => a + j.season.co2, 0), mh = done.reduce((a, j) => a + j.season.mould, 0);
    $('total').hidden = false; $('total').textContent = `If these ${done.length} homes had Coldsip: ₹${Math.round(rs).toLocaleString('en-IN')} saved a season, ${Math.round(co2)} kg CO₂ avoided, ${mh.toLocaleString('en-IN')} mould-risk hours gone.`;
  }
}
const GEST = { Open_Palm: '✋', Thumb_Up: '👍', Closed_Fist: '✊', Victory: '✌️', Pointing_Up: '☝️' };
function onData(conn, d) {
  const j = judges.get(conn.peer); if (!j || !d) return;
  if (d.type === 'hello') { feed(`📱 <b>${j.name}</b> joined`); }
  if (d.type === 'label') { j.label = d.label; j.status = 'read the AC label'; feed(`📷 <b>${j.name}</b>'s phone read the label: ${[d.label.tons && d.label.tons + ' ton', d.label.ref, d.label.stars && d.label.stars + ' star'].filter(Boolean).join(', ') || 'unclear'}${d.sample ? ' (sample label)' : ''}`); }
  if (d.type === 'answer') { j.status = `answered ${d.key}`; feed(`${d.how === 'I heard' ? '🎙 said' : d.how === 'You chose' ? '👆 tapped' : '🤖 demo'} <b>${j.name}</b>: ${d.key} = ${d.value}`); }
  if (d.type === 'gesture') feed(`${GEST[d.name] || '✋'} <b>${j.name}</b> gestured ${d.name ? d.name.replace('_', ' ').toLowerCase() : d.fingers + ' fingers'}`);
  if (d.type === 'night') { j.status = `watching a night in ${d.city}`; window.__mode = d.mode; playNight(d, j.name); feed(`🌙 <b>${j.name}</b>: replaying ${d.city} ${d.day} ${MONTHS[d.month]}`); }
  if (d.type === 'mode') { window.__mode = d.mode; feed(`✊ <b>${j.name}</b> switched to ${d.mode === 'dry' ? 'Dry sleep' : 'Save money'}`); }
  if (d.type === 'season') { j.season = d; feed(`💰 <b>${j.name}</b>: ₹${Math.round(d.rs).toLocaleString('en-IN')} a season in ${d.city}`); }
  renderWall();
}

// ---------- peer link
function start(code) {
  $('code').textContent = code;
  const base = location.href.replace(/display\.html.*$/, '');
  const join = `${base}index.html?room=${code}`;
  try { const q = window.qrcode(0, 'M'); q.addData(join); q.make(); $('qr').innerHTML = q.createSvgTag({ cellSize: 4, margin: 0 }); } catch (e) { $('qr').textContent = join; }
  $('qr').title = join;
  if (!window.Peer) { $('peerState').textContent = 'link library missing: phones work on their own'; return; }
  const peer = new window.Peer('coldsip-' + code);
  peer.on('open', () => { $('peerState').textContent = 'ready: phones can join'; feed(`🖥 screen ready, code <b>${code}</b>`); });
  peer.on('error', (e) => {
    if (e.type === 'unavailable-id') { peer.destroy(); start(String(Math.floor(1000 + Math.random() * 9000))); return; }
    $('peerState').textContent = 'link unavailable (' + e.type + '): phones still work on their own';
  });
  peer.on('connection', (conn) => {
    nJudge += 1; const name = `Judge ${nJudge}`; judges.set(conn.peer, { name, connected: true, status: 'connected' });
    conn.on('open', () => { conn.send({ type: 'welcome', who: name }); renderWall(); });
    conn.on('data', (d) => onData(conn, d));
    conn.on('close', () => { const j = judges.get(conn.peer); if (j) { j.connected = false; feed(`📴 <b>${j.name}</b> left`); renderWall(); } });
  });
}
const tables = await (await fetch('data/model_tables.json')).json(); M.setTables(tables);
start(new URLSearchParams(location.search).get('code') || String(Math.floor(1000 + Math.random() * 9000)));
await refreshLive(); setInterval(refreshLive, 5 * 60 * 1000);
