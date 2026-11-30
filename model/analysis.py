"""Produces every number used in the report: worked example, sensitivity sweeps, peak sizing.
Run: python3 analysis.py <epw dir>   -> results/report_numbers.json
"""
import copy, glob, json, os, sys
import numpy as np
import coldsip_model as M

HERE = os.path.dirname(os.path.abspath(__file__))
WDIR = sys.argv[1]
EPW = {M.run_city.__name__: None}
files = {os.path.basename(f).split("_")[2].split(".")[0].split("-")[0].replace("New", "Delhi"): f
         for f in glob.glob(os.path.join(WDIR, "*.epw"))}
BASE = copy.deepcopy(M.PARAMS)

def reset():
    M.PARAMS.clear(); M.PARAMS.update(copy.deepcopy(BASE)); M._cop_cache.clear()

out = {}

# ---------- 1. worked example: one real Mumbai monsoon night hour, traced through every equation
reset()
rows = M.read_epw(files["Mumbai"])
cand = [r for r in rows if r[0] == 8 and r[2] == 1]            # August, 01:00
mo, day, hr, DB, DP = sorted(cand, key=lambda r: abs(r[4] - np.median([c[4] for c in cand])))[0]
p = M.PARAMS; p["P_aux"] = M.size_exchangers()["P_aux_W"]
Tc = DB + p["dT_cond"]
Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr)
b = M.baseline(Qs, Ql, Wr, Tc)
a = M.baseline_as_sold(DB, DP, Tc, hr)
c = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc)
w = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc, cold=False)
aw_warm_needed, _ = M.absorber_aw_needed(p["T_room"] + 1, Ql, Wr)
out["worked_example"] = dict(
    date=f"{day:02d}-{mo:02d} {hr:02d}:00", city="Mumbai", DB=DB, DP=DP,
    W_out_gkg=round(Wo * 1000, 2), W_room_gkg=round(Wr * 1000, 2),
    Qs_kW=round(Qs, 3), Ql_kW=round(Ql, 3), SHR=round(Qs / (Qs + Ql), 3),
    water_kg_h=round(c["mw"] * 3600, 3), Tc=Tc, Treg=c["Treg"],
    warm=dict(T_abs=p["T_room"] + 1, aw_needed=round(aw_warm_needed, 3),
              W_eq_reg_gkg=round(M.W_eq(c["Treg"], aw_warm_needed) * 1000, 2),
              regen_kg_h=round(M.regen_capacity(aw_warm_needed, c["Treg"], Wo) * 3600, 3), ok=w["regen_ok"]),
    cold=dict(T_abs=c["Td"], Te=c["Te"], aw=round(c["aw"], 3), xi=round(c["xi"], 3),
              W_eq_abs_gkg=round(M.W_eq(c["Td"], c["aw"]) * 1000, 2),
              W_eq_reg_gkg=round(M.W_eq(c["Treg"], c["aw"]) * 1000, 2),
              regen_kg_h=round(M.regen_capacity(c["aw"], c["Treg"], Wo) * 3600, 3),
              m_sol_g_s=round(c["m_sol"] * 1000, 2), Qabs_kW=round(c["Qabs"], 3), Qreg_kW=round(c["Qreg"], 3),
              Qcond_kW=round(c["Qcond"], 3), COP=round(c["cop"], 2), P_W=round(c["P"] * 1000, 1)),
    base_equal_comfort=dict(Te=round(b["Te"], 2), Qevap_kW=round(b["Qevap"], 3), overcool_kW=round(b["over"], 3),
                            COP=round(b["cop"], 2), P_W=round(b["P"] * 1000, 1)),
    as_sold=dict(Te=a["Te"], RH=round(a["RH"] * 100, 1), COP=round(M.cop(7.0, Tc), 2), P_W=round(a["P"] * 1000, 1)),
)

# ---------- 2. sensitivity sweeps (Mumbai, the most humid AC-heavy case), one parameter at a time
def mumbai(**kw):
    reset(); M.PARAMS.update(kw)
    r = M.run_city(files["Mumbai"])
    return dict(save_same=r["saving_same_state_pct"], save_eq=r["saving_pct"],
                feas=r["regen_feasible_pct_cold"], feas_same=r["regen_feasible_pct_same_state"],
                feas_warm=r["regen_feasible_pct_warm"])
sweeps = {
    "eps_m": [0.50, 0.65, 0.80],
    "dh_dil_frac": [0.05, 0.15, 0.30],
    "dT_cond": [10.0, 12.0, 15.0],
    "T_reg_max": [35.0, 40.0],
    "aw_reg_shift": [-0.05, 0.0, 0.05],
    "eta_is": [0.60, 0.70, 0.80],
    "m_air_reg": [0.06, 0.10, 0.14],
    "K_air_mem_ratio": [0.5, 1.0, 3.0],
}
out["sensitivity_mumbai"] = {k: {str(v): mumbai(**{k: v}) for v in vals} for k, vals in sweeps.items()}

# ---------- 3. peak hour sizing across all cities (99th percentile water removal)
reset()
peaks = {}
for city, f in sorted(files.items()):
    mw = []
    for mo, day, hr, DB, DP in M.read_epw(f):
        if hr in M.PARAMS["on_hours"] and (DB >= 26 or DP >= 20):
            Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr); mw.append(Ql / M.HFG * 3600)
    peaks[city] = dict(p50_kg_h=round(float(np.percentile(mw, 50)), 3), p99_kg_h=round(float(np.percentile(mw, 99)), 3))
out["moisture_load"] = peaks

# ---------- 4. daytime living-room scenario (09:00-21:00, solar gain), all cities
reset()
M.PARAMS.update(on_hours=tuple(range(9, 22)), Q_int_sens=350.0, Q_int_lat=135.0, Q_solar=400.0,
                solar_hours=tuple(range(9, 18)), UA=60.0)
out["day_scenario"] = {city: {k: r[k] for k in ("ac_hours", "saving_same_state_pct", "saving_pct",
                       "regen_feasible_pct_cold", "regen_feasible_pct_warm", "E_as_sold_kWh",
                       "E_coldsip_same_state_kWh", "RH_as_sold_median")}
                       for city, f in sorted(files.items()) for r in [M.run_city(f)]}
reset()
out["sizing"] = M.size_exchangers()
json.dump(out, open(os.path.join(HERE, "results", "report_numbers.json"), "w"), indent=1)
print(json.dumps(out["worked_example"], indent=1))
for k, v in out["sensitivity_mumbai"].items(): print(k, v)
print(out["moisture_load"]); print(json.dumps(out["day_scenario"], indent=0))
