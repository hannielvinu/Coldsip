"""Coldsip: hourly thermodynamic model of a split AC with and without a cold-absorber
liquid-desiccant (LiCl) loop regenerated at <= 40 C.

Every constant used in the report is defined in PARAMS below. Run:
    python3 coldsip_model.py <dir with .epw files>      -> results/summary.json + hourly CSVs
Equation numbers (E1..E14) match the report.
"""
import csv, glob, json, math, os, sys
import numpy as np
import CoolProp.CoolProp as CP

HERE = os.path.dirname(os.path.abspath(__file__))
P_ATM = 101.325            # kPa
CP_AIR = 1.006             # kJ/kg K
HFG = 2450.0               # kJ/kg, latent heat of water near 25 C
M_W, M_LICL = 0.0180153, 0.042394  # kg/mol

PARAMS = dict(
    # room and comfort target (equal comfort for both systems)
    T_room=26.0, RH_room=0.50,
    # reference bedroom 14 m2 x 3 m, night use 22:00-06:00 (sleep-hour peak, see report)
    UA=45.0,                 # W/K envelope conductance
    Q_int_sens=200.0,        # W  2 sleeping adults (2x70) + devices 60
    Q_int_lat=90.0,          # W  2 adults x 45 W latent
    ach=0.7, V_room=42.0,    # infiltration air changes per hour, m3
    on_hours=(22, 23, 0, 1, 2, 3, 4, 5),
    on_if_DB=26.0, on_if_DP=20.0,   # AC used if outdoor DB >= 26 C or dew point >= 20 C
    # vapour-compression cycle (R32, 1.5 TR inverter split)
    refrigerant="R32", eta_is=0.70, superheat=5.0, subcool=5.0,
    dT_cond=12.0,            # condensing temp = outdoor DB + 12 K
    dT_ref=3.0,              # refrigerant to coil/desiccant surface approach, K
    Te_min=3.0,              # lowest allowed evaporating temperature (frost margin), C
    BF=0.12,                 # bypass factor of the wet coil (baseline)
    eps_coil=0.80,           # dry-coil sensible effectiveness (Coldsip)
    m_air_coil=0.32,         # kg/s indoor fan flow (~1000 m3/h)
    # membrane liquid-desiccant exchangers
    eps_m=0.65,              # moisture effectiveness, absorber and regenerator (design assumption, swept 0.5-0.8)
    m_air_abs=0.06,          # kg/s room air through absorber (~170 m3/h)
    m_air_reg=0.10,          # kg/s outdoor air through regenerator (~300 m3/h)
    T_reg_max=40.0,          # PS limit
    dT_reg_src=4.0,          # regenerator desiccant <= condensing temp - 4 K
    dh_dil_frac=0.15,        # dilution heat as fraction of HFG (conservative penalty)
    swing=0.015,             # LiCl mass-fraction swing strong->weak
    eps_shx=0.80,            # strong/weak solution heat exchanger effectiveness
    cp_sol=2.6,              # kJ/kg K LiCl solution ~35 wt% (approx.)
    P_aux=None,              # W, computed by size_exchangers() (pumps + extra fan pressure drop)
    aw_reg_shift=0.0,        # sensitivity: relative change of a_w at regenerator temperature (T-dependence)
    xi_cap=None,             # optional concentration guard (e.g. 0.35 for CaCl2)
    xi_store=0.40,           # buffer-tank strong solution, used only if an hour cannot regenerate
    Q_solar=0.0, solar_hours=(),     # W solar gain (day scenario only)
    # membrane exchanger geometry (flat-plate, counter-flow, hydrophobic PP/PTFE membrane)
    gap_air=0.002,           # m air channel gap
    pitch=0.0045,            # m repeat distance: air gap + 2 membranes + desiccant film + polymer wall
    K_air_mem_ratio=1.0,     # membrane vapour resistance taken equal to air-side resistance (conservative)
    eta_fan=0.35, eta_pump=0.20, dp_sol=40e3, P_pump_min=3.0,
)

def size_exchangers(p=PARAMS):
    """E15-E18  membrane area, core volume, air pressure drop and auxiliary power."""
    NTU = -math.log(1 - p["eps_m"])                          # E15 eps = 1 - exp(-NTU) (C_air/C_sol -> 0)
    Dh = 2 * p["gap_air"]
    nu, k_air, rho, mu = 7.54, 0.0263, 1.16, 1.85e-5
    h = nu * k_air / Dh                                      # E16 fully developed laminar, parallel plates
    hm = h / (CP_AIR * 1000 * 0.85 ** (2 / 3))               # Chilton-Colburn, Le = 0.85
    K = hm / (1 + p["K_air_mem_ratio"])                      # air + membrane resistances in series
    out = {}
    P_aux = 0.0
    for tag, m in (("absorber", p["m_air_abs"]), ("regenerator", p["m_air_reg"])):
        A = NTU * m / K                                      # E17
        n_ch = 40 if tag == "absorber" else 60              # air channels
        height = 0.30
        depth = A / (2 * n_ch * height)                      # flow length, each channel has 2 membrane faces
        width = n_ch * p["pitch"]
        v = m / rho / (n_ch * p["gap_air"] * height)
        Re = rho * v * Dh / mu
        dp = 96 / Re * depth / Dh * rho * v ** 2 / 2 + 1.5 * rho * v ** 2 / 2   # E18 friction + entry/exit
        P_fan = m / rho * dp / p["eta_fan"]
        P_pump = max(p["P_pump_min"], 3e-6 * p["dp_sol"] / p["eta_pump"])
        P_aux += P_fan + P_pump
        out[tag] = dict(NTU=round(NTU, 3), K=round(K, 4), area_m2=round(A, 2), n_channels=n_ch,
                        core_WxHxD_mm=[round(width * 1000), round(height * 1000), round(depth * 1000)],
                        core_volume_L=round(width * height * depth * 1000, 1), air_velocity=round(v, 2),
                        Re=round(Re), dp_Pa=round(dp, 1), P_fan_W=round(P_fan, 1), P_pump_W=round(P_pump, 1))
    out["P_aux_W"] = round(P_aux, 1)
    return out

# ---------------------------------------------------------------- properties
def psat(T):
    """E1  Buck (1981) saturation pressure over water, kPa."""
    return 0.61121 * math.exp((18.678 - T / 234.5) * (T / (257.14 + T)))

def W_of_pv(pv):
    """E2  humidity ratio, kg/kg dry air."""
    return 0.62198 * pv / (P_ATM - pv)

def pv_of_W(W):
    return W * P_ATM / (0.62198 + W)

DESICCANTS = {  # name: (data file, ions per formula unit nu, molar mass kg/mol)
    "LiCl": ("licl_hamer_wu_1972_table9.csv", 2, M_LICL),
    "CaCl2": ("cacl2_staples_nuttall_1977_table26.csv", 3, 0.110984),
}
DESICCANT = os.environ.get("COLDSIP_DESICCANT", "LiCl")

def load_desiccant(name):
    """E3 data: water activity vs mass fraction from NIST-evaluated osmotic coefficients at 25 C."""
    global _xi_tab, _aw_tab, AW_SAT, XI_SAT, DESICCANT
    fname, nu, M = DESICCANTS[name]
    t = np.genfromtxt([l for l in open(os.path.join(HERE, "data", fname)) if not l.startswith("#")],
                      delimiter=",", names=True)
    m, phi = t["m"], t["phi"]
    _xi_tab = m * M / (1 + m * M)
    _aw_tab = np.exp(-nu * m * M_W * phi)          # E3 a_w = exp(-nu m M_w phi)
    AW_SAT, XI_SAT, DESICCANT = float(_aw_tab[-1]), float(_xi_tab[-1]), name

load_desiccant(DESICCANT)

def aw_of_xi(xi):
    """E3  water activity vs mass fraction (25 C data, assumed T-independent)."""
    return float(np.interp(xi, _xi_tab, _aw_tab))

def xi_of_aw(aw):
    return float(np.interp(aw, _aw_tab[::-1], _xi_tab[::-1]))

def W_eq(T, aw):
    """E4  humidity ratio of air in equilibrium with solution at T."""
    return W_of_pv(aw * psat(T))

# ---------------------------------------------------------------- refrigerant cycle
_cop_cache = {}
def cop(Te, Tc, p=PARAMS):
    """E5  R32 single-stage cycle COP (cooling) with superheat, subcooling, isentropic efficiency."""
    key = (round(Te, 1), round(Tc, 1))
    if key in _cop_cache:
        return _cop_cache[key]
    R = p["refrigerant"]
    pe = CP.PropsSI("P", "T", Te + 273.15, "Q", 1, R)
    pc = CP.PropsSI("P", "T", Tc + 273.15, "Q", 0, R)
    T1 = Te + p["superheat"] + 273.15
    h1 = CP.PropsSI("H", "T", T1, "P", pe, R); s1 = CP.PropsSI("S", "T", T1, "P", pe, R)
    h2s = CP.PropsSI("H", "P", pc, "S", s1, R)
    h2 = h1 + (h2s - h1) / p["eta_is"]
    h3 = CP.PropsSI("H", "T", Tc - p["subcool"] + 273.15, "P", pc, R)
    c = (h1 - h3) / (h2 - h1)
    _cop_cache[key] = c
    return c

# ---------------------------------------------------------------- loads
def loads(DB, DP, p=PARAMS, hr=None):
    """E6/E7  sensible and latent load (kW) of the reference bedroom."""
    Wr = W_of_pv(p["RH_room"] * psat(p["T_room"]))
    Wo = W_of_pv(psat(DP))
    m_inf = p["ach"] * p["V_room"] / 3600 * 1.16          # kg/s
    Qs = (p["UA"] * (DB - p["T_room"]) + p["Q_int_sens"]) / 1000 + m_inf * CP_AIR * (DB - p["T_room"])
    Ql = m_inf * (Wo - Wr) * HFG + p["Q_int_lat"] / 1000
    if hr is not None and hr in p["solar_hours"]:
        Qs += p["Q_solar"] / 1000
    return max(Qs, 0.05), max(Ql, 0.0), Wr, Wo

# ---------------------------------------------------------------- baseline: wet coil at equal comfort
def shr_line(adp, Wr, p=PARAMS):
    ds = CP_AIR * (p["T_room"] - adp)
    dl = HFG * max(Wr - W_of_pv(psat(adp)), 0.0)
    return ds / (ds + dl)

def baseline(Qs, Ql, Wr, Tc, p=PARAMS):
    """E8  apparatus dew point from load SHR; if below the frost limit the coil over-cools."""
    shr = Qs / (Qs + Ql)
    adp_min = p["Te_min"] + p["dT_ref"]
    lo, hi = adp_min, p["T_room"] - 0.01
    if shr_line(lo, Wr) > shr:          # cannot reach the load SHR: over-cool
        adp = lo
        Qcoil = Ql / (1 - shr_line(adp, Wr))
        over = Qcoil - Qs - Ql
    else:
        for _ in range(60):
            mid = (lo + hi) / 2
            if shr_line(mid, Wr) > shr: hi = mid
            else: lo = mid
        adp = (lo + hi) / 2
        Qcoil, over = Qs + Ql, 0.0
    Te = adp - p["dT_ref"]
    c = cop(Te, Tc)
    return dict(Te=Te, Qevap=Qcoil, over=over, P=Qcoil / c, cop=c)

def baseline_as_sold(DB, DP, Tc, hr=None, p=PARAMS, Te_fixed=7.0):
    """E8b  'as-sold' AC: holds 26 C at a typical evaporating temperature; room humidity floats
    to the value where the coil's moisture removal equals the latent load."""
    adp = Te_fixed + p["dT_ref"]
    rh0 = p["RH_room"]
    lo, hi = 0.30, 0.95
    for _ in range(50):
        rh = (lo + hi) / 2
        p["RH_room"] = rh
        Qs, Ql, Wr, Wo = loads(DB, DP, p, hr)
        if shr_line(adp, Wr) > Qs / (Qs + Ql): lo = rh       # coil too dry -> room humidity rises
        else: hi = rh
    p["RH_room"] = rh0
    c = cop(Te_fixed, Tc)
    return dict(RH=rh, Qevap=Qs + Ql, P=(Qs + Ql) / c, Te=Te_fixed)

# ---------------------------------------------------------------- Coldsip
def absorber_aw_needed(Td, Ql, Wr, p=PARAMS):
    """E9/E10  water activity the absorber solution must have to remove the latent load."""
    mw = Ql / HFG                                   # kg/s water to remove
    W_out = Wr - mw / p["m_air_abs"]
    W_eq_need = Wr - (Wr - W_out) / p["eps_m"]
    if W_eq_need <= 0:
        return None, mw
    return pv_of_W(W_eq_need) / psat(Td), mw

def regen_capacity(aw, Treg, Wo, p=PARAMS):
    """E11  water the regenerator can release into outdoor air (kg/s)."""
    return max(p["m_air_reg"] * p["eps_m"] * (W_eq(Treg, aw * (1 + p["aw_reg_shift"])) - Wo), 0.0)

def coldsip(Qs, Ql, Wr, Wo, DB, Tc, p=PARAMS, cold=True):
    """Pick the warmest absorber temperature at which <= 40 C regeneration still balances the water."""
    Treg = min(p["T_reg_max"], Tc - p["dT_reg_src"])
    # dry sensible coil: warmest evaporating temperature that still meets the sensible load
    Ts = p["T_room"] - Qs / (p["m_air_coil"] * CP_AIR)
    Te_coil = min(p["T_room"] - (p["T_room"] - Ts) / p["eps_coil"] - p["dT_ref"], 20.0)
    grid = [t / 2 for t in range(40, 5, -1)] if cold else [p["T_room"] + 1 - p["dT_ref"]]
    best = None
    for Te_abs in grid:
        Td = Te_abs + p["dT_ref"]
        aw, mw = absorber_aw_needed(Td, Ql, Wr)
        aw_floor = max(AW_SAT * 1.05, aw_of_xi(p["xi_cap"])) if p.get("xi_cap") else AW_SAT * 1.05
        if aw is None or aw < aw_floor:
            continue
        if regen_capacity(aw, Treg, Wo) >= mw:
            best = (Te_abs, Td, aw, mw); break
    regen_ok = best is not None
    if not regen_ok:          # Drybank hour: absorber runs on stored strong solution
        aw = aw_of_xi(p["xi_store"]); mw = Ql / HFG
        # coldest-needed absorber temp for stored solution
        Td = None
        for Te_abs in [t / 2 for t in range(40, 5, -1)]:
            a, _ = absorber_aw_needed(Te_abs + p["dT_ref"], Ql, Wr)
            if a is not None and a >= aw:
                Td = Te_abs + p["dT_ref"]; break
        if Td is None:
            Td = p["Te_min"] + p["dT_ref"]
        best = (Td - p["dT_ref"], Td, aw, mw)
    Te_abs, Td, aw, mw = best
    Te = max(min(Te_coil, Te_abs), p["Te_min"])
    Qabs = mw * HFG * (1 + p["dh_dil_frac"])                     # E12
    xi_s = xi_of_aw(aw); xi_w = xi_s - p["swing"]
    m_sol = mw * xi_w / (xi_s - xi_w)                            # E13 strong-solution flow, kg/s
    Qreg = (mw * HFG * (1 + p["dh_dil_frac"]) +
            m_sol * p["cp_sol"] * (Treg - Td) * (1 - p["eps_shx"])) if regen_ok else 0.0   # E14
    Qevap = Qs + Qabs
    c = cop(Te, Tc)
    P = Qevap / c + p["P_aux"] / 1000
    Qcond = Qevap + Qevap / c
    return dict(Te=Te, Td=Td, Treg=Treg, aw=aw, xi=xi_s, mw=mw, m_sol=m_sol, Qabs=Qabs, Qreg=Qreg,
                Qcond=Qcond, Qevap=Qevap, P=P, cop=c, regen_ok=regen_ok)

# ---------------------------------------------------------------- one city, one year
def read_epw(path):
    rows = [l.split(",") for l in open(path).read().splitlines()[8:]]
    return [(int(r[1]), int(r[2]), int(r[3]) - 1, float(r[6]), float(r[7])) for r in rows]

def run_city(path, p=PARAMS, write_csv=None):
    p["P_aux"] = size_exchangers(p)["P_aux_W"]
    name = os.path.basename(path).split("_")[2].split(".")[0].split("-")[0]
    name = {"New": "Delhi"}.get(name, name)
    tot = dict(hours=0, E_base=0.0, E_cold=0.0, E_warm_feasible=0, over_h=0, over_kWh=0.0,
               regen_ok=0, water_kg=0.0, Qreg_kWh=0.0, Qcond_kWh=0.0, Te_b=[], Te_c=[], xi=[], aw=[],
               warm_ok=0, E_sold=0.0, E_same=0.0, same_ok=0, RH_sold=[], Qevap_b=0.0, Qevap_c=0.0, night_debt=[], Treg=[])
    debt = 0.0; out = []
    for mo, day, hr, DB, DP in read_epw(path):
        if hr not in p["on_hours"] or not (DB >= p["on_if_DB"] or DP >= p["on_if_DP"]):
            if hr == 6 and debt > 0:
                tot["night_debt"].append(debt); debt = 0.0
            continue
        Tc = DB + p["dT_cond"]
        Qs, Ql, Wr, Wo = loads(DB, DP, hr=hr)
        b = baseline(Qs, Ql, Wr, Tc)
        c = coldsip(Qs, Ql, Wr, Wo, DB, Tc)
        w = coldsip(Qs, Ql, Wr, Wo, DB, Tc, cold=False)
        a = baseline_as_sold(DB, DP, Tc, hr)
        tot["E_sold"] += a["P"]; tot["RH_sold"].append(a["RH"])
        rh0 = p["RH_room"]; p["RH_room"] = a["RH"]               # Coldsip at the SAME room state as the as-sold AC
        Qs2, Ql2, Wr2, Wo2 = loads(DB, DP, p, hr)
        c2 = coldsip(Qs2, Ql2, Wr2, Wo2, DB, Tc)
        p["RH_room"] = rh0
        tot["E_same"] += c2["P"]; tot["same_ok"] += c2["regen_ok"]
        tot["hours"] += 1; tot["E_base"] += b["P"]; tot["E_cold"] += c["P"]
        tot["Qevap_b"] += b["Qevap"]; tot["Qevap_c"] += c["Qevap"]
        tot["over_h"] += b["over"] > 0; tot["over_kWh"] += b["over"]
        tot["regen_ok"] += c["regen_ok"]; tot["warm_ok"] += w["regen_ok"]
        tot["water_kg"] += c["mw"] * 3600; tot["Qreg_kWh"] += c["Qreg"]; tot["Qcond_kWh"] += c["Qcond"]
        tot["Te_b"].append(b["Te"]); tot["Te_c"].append(c["Te"]); tot["xi"].append(c["xi"])
        tot["aw"].append(c["aw"]); tot["Treg"].append(c["Treg"])
        if not c["regen_ok"]:
            debt += c["mw"] * 3600
        out.append([mo, day, hr, DB, DP, round(Qs, 3), round(Ql, 3), round(b["Te"], 2), round(b["P"], 4),
                    round(b["over"], 3), round(c["Te"], 2), round(c["Td"], 2), round(c["xi"], 4),
                    round(c["P"], 4), int(c["regen_ok"]), round(c["Qreg"], 4)])
    if debt > 0: tot["night_debt"].append(debt)
    if write_csv:
        with open(write_csv, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["month", "day", "hour", "DB", "DP", "Qs_kW", "Ql_kW", "Te_base", "P_base_kW",
                         "overcool_kW", "Te_coldsip", "T_absorber", "xi_LiCl", "P_coldsip_kW", "regen_ok", "Qreg_kW"])
            wr.writerows(out)
    h = tot["hours"]
    worst_debt = max(tot["night_debt"] or [0.0])
    xi_store, xi_weak = p["xi_store"], p["xi_store"] - 0.10
    tank_kg = worst_debt * xi_weak / (xi_store - xi_weak)       # strong solution needed to absorb the debt
    return dict(
        city=name, ac_hours=h,
        E_base_kWh=round(tot["E_base"], 1), E_coldsip_kWh=round(tot["E_cold"], 1),
        saving_pct=round(100 * (1 - tot["E_cold"] / tot["E_base"]), 1),
        E_as_sold_kWh=round(tot["E_sold"], 1),
        saving_vs_as_sold_pct=round(100 * (1 - tot["E_cold"] / tot["E_sold"]), 1),
        E_coldsip_same_state_kWh=round(tot["E_same"], 1),
        saving_same_state_pct=round(100 * (1 - tot["E_same"] / tot["E_sold"]), 1),
        regen_feasible_pct_same_state=round(100 * tot["same_ok"] / h, 1),
        RH_as_sold_median=round(100 * float(np.median(tot["RH_sold"])), 1),
        RH_as_sold_p90=round(100 * float(np.percentile(tot["RH_sold"], 90)), 1),
        overcool_hours_base=tot["over_h"], overcool_kWh_base=round(tot["over_kWh"], 1),
        regen_feasible_pct_cold=round(100 * tot["regen_ok"] / h, 1),
        regen_feasible_pct_warm=round(100 * tot["warm_ok"] / h, 1),
        Te_base_median=round(float(np.median(tot["Te_b"])), 1),
        Te_coldsip_median=round(float(np.median(tot["Te_c"])), 1),
        xi_range=[round(float(np.percentile(tot["xi"], 5)), 3), round(float(np.percentile(tot["xi"], 95)), 3)],
        aw_median=round(float(np.median(tot["aw"])), 3),
        water_removed_kg=round(tot["water_kg"], 1),
        Qreg_share_of_cond_heat_pct=round(100 * tot["Qreg_kWh"] / tot["Qcond_kWh"], 1),
        Treg_max=round(max(tot["Treg"]), 1),
        drybank_worst_night_water_kg=round(worst_debt, 2), drybank_tank_kg=round(tank_kg, 1),
        COP_base_mean=round(tot["Qevap_b"] / tot["E_base"], 2),
        COP_coldsip_mean=round(tot["Qevap_c"] / tot["E_cold"], 2),
    )

if __name__ == "__main__":
    wdir = sys.argv[1]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    res = []
    for f in sorted(glob.glob(os.path.join(wdir, "*.epw"))):
        tmp = os.path.join(HERE, "results", "_tmp.csv")
        r = run_city(f, write_csv=tmp)
        os.replace(tmp, os.path.join(HERE, "results", f"hourly_{r['city']}.csv"))
        res.append(r)
        print(json.dumps(r))
    json.dump(dict(params=PARAMS, sizing=size_exchangers(), cities=res), open(os.path.join(HERE, "results", "summary.json"), "w"), indent=1)
