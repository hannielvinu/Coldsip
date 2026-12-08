"""Human-scale numbers: share of AC night hours a normal AC leaves the bedroom above 60% RH
(EPA: keep indoor RH below 60%, ideally 30-50%, to prevent mould), and litres of water per night."""
import glob, json, os
import coldsip_model as M
HERE = os.path.dirname(os.path.abspath(__file__))
M.PARAMS["P_aux"] = M.size_exchangers()["P_aux_W"]
out = {}
for f in sorted(glob.glob(os.path.join(HERE, "..", "weather", "*.epw"))):
    rh, w, n = [], 0.0, 0
    for mo, d, hr, DB, DP in M.read_epw(f):
        if hr in M.PARAMS["on_hours"] and (DB >= 26 or DP >= 20):
            rh.append(M.baseline_as_sold(DB, DP, DB + M.PARAMS["dT_cond"], hr)["RH"])
            Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr); w += Ql / M.HFG * 3600; n += 1
    city = os.path.basename(f).split("_")[2].split(".")[0].split("-")[0].replace("New", "Delhi")
    out[city] = dict(pct_hours_above_60RH_normal_AC=round(100 * sum(r > 0.6 for r in rh) / n, 1),
                     litres_per_night=round(w / n * 8, 1))
json.dump(out, open(os.path.join(HERE, "results", "human_metrics.json"), "w"), indent=1)
print(json.dumps(out))
