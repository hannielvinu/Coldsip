"""Coldsip CAD: parametric models of the indoor absorber module and the outdoor re-dryer module.
Dimensions come from the sizing in model/coldsip_model.py (size_exchangers) and the report (section 3.3).
Outputs (design/out/): STEP assemblies, STL per part, SVG drawing views (isometric, exploded, front, top), parts.json.
Run: python3 design/build_cad.py"""
import json, os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
SIZ = json.load(open(os.path.join(HERE, "..", "model", "results", "report_numbers.json")))["sizing"]
parts = []

def box(l, w, h, at=(0, 0, 0)): return cq.Workplane("XY").box(l, w, h, centered=(True, True, False)).translate(at)

def plate_stack(n, pitch, axis, plate_a, plate_b, thick=0.6):
    """n membrane plates (polymer frame + membrane) stacked along `axis` at `pitch`; each plate is plate_a x plate_b."""
    s = None
    for i in range(n):
        off = -(n - 1) * pitch / 2 + i * pitch
        if axis == "y": p = cq.Workplane("XY").box(plate_a, thick, plate_b).translate((0, off, 0))
        else: p = cq.Workplane("XY").box(thick, plate_a, plate_b).translate((off, 0, 0))
        s = p if s is None else s.union(p)
    return s

def module(name, outer, core, n_ch, axis, plate_label, plate_box, pump_at, extra, slots_on):
    """outer = housing (x, y, z) mm. core = (stack length, plate height, flow length) from the sizing.
    axis = stacking direction. Plates are sized exactly as the sizing: height x flow length."""
    L, W, H = outer; t = 2.5
    shell = box(L, W, H).cut(box(L - 2 * t, W - 2 * t, H - 2 * t, (0, 0, t)))   # closed moulded shell
    for k in range(9):  # air openings: top grille (absorber) or front grille (re-dryer)
        if slots_on == "top": shell = shell.cut(box(core[1] * 0.95, 8, t + 2, (0, -core[0] / 2 + k * core[0] / 8, H - t - 1)))
        else: shell = shell.cut(cq.Workplane("XY").box(core[0] * 0.95 / 9 * 0.7, t + 4, core[1] * 0.9).translate((-core[0] / 2 + (k + 0.5) * core[0] / 9, -W / 2, H / 2)))
    stack_len, ph, flow = core
    if axis == "y":   # absorber: plates 300 long (x) x 96 flow (z), stacked along y; air flows down (z)
        cz = H - t - flow / 2 - 4
        stack = plate_stack(n_ch, stack_len / n_ch, "y", ph, flow).translate((0, 0, cz))
        frame = cq.Workplane("XY").box(ph + 8, stack_len + 8, flow + 4).cut(cq.Workplane("XY").box(ph, stack_len, flow + 6)).translate((0, 0, cz))
    else:             # re-dryer: plates 300 tall (z) x 106 flow (y), stacked along x; air flows front to back (y)
        cz = 40 + ph / 2                      # 35 mm service bay below the core for tank, pump and heat exchanger
        stack = plate_stack(n_ch, stack_len / n_ch, "x", flow, ph).translate((0, 0, cz))
        frame = cq.Workplane("XY").box(stack_len + 8, flow + 4, ph + 8).cut(cq.Workplane("XY").box(stack_len, flow + 6, ph)).translate((0, 0, cz))
    plate = box(*plate_box[0], plate_box[1])
    tray = box(L - 2 * t - 4, W - 2 * t - 4, 4, (0, 0, t))
    pump = box(46, 34, 22, pump_at)                                         # diaphragm micro-pump, 22 mm tall
    fit1 = cq.Workplane("YZ").circle(4.8).extrude(18).translate((L / 2 - 2, -W / 4, t + 12))
    fit2 = cq.Workplane("YZ").circle(4.8).extrude(18).translate((L / 2 - 2, W / 4, t + 12))
    comps = [("housing (PP, moulded)", shell, "#cfd6df"), ("membrane plate stack (%d channels)" % n_ch, stack, "#6fb3ff"),
             ("core frame (PP)", frame, "#8aa0b8"), (plate_label, plate, "#c9a227" if "hot" in plate_label else "#257de0"),
             ("drip tray + leak sensor", tray, "#9aa1ac"), ("diaphragm pump 3 W", pump, "#6a4ce2"),
             ("refrigerant fitting A", fit1, "#b87333"), ("refrigerant fitting B", fit2, "#b87333")] + extra
    asm = cq.Assembly(name=name)
    for label, shape, color in comps:
        asm.add(shape, name=label.replace(" ", "_").replace("(", "").replace(")", "").replace(",", ""), color=cq.Color(color))
        bb = shape.val().BoundingBox()
        parts.append(dict(module=name, part=label, size_mm=[round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)],
                          volume_cm3=round(shape.val().Volume() / 1000, 1)))
        cq.exporters.export(shape, os.path.join(OUT, f"{name}_{label.split(' (')[0].replace(' ', '_').replace('+', 'and')}.stl"))
    asm.save(os.path.join(OUT, f"{name}.step"))
    return comps

ab = SIZ["absorber"]; rg = SIZ["regenerator"]
a_core = (ab["core_WxHxD_mm"][0], ab["core_WxHxD_mm"][1], ab["core_WxHxD_mm"][2])   # 180 stack, 300 plate, 96 flow
r_core = (rg["core_WxHxD_mm"][0], rg["core_WxHxD_mm"][1], rg["core_WxHxD_mm"][2])   # 270 stack, 300 plate, 106 flow
absorber = module("coldsip_absorber_indoor", (340, 220, 140), a_core, ab["n_channels"], "y",
                  "cold plate (Al, R32 two-phase)", ((310, 190, 5), (0, 0, 30)), (135, 80, 7),
                  [("solution ports (2 x 6 mm)", cq.Workplane("XZ").circle(3).extrude(-14).translate((140, -110, 40)).union(cq.Workplane("XZ").circle(3).extrude(-14).translate((155, -110, 40))), "#6a4ce2")], "top")
regen = module("coldsip_redryer_outdoor", (310, 150, 360), r_core, rg["n_channels"], "x",
               "hot-gas plate (Al, capped 40 C)", ((280, 5, 300), (0, 62, 40)), (110, 40, 7),
               [("sealed tank 0.5 L (flat)", box(180, 110, 25, (-40, 0, 7)), "#d9e3ee"),
                ("solution heat exchanger", box(80, 30, 28, (110, -35, 7)), "#a78bfa")], "front")

def views(comps, name):
    shapes = [c[1].val() for c in comps]
    comp = cq.Compound.makeCompound(shapes)
    opts = dict(width=900, height=620, marginLeft=20, marginTop=20, showAxes=False, strokeWidth=0.7, strokeColor=(30, 45, 70), hiddenColor=(180, 190, 205), showHidden=False)
    cq.exporters.export(cq.Workplane().add(comp), os.path.join(OUT, f"{name}_iso.svg"), opt={**opts, "projectionDir": (1.0, -1.25, 0.9)})
    cq.exporters.export(cq.Workplane().add(comp), os.path.join(OUT, f"{name}_front.svg"), opt={**opts, "projectionDir": (0, -1, 0)})
    cq.exporters.export(cq.Workplane().add(comp), os.path.join(OUT, f"{name}_top.svg"), opt={**opts, "projectionDir": (0, 0, 1)})
    # exploded: lift each part by its index
    ex = [s.translate(cq.Vector(0, 0, 55 * i)) for i, s in enumerate(shapes)]
    cq.exporters.export(cq.Workplane().add(cq.Compound.makeCompound(ex)), os.path.join(OUT, f"{name}_exploded.svg"), opt={**opts, "projectionDir": (1.0, -1.25, 0.9)})

views(absorber, "coldsip_absorber_indoor"); views(regen, "coldsip_redryer_outdoor")
# interference check: every pair of internal parts must not overlap (housing excluded: parts sit inside it)
clashes = []
for comps, nm in ((absorber, "absorber"), (regen, "re-dryer")):
    inner = [(l, sh.val()) for l, sh, c in comps if not l.startswith("housing")]
    for i in range(len(inner)):
        for j in range(i + 1, len(inner)):
            v = inner[i][1].intersect(inner[j][1]).Volume()
            if v > 1.0: clashes.append(f"{nm}: {inner[i][0]} x {inner[j][0]} ({v / 1000:.1f} cm3)")
json.dump(clashes, open(os.path.join(OUT, "interference.json"), "w"), indent=1)
print("interference:", clashes or "none")
json.dump(parts, open(os.path.join(OUT, "parts.json"), "w"), indent=1)
print(len(parts), "parts;", sorted(os.listdir(OUT)))

# ---------------------------------------------------------------- shaded renders (matplotlib, from the CAD tessellation)
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
LIGHT = np.array([0.4, -0.5, 0.8]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
def tris(shape, tol=0.6):
    v, t = shape.val().tessellate(tol); V = np.array([[p.x, p.y, p.z] for p in v]); return V[np.array(t)]
def shade(hexc, T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
    k = 0.55 + 0.45 * np.abs(n @ LIGHT); c = np.array(matplotlib.colors.to_rgb(hexc))
    return np.clip(c[None, :] * k[:, None], 0, 1)
ORDER = {"drip": 0, "diaphragm": 1, "sealed": 1, "solution heat": 1, "cold plate": 2, "hot-gas": 2, "core frame": 3, "membrane": 3, "refrigerant": 4, "solution ports": 4, "housing": 5}
def render(comps, name, exploded):
    fig = plt.figure(figsize=(5.2, 4.2)); ax = fig.add_subplot(111, projection="3d"); allv = []
    for label, sh, col in comps:
        T = tris(sh); lvl = next((v for k, v in ORDER.items() if label.startswith(k)), 3)
        if exploded: T = T + np.array([0, 0, 70 * lvl])
        alpha = 0.18 if (label.startswith("housing") and not exploded) else 1.0
        pc = Poly3DCollection(T, facecolors=shade(col, T), edgecolors="none", alpha=alpha); ax.add_collection3d(pc); allv.append(T.reshape(-1, 3))
    A = np.vstack(allv); mn, mx = A.min(0), A.max(0); c = (mn + mx) / 2; r = (mx - mn).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.view_init(elev=24, azim=-58); ax.set_axis_off(); ax.set_box_aspect((1, 1, 1))
    fig.savefig(os.path.join(OUT, f"{name}_{'exploded' if exploded else 'assembled'}.png"), dpi=220, bbox_inches="tight", pad_inches=0, transparent=True); plt.close(fig)
for comps, nm in ((absorber, "coldsip_absorber_indoor"), (regen, "coldsip_redryer_outdoor")):
    render(comps, nm, False); render(comps, nm, True)
print("renders done")
