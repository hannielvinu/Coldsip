"""Checks behind every claim in the report. Run: python3 test_model.py <epw dir>"""
import glob, math, os, sys
import CoolProp.CoolProp as CP
import coldsip_model as M

WDIR = sys.argv[1] if len(sys.argv) > 1 else None
results = []

def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))

# T1 property data: saturated LiCl must reproduce the Greenspan (1977) fixed point, RH 11.30 % at 25 C
check("T1 LiCl saturated a_w vs Greenspan 0.113", abs(M.AW_SAT - 0.113) < 0.008, f"a_w={M.AW_SAT:.4f}, xi={M.XI_SAT:.3f}")

# T2 Buck psat vs CoolProp (IAPWS-95) within 0.3 % over 5-50 C
err = max(abs(M.psat(T) / (CP.PropsSI("P", "T", T + 273.15, "Q", 0, "Water") / 1000) - 1) for T in range(5, 51))
check("T2 Buck psat vs IAPWS-95 (<0.3%)", err < 0.003, f"max error {100*err:.3f}%")

# T3 cycle sanity: COP below Carnot, second-law efficiency in a realistic band
ok = True; worst = []
for Te in (3, 7, 14, 18):
    for Tc in (36, 40, 47, 55):
        c = M.cop(Te, Tc); carnot = (Te + 273.15) / (Tc - Te)
        worst.append(c / carnot); ok &= 0.40 < c / carnot < 0.80
check("T3 COP/Carnot in 0.40-0.80", ok, f"range {min(worst):.2f}-{max(worst):.2f}")

# T4 baseline ADP solver closes the sensible heat ratio when not over-cooling
Qs, Ql, Wr, Wo = M.loads(34.0, 18.0)
b = M.baseline(Qs, Ql, Wr, 46.0)
adp = b["Te"] + M.PARAMS["dT_ref"]
check("T4 coil SHR = load SHR (dry day)", b["over"] == 0 and abs(M.shr_line(adp, Wr) - Qs / (Qs + Ql)) < 1e-3,
      f"SHR load {Qs/(Qs+Ql):.3f}, ADP {adp:.2f} C")

if WDIR:
    M.PARAMS["P_aux"] = M.size_exchangers()["P_aux_W"]
    n = bad_mass = bad_energy = bad_T = bad_xi = 0
    for f in sorted(glob.glob(os.path.join(WDIR, "*.epw"))):
        for mo, day, hr, DB, DP in M.read_epw(f):
            if hr not in M.PARAMS["on_hours"] or not (DB >= 26 or DP >= 20):
                continue
            Tc = DB + M.PARAMS["dT_cond"]
            Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr)
            c = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc)
            n += 1
            # T5 water balance: regenerator can release at least what the absorber takes up
            if c["regen_ok"] and M.regen_capacity(c["aw"], c["Treg"], Wo) < c["mw"] - 1e-12: bad_mass += 1
            # T6 energy balance of the cycle
            if abs(c["Qcond"] - (c["Qevap"] + c["Qevap"] / c["cop"])) > 1e-9: bad_energy += 1
            # T7 PS limit: regeneration at or below 40 C
            if c["Treg"] > 40.0 + 1e-9: bad_T += 1
            # T8 no crystallisation: LiCl stays >= 10 points below saturation
            if c["xi"] > M.XI_SAT - 0.10: bad_xi += 1
    check("T5 water balance holds every feasible hour", bad_mass == 0, f"{n} hours, {bad_mass} violations")
    check("T6 condenser = evaporator + compressor", bad_energy == 0, f"{bad_energy} violations")
    check("T7 regeneration <= 40 C in every hour", bad_T == 0, f"{bad_T} violations")
    check("T8 LiCl >= 10 points below saturation", bad_xi == 0, f"{bad_xi} violations")

    # T9 the counter-example in the report: warm absorber cannot regenerate in the Mumbai worked hour
    Qs, Ql, Wr, Wo = M.loads(28.0, 25.0, hr=1)
    w = M.coldsip(Qs, Ql, Wr, Wo, 28.0, 40.0, cold=False)
    c = M.coldsip(Qs, Ql, Wr, Wo, 28.0, 40.0)
    check("T9 worked hour: warm absorber fails, cold absorber works", (not w["regen_ok"]) and c["regen_ok"],
          f"cold T_abs={c['Td']} C, a_w={c['aw']:.3f}")

w = max(len(r[0]) for r in results)
for name, ok, d in results:
    print(f"{'PASS' if ok else 'FAIL'}  {name:<{w}}  {d}")
print(f"{sum(r[1] for r in results)}/{len(results)} passed")
sys.exit(0 if all(r[1] for r in results) else 1)
