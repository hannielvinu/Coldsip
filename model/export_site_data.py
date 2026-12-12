"""Exports compact per-city data for the Coldsip Copilot web app (site/data/*.json).
Each file: one AC season for a room type and occupancy, hour by hour, from the same model as the report.
Fields per hour: [month, day, hour, outdoor DB, outdoor dew point, RH normal AC (as sold, %),
W normal AC, W Coldsip same humidity, W Coldsip Dry Sleep (50% RH), litres removed]."""
import glob, json, os, copy
import coldsip_model as M
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "site", "data"); os.makedirs(OUT, exist_ok=True)
BASE = copy.deepcopy(M.PARAMS)
def setp(room, people):
    M.PARAMS.clear(); M.PARAMS.update(copy.deepcopy(BASE)); M._cop_cache.clear()
    if room == "living":
        M.PARAMS.update(on_hours=tuple(range(9, 22)), Q_solar=400.0, solar_hours=tuple(range(9, 18)), UA=60.0,
                        Q_int_sens=150.0 + 70.0 * people, Q_int_lat=45.0 * people)
    else:
        M.PARAMS.update(Q_int_sens=60.0 + 70.0 * people, Q_int_lat=45.0 * people)
    M.PARAMS["P_aux"] = M.size_exchangers()["P_aux_W"]
    if M.DESICCANT == "CaCl2": M.PARAMS["xi_cap"] = 0.35   # food-grade default, 35 wt% guard
index = {}
for f in sorted(glob.glob(os.path.join(HERE, "..", "weather", "*.epw"))):
    city = os.path.basename(f).split("_")[2].split(".")[0].split("-")[0].replace("New", "Delhi")
    for room in ("bedroom", "living"):
        for people in (1, 2, 3, 4):
            setp(room, people); p = M.PARAMS
            rows = []
            for mo, d, hr, DB, DP in M.read_epw(f):
                if hr not in p["on_hours"] or not (DB >= p["on_if_DB"] or DP >= p["on_if_DP"]):
                    continue
                Tc = DB + p["dT_cond"]
                a = M.baseline_as_sold(DB, DP, Tc, hr)
                rh0 = p["RH_room"]; p["RH_room"] = a["RH"]
                Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr); same = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc)
                p["RH_room"] = rh0
                Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr); dry = M.coldsip(Qs, Ql, Wr, Wo, DB, Tc)
                rows.append([mo, d, hr, round(DB, 1), round(DP, 1), round(a["RH"] * 100, 1),
                             round(a["P"] * 1000), round(same["P"] * 1000), round(dry["P"] * 1000),
                             round(dry["mw"] * 3600, 3)])
            name = f"{city}_{room}_{people}.json"
            json.dump({"city": city, "room": room, "people": people, "fields":
                       ["month", "day", "hour", "DB", "DP", "RH_normal", "W_normal", "W_same", "W_dry", "litres"],
                       "rows": rows}, open(os.path.join(OUT, name), "w"), separators=(",", ":"))
            index[name] = len(rows)
json.dump(index, open(os.path.join(OUT, "index.json"), "w"), indent=0)
print(len(index), "files")
