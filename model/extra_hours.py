"""Two stress hours for the report: the hottest day hour (40 C cap active) and the most humid night hour."""
import glob, json, os, copy
import coldsip_model as M
HERE = os.path.dirname(os.path.abspath(__file__))
files = {os.path.basename(f).split("_")[2].split(".")[0].split("-")[0].replace("New", "Delhi"): f
         for f in glob.glob(os.path.join(HERE, "..", "weather", "*.epw"))}
base = copy.deepcopy(M.PARAMS)
def trace(city, mo, day, hr, DB, DP, day_case):
    M.PARAMS.clear(); M.PARAMS.update(copy.deepcopy(base)); M._cop_cache.clear()
    if day_case:
        M.PARAMS.update(on_hours=tuple(range(9, 22)), Q_int_sens=350.0, Q_int_lat=135.0, Q_solar=400.0,
                        solar_hours=tuple(range(9, 18)), UA=60.0)
    M.PARAMS["P_aux"] = M.size_exchangers()["P_aux_W"]
    Tc = DB + M.PARAMS["dT_cond"]
    Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr)
    c = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc); a = M.baseline_as_sold(DB, DP, Tc, hr)
    rh0 = M.PARAMS["RH_room"]; M.PARAMS["RH_room"] = a["RH"]
    Qs2, Ql2, Wr2, Wo2 = M.loads(DB, DP, hr=hr); c2 = M.coldsip(Qs2, Ql2, Wr2, Wo2, DB, Tc); M.PARAMS["RH_room"] = rh0
    return dict(city=city, when=f"{day:02d}-{mo:02d} {hr:02d}:00", DB=DB, DP=DP, Tc=Tc, Treg=c["Treg"], T_abs=c["Td"],
                Te=c["Te"], xi=round(c["xi"], 3), water_kg_h=round(c["mw"] * 3600, 3),
                regen_kg_h=round(M.regen_capacity(c["aw"], c["Treg"], Wo) * 3600, 3), ok=c["regen_ok"],
                P_as_sold_W=round(a["P"] * 1000, 1), RH_as_sold=round(a["RH"] * 100, 1), P_same_state_W=round(c2["P"] * 1000, 1))
rows = []
# hottest daytime hour in Delhi
d = max((r for r in M.read_epw(files["Delhi"]) if 9 <= r[2] <= 21), key=lambda r: r[3])
rows.append(trace("Delhi", *d, day_case=True))
# most humid night hour in Kolkata
k = max((r for r in M.read_epw(files["Kolkata"]) if r[2] in base["on_hours"]), key=lambda r: r[4])
rows.append(trace("Kolkata", *k, day_case=False))
json.dump(rows, open(os.path.join(HERE, "results", "stress_hours.json"), "w"), indent=1)
print(json.dumps(rows, indent=1))
