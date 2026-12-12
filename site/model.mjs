// Coldsip model, JavaScript port of model/coldsip_model.py (same equations, E1-E19).
// Runs in the browser (live weather) and in Node (validation test). Tables: data/model_tables.json
const P_ATM = 101.325, CP_AIR = 1.006, HFG = 2450.0;
let T = null;

export function setTables(t) { T = t; }
export const psat = (t) => 0.61121 * Math.exp((18.678 - t / 234.5) * (t / (257.14 + t)));      // E1
export const W_of_pv = (pv) => 0.62198 * pv / (P_ATM - pv);                                     // E2
export const pv_of_W = (W) => W * P_ATM / (0.62198 + W);
function interp(x, xs, ys) {
  if (x <= xs[0]) return ys[0];
  for (let i = 1; i < xs.length; i++) if (x <= xs[i]) return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]);
  return ys[ys.length - 1];
}
export const aw_of_xi = (xi) => interp(xi, T.cacl2.xi, T.cacl2.aw);                             // E3
export const xi_of_aw = (aw) => interp(aw, [...T.cacl2.aw].reverse(), [...T.cacl2.xi].reverse());
const AW_SAT = () => T.cacl2.aw[T.cacl2.aw.length - 1];
export const W_eq = (t, aw) => W_of_pv(aw * psat(t));                                          // E4
export function cop(Te, Tc) {                                                                    // E5 (CoolProp R32 grid)
  const fi = Math.min(Math.max((Te - T.Te0) / T.dTe, 0), T.nTe - 1.001), fj = Math.min(Math.max((Tc - T.Tc0) / T.dTc, 0), T.nTc - 1.001);
  const i = Math.floor(fi), j = Math.floor(fj), a = fi - i, b = fj - j, g = T.cop;
  return g[i][j] * (1 - a) * (1 - b) + g[i + 1][j] * a * (1 - b) + g[i][j + 1] * (1 - a) * b + g[i + 1][j + 1] * a * b;
}
export function roomParams(room, people) {
  const p = { ...T.params, P_aux: T.P_aux, xi_cap: T.xi_cap };
  if (room === 'living') Object.assign(p, { on_hours: [...Array(13)].map((_, k) => 9 + k), Q_solar: 400, solar_hours: [...Array(9)].map((_, k) => 9 + k), UA: 60, Q_int_sens: 150 + 70 * people, Q_int_lat: 45 * people });
  else Object.assign(p, { on_hours: [22, 23, 0, 1, 2, 3, 4, 5], Q_solar: 0, solar_hours: [], Q_int_sens: 60 + 70 * people, Q_int_lat: 45 * people });
  return p;
}
export function loads(DB, DP, hr, p, rh) {                                                       // E6, E7
  const Wr = W_of_pv((rh ?? p.RH_room) * psat(p.T_room)), Wo = W_of_pv(psat(DP));
  const m_inf = p.ach * p.V_room / 3600 * 1.16;
  let Qs = (p.UA * (DB - p.T_room) + p.Q_int_sens) / 1000 + m_inf * CP_AIR * (DB - p.T_room);
  if (p.solar_hours.includes(hr)) Qs += p.Q_solar / 1000;
  const Ql = m_inf * (Wo - Wr) * HFG + p.Q_int_lat / 1000;
  return { Qs: Math.max(Qs, 0.05), Ql: Math.max(Ql, 0), Wr, Wo };
}
const shrLine = (adp, Wr, p) => { const ds = CP_AIR * (p.T_room - adp), dl = HFG * Math.max(Wr - W_of_pv(psat(adp)), 0); return ds / (ds + dl); };
export function asSold(DB, DP, Tc, hr, p) {                                                      // E8b
  const adp = 7 + p.dT_ref; let lo = 0.30, hi = 0.95, rh = 0.5, L = null;
  for (let k = 0; k < 50; k++) { rh = (lo + hi) / 2; L = loads(DB, DP, hr, p, rh); if (shrLine(adp, L.Wr, p) > L.Qs / (L.Qs + L.Ql)) lo = rh; else hi = rh; }
  return { RH: rh, P: (L.Qs + L.Ql) / cop(7, Tc), Qs: L.Qs, Ql: L.Ql };
}
function awNeeded(Td, Ql, Wr, p) {                                                               // E9, E10
  const mw = Ql / HFG, Wout = Wr - mw / p.m_air_abs, Weq = Wr - (Wr - Wout) / p.eps_m;
  return Weq <= 0 ? { aw: null, mw } : { aw: pv_of_W(Weq) / psat(Td), mw };
}
const regenCap = (aw, Treg, Wo, p) => Math.max(p.m_air_reg * p.eps_m * (W_eq(Treg, aw) - Wo), 0);   // E11
export function coldsip(L, DB, Tc, p) {                                                           // E12-E14, E19
  const { Qs, Ql, Wr, Wo } = L;
  const Treg = Math.min(p.T_reg_max, Tc - p.dT_reg_src);
  const Ts = p.T_room - Qs / (p.m_air_coil * CP_AIR);
  const TeCoil = Math.min(p.T_room - (p.T_room - Ts) / p.eps_coil - p.dT_ref, 20);
  const floor = Math.max(AW_SAT() * 1.05, p.xi_cap ? aw_of_xi(p.xi_cap) : 0);
  let best = null;
  for (let k = 40; k > 5; k--) {
    const TeAbs = k / 2, Td = TeAbs + p.dT_ref, { aw, mw } = awNeeded(Td, Ql, Wr, p);
    if (aw === null || aw < floor) continue;
    if (regenCap(aw, Treg, Wo, p) >= mw) { best = { TeAbs, Td, aw, mw, ok: true }; break; }
  }
  if (!best) {  // buffer-tank hour (same rule as the Python model): stored strong solution, warmest absorber it allows
    const aw = aw_of_xi(0.40); let Td = null;
    for (let k = 40; k > 5; k--) { const r = awNeeded(k / 2 + p.dT_ref, Ql, Wr, p); if (r.aw !== null && r.aw >= aw) { Td = k / 2 + p.dT_ref; break; } }
    if (Td === null) Td = p.Te_min + p.dT_ref;
    best = { TeAbs: Td - p.dT_ref, Td, aw, mw: Ql / HFG, ok: false };
  }
  const Te = Math.max(Math.min(TeCoil, best.TeAbs), p.Te_min);
  const Qabs = best.mw * HFG * (1 + p.dh_dil_frac), c = cop(Te, Tc);
  return { ...best, Te, Treg, xi: xi_of_aw(best.aw), P: (Qs + Qabs) / c + p.P_aux / 1000, cop: c, litres: best.mw * 3600 };
}
// One hour, both systems, three comparisons (what the screens show)
export function hour(DB, DP, hr, room, people) {
  const p = roomParams(room, people), Tc = DB + p.dT_cond;
  const a = asSold(DB, DP, Tc, hr, p);
  const same = coldsip(loads(DB, DP, hr, p, a.RH), DB, Tc, p);
  const dry = coldsip(loads(DB, DP, hr, p), DB, Tc, p);
  return { RH_normal: a.RH * 100, W_normal: a.P * 1000, W_same: same.P * 1000, W_dry: dry.P * 1000, litres: dry.litres,
           feasible: dry.ok && same.ok, T_absorber: dry.Td, T_regen: dry.Treg, xi: dry.xi };
}
