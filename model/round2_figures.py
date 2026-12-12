"""Round 2 figure: performance map (absorber temperature chosen per outdoor condition, all feasible)."""
import glob, json, os
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib import font_manager as fm
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "report", "fig")
for f in glob.glob(os.path.join(HERE, "..", "report", "fonts", "*.ttf")): fm.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Inter", "font.size": 8.5, "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False})
m = json.load(open(os.path.join(HERE, "results", "round2_metrics.json")))["map"]
DB, DP = m["DB"], m["DP"]; A = np.full((len(DP), len(DB)), np.nan); MG = np.full_like(A, np.nan)
for i, r in enumerate(m["cells"]):
    for j, c in enumerate(r):
        if c: A[i, j] = c["T_abs"]; MG[i, j] = 100 * (c["cap_kgh"] / c["kgh"] - 1) if c["kgh"] > 0 else np.nan
fig, ax = plt.subplots(figsize=(4.4, 3.0))
cm = matplotlib.colormaps["Blues_r"].copy(); cm.set_bad("#f1f3f6")
im = ax.imshow(A, origin="lower", cmap=cm, vmin=10, vmax=24, aspect="auto")
for i in range(len(DP)):
    for j in range(len(DB)):
        if not np.isnan(A[i, j]):
            ax.text(j, i, f"{A[i, j]:.0f}", ha="center", va="center", fontsize=6.8, color="white" if A[i, j] < 17 else "#1d2330")
ax.set_xticks(range(len(DB))); ax.set_xticklabels(DB); ax.set_yticks(range(len(DP))); ax.set_yticklabels(DP)
ax.set_xlabel("Outdoor dry-bulb (°C)"); ax.set_ylabel("Outdoor dew point (°C)")
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02); cb.set_label("Absorber temperature chosen (°C)")
ax.set_title("All 96 outdoor conditions re-dry at ≤ 40 °C (food-grade CaCl₂)", fontsize=9, fontweight="bold", loc="left")
fig.savefig(os.path.join(OUT, "f6_map.svg"), bbox_inches="tight", pad_inches=0.02)
print("ok")
