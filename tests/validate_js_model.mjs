import fs from 'fs';
const site = process.argv[2];
const M = await import(site + '/model.mjs');
M.setTables(JSON.parse(fs.readFileSync(site + '/data/model_tables.json')));
let worst = {n: 0, s: 0, d: 0, rh: 0}, cnt = 0;
for (const f of ['Mumbai_bedroom_2', 'Chennai_living_3', 'Kolkata_bedroom_4', 'Delhi_living_1']) {
  const D = JSON.parse(fs.readFileSync(`${site}/data/${f}.json`));
  const [room, people] = [D.room, D.people];
  for (const r of D.rows) {
    const h = M.hour(r[3], r[4], r[2], room, people);
    worst.n = Math.max(worst.n, Math.abs(h.W_normal - r[6]) / r[6]);
    worst.s = Math.max(worst.s, Math.abs(h.W_same - r[7]) / r[7]);
    worst.d = Math.max(worst.d, Math.abs(h.W_dry - r[8]) / r[8]);
    worst.rh = Math.max(worst.rh, Math.abs(h.RH_normal - r[5]));
    cnt++;
  }
}
console.log('hours compared', cnt, 'max rel err normal/same/dry', worst.n.toFixed(4), worst.s.toFixed(4), worst.d.toFixed(4), 'max RH err (points)', worst.rh.toFixed(2));
