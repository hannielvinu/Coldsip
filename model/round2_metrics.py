"""Round 2 metrics: performance map across outdoor conditions, refrigerant charge added by the plates,
annual energy and CO2 per unit, NPV. Food-grade CaCl2 (35 wt% guard). Run: COLDSIP_DESICCANT=CaCl2 python3 round2_metrics.py"""
import json, os, glob, math
import numpy as np
import CoolProp.CoolProp as CP
import coldsip_model as M
HERE = os.path.dirname(os.path.abspath(__file__))
M.PARAMS["xi_cap"] = 0.35 if M.DESICCANT == "CaCl2" else None
M.PARAMS["P_aux"] = M.size_exchangers()["P_aux_W"]
p = M.PARAMS
out = {"desiccant": M.DESICCANT}

# 1. Performance map: night bedroom, 2 people, outdoor dry-bulb x dew point grid
DBs = list(range(26, 47, 2)); DPs = list(range(14, 31, 2))
grid = []
for DP in DPs:
    row = []
    for DB in DBs:
        if DP > DB: row.append(None); continue
        Tc = DB + p["dT_cond"]; Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=1)
        c = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc)
        a = M.baseline_as_sold(DB, DP, Tc, 1)
        row.append(dict(ok=c["regen_ok"], T_abs=c["Td"], kgh=round(c["mw"] * 3600, 3),
                        cap_kgh=round(M.regen_capacity(c["aw"], c["Treg"], Wo) * 3600, 3), Treg=c["Treg"],
                        RH_normal=round(a["RH"] * 100, 1)))
    grid.append(row)
out["map"] = dict(DB=DBs, DP=DPs, cells=grid)
cells = [x for r in grid for x in r if x]
out["map_summary"] = dict(points=len(cells), feasible=sum(x["ok"] for x in cells),
                          min_margin_pct=round(min(100 * (x["cap_kgh"] / x["kgh"] - 1) for x in cells if x["ok"] and x["kgh"] > 0), 1))

# 2. Refrigerant charge added by the two plates (R32): internal channel volume estimate
#    cold plate: 2 x 300 x 180 mm face, 1.0 mm x 6 mm channels at 50% open area, 1 mm high -> volume; two-phase density at 14 C, x~0.3
def plate_volume(w, h, gap=0.001, open_frac=0.5): return w * h * gap * open_frac
V_cold = plate_volume(0.300, 0.180); V_hot = plate_volume(0.300, 0.270)
rho_l = CP.PropsSI("D", "T", 287.15, "Q", 0, "R32"); rho_v = CP.PropsSI("D", "T", 287.15, "Q", 1, "R32")
x = 0.3; alpha = 1 / (1 + (1 - x) / x * rho_v / rho_l)            # homogeneous void fraction
rho_tp = alpha * rho_v + (1 - alpha) * rho_l
rho_hot = CP.PropsSI("D", "T", 323.15, "P", CP.PropsSI("P", "T", 313.15, "Q", 0, "R32"), "R32")  # superheated vapour at 50 C, 40 C condensing
out["charge"] = dict(V_cold_mL=round(V_cold * 1e6, 1), V_hot_mL=round(V_hot * 1e6, 1),
                     rho_two_phase=round(rho_tp, 1), rho_hot_gas=round(rho_hot, 1),
                     added_g=round((V_cold * rho_tp + V_hot * rho_hot) * 1000, 1),
                     typical_charge_g=1050, note="sample 1.5 TR R32 label: 1.05 kg (demo label); plate geometry is the design estimate")
out["charge"]["added_pct"] = round(100 * out["charge"]["added_g"] / 1050, 1)

# 3. Annual energy, CO2 and NPV per unit (Mumbai, from summary + day scenario)
S = {c["city"]: c for c in json.load(open(os.path.join(HERE, "results", "summary.json")))["cities"]}
R = json.load(open(os.path.join(HERE, "results", "report_numbers.json")))
TARIFF, EF, YEARS, RATE = 8.0, 0.727, 10, 0.08
def npv(annual, capex): return round(-capex + sum(annual / (1 + RATE) ** t for t in range(1, YEARS + 1)))
cases = {}
for name, kwh in [("Mumbai bedroom nights", S["Mumbai"]["E_as_sold_kWh"] - S["Mumbai"]["E_coldsip_same_state_kWh"]),
                  ("Mumbai living room days", R["day_scenario"]["Mumbai"]["E_as_sold_kWh"] - R["day_scenario"]["Mumbai"]["E_coldsip_same_state_kWh"]),
                  ("Chennai living room days", R["day_scenario"]["Chennai"]["E_as_sold_kWh"] - R["day_scenario"]["Chennai"]["E_coldsip_same_state_kWh"])]:
    rs = kwh * TARIFF
    cases[name] = dict(kWh=round(kwh), rs=round(rs), co2_kg=round(kwh * EF), co2_10y_kg=round(kwh * EF * YEARS),
                       npv_factory=npv(rs, 4500), npv_kit=npv(rs, 7800))
out["economics"] = dict(tariff=TARIFF, ef=EF, years=YEARS, discount=RATE, cases=cases)
json.dump(out, open(os.path.join(HERE, "results", "round2_metrics.json"), "w"), indent=1)
print(json.dumps({k: out[k] for k in ("map_summary", "charge", "economics")}, indent=1))
