"""Report figures (SVG). Run: python3 figures.py <epw dir>"""
import glob, json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
import coldsip_model as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "report", "fig"); os.makedirs(OUT, exist_ok=True)
FONTS = os.path.join(HERE, "..", "report", "fonts")
for f in glob.glob(os.path.join(FONTS, "*.ttf")): fm.fontManager.addfont(f)
plt.rcParams.update({
    "font.family": "Inter", "font.size": 8.5, "axes.titlesize": 9.5, "axes.titleweight": "bold",
    "axes.edgecolor": "#c9ced6", "axes.linewidth": 0.8, "axes.labelcolor": "#3b4250",
    "xtick.color": "#5b6270", "ytick.color": "#5b6270", "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.grid": True, "grid.color": "#eceff3", "grid.linewidth": 0.7, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none",
    "text.color": "#1d2330", "legend.frameon": False,
})
INK, INK2 = "#1d2330", "#5b6270"
COLD, WARM, GREY, GREY2 = "#257de0", "#f47230", "#9aa1ac", "#c9ced6"
CITY = {"Mumbai": "#257de0", "Chennai": "#f47230", "Kolkata": "#00b894", "Delhi": "#f2a600", "Ahmedabad": "#ee7fac"}
files = {os.path.basename(f).split("_")[2].split(".")[0].split("-")[0].replace("New", "Delhi"): f
         for f in glob.glob(os.path.join(sys.argv[1], "*.epw"))}
num = json.load(open(os.path.join(HERE, "results", "report_numbers.json")))
summ = {c["city"]: c for c in json.load(open(os.path.join(HERE, "results", "summary.json")))["cities"]}

def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".svg"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)

# ---------- F1 signature: feasibility vs absorber temperature
p = M.PARAMS; p["P_aux"] = M.size_exchangers()["P_aux_W"]
temps = np.arange(12, 28.01, 0.5)
fig, ax = plt.subplots(figsize=(4.0, 2.55))
ax.axvspan(26, 28, color="#fdeee6", lw=0); ax.axvspan(13.5, 17, color="#e8f1fc", lw=0)
ax.text(27, 82, "usual design\n(warm absorber)", ha="center", va="center", fontsize=7.2, color="#b4521f")
ax.text(15.25, 40, "Coldsip\nrange", ha="center", va="center", fontsize=7.2, color="#1f5fae", fontweight="bold")
ends = []
for city in ["Mumbai", "Chennai", "Kolkata", "Delhi", "Ahmedabad"]:
    hrs = [(DB, DP, hr) for mo, d, hr, DB, DP in M.read_epw(files[city])
           if hr in p["on_hours"] and (DB >= 26 or DP >= 20)]
    pre = []
    for DB, DP, hr in hrs:
        Qs, Ql, Wr, Wo = M.loads(DB, DP, hr=hr); Treg = min(40, DB + p["dT_cond"] - p["dT_reg_src"])
        pre.append((Ql, Wr, Wo, Treg))
    y = []
    for T in temps:
        ok = 0
        for Ql, Wr, Wo, Treg in pre:
            aw, mw = M.absorber_aw_needed(T, Ql, Wr)
            ok += aw is not None and aw > M.AW_SAT * 1.05 and M.regen_capacity(aw, Treg, Wo) >= mw
        y.append(100 * ok / len(pre))
    ax.plot(temps, y, color=CITY[city], lw=2, solid_capstyle="round")
    ends.append((y[list(temps).index(27.0)], city))
lab_y = [2, 9, 16, 26, 36]
for i, (yv, city) in enumerate(sorted(ends)):
    ax.text(28.2, max(lab_y[i], yv), f"{city} {yv:.0f}%", fontsize=7, color=CITY[city] if city in ("Mumbai",) else INK, va="center")
ax.set_xlim(12, 28); ax.set_ylim(-3, 104)
ax.set_xlabel("Desiccant temperature in the indoor absorber (°C)")
ax.set_ylabel("AC hours where ≤40 °C\nre-drying works (%)")
save(fig, "f1_feasibility")

# ---------- F2 worked hour: why the warm design fails
we = num["worked_example"]
fig, ax = plt.subplots(figsize=(3.3, 2.2))
labels = ["Outdoor air\n(the sink)", "Warm design\nsolution at 36 °C", "Coldsip\nsolution at 36 °C"]
vals = [we["W_out_gkg"], we["warm"]["W_eq_reg_gkg"], we["cold"]["W_eq_reg_gkg"]]
cols = [GREY, WARM, COLD]
bars = ax.bar(range(3), vals, color=cols, width=0.55, zorder=3)
for i, v in enumerate(vals):
    ax.text(i, v + 0.5, f"{v:.1f}", ha="center", fontsize=8, fontweight="bold", color=INK)
ax.axhline(vals[0], color=INK2, lw=0.8, ls=(0, (3, 2)), zorder=4)
ax.set_xticks(range(3)); ax.set_xticklabels(labels, fontsize=7.3)
ax.set_ylabel("Water-vapour pull, g/kg\n(equilibrium humidity ratio)")
ax.set_ylim(0, 27)
ax.text(1, 2.2, "cannot\ndry", ha="center", fontsize=7, color="white", fontweight="bold")
ax.text(2, 2.2, "dries", ha="center", fontsize=7, color="white", fontweight="bold")
save(fig, "f2_worked_hour")

# ---------- F3 energy per season, three ways
cities = ["Mumbai", "Chennai", "Kolkata", "Delhi", "Ahmedabad"]
fig, ax = plt.subplots(figsize=(3.3, 3.3))
x = np.arange(len(cities)); w = 0.26
A = [summ[c]["E_base_kWh"] for c in cities]; B = [summ[c]["E_as_sold_kWh"] for c in cities]
C = [summ[c]["E_coldsip_same_state_kWh"] for c in cities]
ax.bar(x - w - 0.02, A, w, color=GREY2, label="Normal AC forced to 50% RH (over-cools)", zorder=3)
ax.bar(x, B, w, color=GREY, label="Normal AC as sold (humidity drifts to 59–64%)", zorder=3)
ax.bar(x + w + 0.02, C, w, color=COLD, label="Coldsip, same room state as 'as sold'", zorder=3)
for i, c in enumerate(cities):
    ax.text(x[i] + w + 0.02, C[i] + 8, f"−{summ[c]['saving_same_state_pct']:.0f}%", ha="center", fontsize=7, fontweight="bold", color="#1f5fae")
ax.set_xticks(x); ax.set_xticklabels(cities)
ax.set_ylabel("Night-season electricity (kWh)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=1, fontsize=7, handlelength=1.2)
save(fig, "f3_energy")

# ---------- F4 sensitivity tornado (Mumbai, saving at same room state)
sens = num["sensitivity_mumbai"]
names = {"eps_m": "Membrane effectiveness 0.50–0.80", "dh_dil_frac": "Dilution heat 5–30% of h_fg",
         "dT_cond": "Condenser approach 10–15 K", "T_reg_max": "Re-drying cap 35–40 °C",
         "aw_reg_shift": "LiCl activity at 36–40 °C ±5%", "eta_is": "Compressor efficiency 0.60–0.80",
         "m_air_reg": "Re-drying airflow 0.06–0.14 kg/s", "K_air_mem_ratio": "Membrane resistance 0.5–3× air"}
base = sens["eps_m"]["0.65"]["save_same"]
rows = []
for k, d in sens.items():
    v = [x["save_same"] for x in d.values()]; rows.append((max(v) - min(v), names[k], min(v), max(v)))
rows.sort()
fig, ax = plt.subplots(figsize=(3.4, 3.4))
for i, (_, n, lo, hi) in enumerate(rows):
    ax.barh(i, hi - lo, left=lo, color=COLD, height=0.55, zorder=3)
    ax.text(lo - 0.3, i, f"{lo:.0f}", ha="right", va="center", fontsize=7, color=INK2)
    ax.text(hi + 0.3, i, f"{hi:.0f}", ha="left", va="center", fontsize=7, color=INK2)
ax.axvline(base, color=INK, lw=1, zorder=4)
ax.text(base, len(rows) - 0.35, f"base {base:.1f}%", ha="center", fontsize=7, fontweight="bold")
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[1] for r in rows], fontsize=7.2)
ax.set_xlim(15, 35); ax.set_xlabel("Mumbai saving vs normal AC, same room state (%)")
ax.grid(axis="y", visible=False)
save(fig, "f4_tornado")

# ---------- F5 Duhring-type cycle diagram: vapour pressure of LiCl solution vs temperature
fig, ax = plt.subplots(figsize=(3.6, 2.6))
T = np.linspace(10, 42, 100)
for xi in (0.15, 0.20, 0.23, 0.26, 0.30, 0.35, 0.40):
    pv = [M.aw_of_xi(xi) * M.psat(t) for t in T]
    ax.plot(T, pv, color=GREY2 if xi not in (0.23,) else COLD, lw=0.9 if xi != 0.23 else 2, zorder=2)
    ax.text(42.3, pv[-1], f"{xi*100:.0f}%", fontsize=6.5, color=INK2 if xi != 0.23 else "#1f5fae", va="center")
pr = M.pv_of_W(we["W_room_gkg"] / 1000); po = M.pv_of_W(we["W_out_gkg"] / 1000)
ax.axhline(pr, color=INK2, lw=0.8, ls=(0, (3, 2))); ax.text(10.3, pr + 0.12, "room air 26 °C / 50%", fontsize=6.7, color=INK2)
ax.axhline(po, color=WARM, lw=0.8, ls=(0, (3, 2))); ax.text(10.3, po + 0.12, "outdoor air, dew point 25 °C", fontsize=6.7, color="#b4521f")
ta, tr, aw = we["cold"]["T_abs"], we["Treg"], we["cold"]["aw"]
pa, prg = aw * M.psat(ta), aw * M.psat(tr)
ax.plot([ta, tr], [pa, prg], "o", ms=6, color=COLD, mec="white", mew=1.5, zorder=5)
ax.annotate("absorber 17 °C\npulls water in", (ta, pa), (10.6, 0.15), fontsize=6.7, color="#1f5fae")
ax.annotate("re-dryer 36 °C\npushes water out", (tr, prg), (tr - 10.5, prg + 0.55), fontsize=6.7, color="#1f5fae")
aww = we["warm"]["aw_needed"]
ax.plot([27, tr], [aww * M.psat(27), aww * M.psat(tr)], "s", ms=5, color=WARM, mec="white", mew=1.2, zorder=5)
ax.annotate("warm design (■): at 36 °C still\nbelow outdoor air, cannot dry", (tr, aww * M.psat(tr)), (24.5, 0.15), fontsize=6.7, color="#b4521f")
ax.set_xlim(10, 42); ax.set_ylim(0, 6.2)
ax.set_xlabel("Solution temperature (°C)"); ax.set_ylabel("Vapour pressure (kPa)")
save(fig, "f5_cycle")
print("figures written to", OUT)
