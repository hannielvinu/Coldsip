"""LiCl vs food-grade CaCl2 (capped at 35 wt% for crystallisation margin): same model, all 5 cities.
Run: python3 desiccant_compare.py   -> results/desiccant_compare.json"""
import glob, json, os, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
out = {}
for name, cap in (("LiCl", None), ("CaCl2", 0.35)):
    os.environ["COLDSIP_DESICCANT"] = name
    import coldsip_model as M; M = importlib.reload(M)
    M.PARAMS["xi_cap"] = cap
    out[name] = {}
    for f in sorted(glob.glob(os.path.join(HERE, "..", "weather", "*.epw"))):
        r = M.run_city(f)
        out[name][r["city"]] = {k: r[k] for k in ("regen_feasible_pct_cold", "saving_same_state_pct", "saving_pct", "xi_range", "Te_coldsip_median")}
    out[name]["_saturation_xi_25C"] = round(M.XI_SAT, 3)
json.dump(out, open(os.path.join(HERE, "results", "desiccant_compare.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
