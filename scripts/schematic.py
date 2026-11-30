"""Generates the system schematic (report section 3) as inline SVG and writes it into the report HTML
between the markers <!--SCHEMATIC-START--> and <!--SCHEMATIC-END-->."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(HERE, "..", "report", "coldsip_report.html")
HOT, COLD, SOL, AIR, INK, INK2, MUTED = "#f47230", "#257de0", "#6a4ce2", "#8a93a3", "#0b2545", "#4a5263", "#6b7383"
out = []
A = out.append

def pipe(pts, color, w=2.4, arrow=True, dash=None):
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    A(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w+4}" stroke-linejoin="round"/>')
    m = {HOT: "aH", COLD: "aC", SOL: "aS", AIR: "aA"}[color]
    da = f' stroke-dasharray="{dash}"' if dash else ""
    A(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round"{da}'
      + (f' marker-end="url(#{m})"' if arrow else "") + "/>")

def text(x, y, s, size=9, color=INK2, anchor="start", weight=400, fam="Inter"):
    A(f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>')

def box(x, y, w, h, stroke, fill="#fff", rx=5, sw=1.3, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>')

A('<svg viewBox="0 0 760 500" style="width:100%;margin-top:1mm" font-family="Inter" role="img" aria-label="Coldsip process flow schematic">')
A('<defs>')
for mid, col in (("aH", HOT), ("aC", COLD), ("aS", SOL), ("aA", AIR)):
    A(f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{col}"/></marker>')
A('<pattern id="mem" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#f4f9ff"/><line x1="0" y1="0" x2="0" y2="6" stroke="#b9d7f8" stroke-width="2"/></pattern>')
A('<pattern id="memw" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#fff8f3"/><line x1="0" y1="0" x2="0" y2="6" stroke="#ffcfb3" stroke-width="2"/></pattern>')
A('</defs>')
# zones
box(6, 22, 360, 474, "none", "#f3f7fc", rx=10, sw=0)
box(394, 22, 360, 474, "none", "#fff5ef", rx=10, sw=0)
A('<rect x="370" y="22" width="20" height="474" fill="#e6e9ef"/>')
A('<text x="380" y="260" transform="rotate(-90 380 260)" text-anchor="middle" font-size="8.5" fill="#6b7383" font-family="Inter">WALL · existing pipe sleeve carries all 4 lines</text>')
text(18, 40, "INDOOR · bedroom held at 26 °C / 50% RH", 11.5, INK, weight=600, fam="Poppins")
text(406, 40, "OUTDOOR · 28 °C, dew point 25 °C", 11.5, INK, weight=600, fam="Poppins")

# ---------------- indoor unit
box(48, 86, 298, 212, "#c9ced6", "#fff", rx=9)
text(58, 290, "Existing indoor unit + Coldsip intake module", 8.5, MUTED)
box(62, 110, 118, 80, COLD, "url(#mem)", sw=1.6)
text(121, 140, "ABSORBER", 11, "#1f5fae", "middle", 600, "Poppins")
text(121, 155, "membrane core 2.3 m²", 8.5, "#1f5fae", "middle")
text(121, 168, "LiCl 23 % at 17 °C", 8.5, "#1f5fae", "middle")
A(f'<rect x="62" y="192" width="118" height="13" rx="3" fill="{COLD}"/>')
text(121, 201.5, "cold plate · R32 at 14 °C", 8, "#fff", "middle", 600)
box(210, 110, 122, 95, COLD, "#eaf3fd", sw=1.2)
for i in range(9):
    x = 220 + i * 13
    A(f'<line x1="{x}" y1="118" x2="{x}" y2="197" stroke="#b9d7f8" stroke-width="1"/>')
A('<rect x="222" y="140" width="98" height="34" rx="4" fill="#eaf3fd"/>')
text(271, 154, "DRY COIL", 10.5, "#1f5fae", "middle", 600, "Poppins")
text(271, 167, "evaporator 14 °C, no drip", 8.2, "#1f5fae", "middle")
A('<circle cx="271" cy="240" r="15" fill="#fff" stroke="#8a93a3"/>')
A('<path d="M271 240 l10 -4 M271 240 l-4 -10 M271 240 l-6 8 M271 240 l8 7" stroke="#8a93a3" stroke-width="2"/>')
# indoor air
pipe([(121, 58), (121, 106)], AIR, 2.4)
text(129, 66, "① room air 26 °C · 10.5 g/kg", 8.8)
pipe([(271, 58), (271, 106)], AIR, 2.4)
text(279, 66, "bypass air", 8.8)
pipe([(182, 150), (206, 150)], AIR, 2.4)
text(184, 142, "②", 9)
text(150, 222, "② dried air: 8.4 g/kg", 8.8)
pipe([(287, 240), (340, 240)], AIR, 2.4)
text(292, 232, "③ supply air", 8.8)

# ---------------- outdoor unit
box(410, 86, 334, 270, "#c9ced6", "#fff", rx=9)
text(420, 102, "Existing outdoor unit", 8.5, MUTED)
box(520, 104, 110, 76, HOT, "url(#memw)", sw=1.6)
text(575, 133, "RE-DRYER", 11, "#b4521f", "middle", 600, "Poppins")
text(575, 148, "membrane core 3.8 m²", 8.5, "#b4521f", "middle")
text(575, 161, "solution at 36 °C", 8.5, "#b4521f", "middle")
A(f'<rect x="520" y="182" width="110" height="13" rx="3" fill="{HOT}"/>')
text(575, 191.5, "hot-gas plate ≤ 40 °C", 8, "#fff", "middle", 600)
box(660, 104, 50, 186, HOT, "#fff5ef", rx=4, sw=1.2)
A('<text x="685" y="197" text-anchor="middle" transform="rotate(-90 685 197)" font-family="Inter" font-size="9" font-weight="600" fill="#b4521f">CONDENSER 40 °C</text>')
A(f'<circle cx="474" cy="240" r="27" fill="#fff" stroke="{INK}" stroke-width="1.4"/>')
text(474, 238, "compressor", 8.5, INK, "middle", 600)
text(474, 250, "COP 6.6", 8, INK, "middle")
box(560, 320, 40, 24, "#8a93a3", "#fff", rx=4)
text(580, 336, "EXV", 8, MUTED, "middle")
box(446, 126, 58, 28, SOL, "#fff", rx=4)
text(475, 144, "pump P2", 8.5, SOL, "middle", 600)
# outdoor air
pipe([(545, 50), (545, 100)], AIR, 2.4)
text(466, 52, "⑥ outdoor air", 8.8)
text(478, 64, "20.1 g/kg", 8.8)
pipe([(632, 142), (656, 142)], AIR, 2.4)
pipe([(685, 100), (685, 70)], AIR, 2.4)
text(678, 82, "⑦ exhaust", 8.8, anchor="end")
text(678, 94, "21.4 g/kg", 8.8, anchor="end")

# ---------------- refrigerant
pipe([(501, 240), (510, 240), (510, 188), (516, 188)], HOT, 2.6)
text(424, 206, "⑧ hot gas", 8.8, "#b4521f")
pipe([(632, 188), (656, 188)], HOT, 2.6)
pipe([(688, 292), (688, 332), (604, 332)], HOT, 2.2)
pipe([(558, 332), (40, 332), (40, 198), (58, 198)], COLD, 2.2)
text(96, 326, "⑨ two-phase R32 at 14 °C (existing thin pipe)", 8.8, "#1f5fae")
pipe([(182, 198), (206, 198)], COLD, 2.2)
pipe([(334, 150), (356, 150), (356, 240), (443, 240)], COLD, 2.2)
text(397, 256, "suction", 8.5, "#1f5fae")

# ---------------- desiccant loop
pipe([(60, 168), (28, 168), (28, 412), (58, 412)], SOL, 2)
box(60, 399, 66, 26, SOL, "#fff", rx=4)
text(93, 416, "pump P1", 8.5, SOL, "middle", 600)
pipe([(126, 412), (742, 412), (742, 60), (610, 60), (610, 100)], SOL, 2)
text(140, 405, "④ weak LiCl 21.6 % to re-dryer", 8.8, SOL)
pipe([(518, 140), (506, 140)], SOL, 2)
pipe([(446, 140), (436, 140), (436, 438), (16, 438), (16, 122), (58, 122)], SOL, 2)
text(140, 452, "⑤ strong LiCl 23.1 % back to absorber · 1.84 g/s", 8.8, SOL)
box(404, 400, 64, 50, SOL, "#fff", rx=4)
text(436, 422, "solution", 8, SOL, "middle", 600)
text(436, 433, "HX ε 0.8", 8, SOL, "middle")
box(36, 464, 300, 22, "#c9ced6", "#fff", rx=4, dash="3 2")
text(186, 479, "leak tray + conductivity sensor → pumps stop, films drain back", 8.2, MUTED, "middle")
# legend (2 x 2)
legend = [(HOT, "refrigerant, hot"), (COLD, "refrigerant, cold"), (SOL, "LiCl solution, sealed"), (AIR, "air")]
for i, (c, lab) in enumerate(legend):
    x, y = 480 + (i % 2) * 130, 462 + (i // 2) * 17
    A(f'<line x1="{x}" y1="{y}" x2="{x+18}" y2="{y}" stroke="{c}" stroke-width="2.4"/>')
    text(x + 23, y + 3, lab, 8.2)
A('</svg>')
svg = "\n".join(out)

html = open(REPORT).read()
if "<!--SCHEMATIC-START-->" not in html:
    html = re.sub(r'<svg viewBox="0 0 760 430".*?</svg>', "<!--SCHEMATIC-START--><!--SCHEMATIC-END-->", html, count=1, flags=re.S)
html = re.sub(r"<!--SCHEMATIC-START-->.*?<!--SCHEMATIC-END-->", lambda m: "<!--SCHEMATIC-START-->\n" + svg + "\n<!--SCHEMATIC-END-->", html, flags=re.S)
open(REPORT, "w").write(html)
print("schematic written")

# ---------------------------------------------------------------- integration drawing (wall section, side view)
out.clear()
A('<svg viewBox="0 0 760 300" style="width:100%" font-family="Inter" role="img" aria-label="Coldsip retrofit integration, side section through the wall">')
A('<defs><pattern id="brick" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="10" height="10" fill="#eceff3"/><line x1="0" y1="0" x2="0" y2="10" stroke="#d3d8e0" stroke-width="3"/></pattern>')
for mid, col in (("bA", AIR), ("bS", SOL)):
    A(f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{col}"/></marker>')
A('</defs>')
text(10, 16, "Side section through the wall (scale ≈ 1:10)", 10.5, INK, weight=600, fam="Poppins")
# room and outside backgrounds
box(4, 24, 382, 272, "none", "#f3f7fc", rx=8, sw=0)
box(422, 24, 334, 272, "none", "#fff5ef", rx=8, sw=0)
A('<rect x="386" y="24" width="36" height="272" fill="url(#brick)"/>')
text(404, 290, "wall", 8, MUTED, "middle")
text(14, 40, "ROOM", 9, MUTED, weight=600)
text(746, 40, "OUTSIDE", 9, MUTED, "end", 600)
# indoor unit side profile (depth 230 mm, height 310 mm at 0.4 px/mm)
A('<path d="M386 96 L386 220 L300 220 Q292 220 292 210 L292 106 Q292 96 302 96 Z" fill="#fff" stroke="#8a93a3" stroke-width="1.4"/>')
text(339, 166, "indoor", 8.5, MUTED, "middle"); text(339, 177, "unit", 8.5, MUTED, "middle")
A(f'<rect x="300" y="196" width="78" height="8" rx="2" fill="#dbe8f8"/>')
# absorber module on top intake (depth 220, height 140)
box(298, 40, 88, 56, COLD, "url(#mem)", rx=5, sw=1.6)
text(342, 64, "absorber", 8.5, "#1f5fae", "middle", 600); text(342, 76, "module", 8.5, "#1f5fae", "middle", 600)
pipe([(342, 22), (342, 38)], AIR, 2.2)
A('<path d="M296 208 C 270 208 270 250 296 250" fill="none" stroke="#8a93a3" stroke-width="2.2" marker-end="url(#bA)"/>')
text(214, 246, "③ supply air", 8.5)
# callouts indoor
callouts_in = [(298, 52, "340 × 220 × 140 mm, ~3 kg wet; clips onto the top grille"),
               (298, 86, "cold plate joined to the thin pipe by 2 flare nuts (no brazing)"),
               (292, 150, "existing filter stays first: dust never reaches the membrane"),
               (292, 200, "drip tray + leak sensor under the module")]
for i, (x, y, s) in enumerate(callouts_in):
    ty = 60 + i * 36
    A(f'<path d="M{x} {y} L 268 {ty-3} L 262 {ty-3}" fill="none" stroke="#9aa1ac" stroke-width="0.8"/>')
    words, line, lines = s.split(), "", []
    for w in words:
        if len(line + " " + w) > 34: lines.append(line); line = w
        else: line = (line + " " + w).strip()
    lines.append(line)
    for k, l in enumerate(lines):
        text(258, ty + k * 11, l, 8.2, INK2, "end")
# pipes through sleeve
ys = [(204, COLD, "thin pipe"), (210, COLD, "thick pipe"), (216, SOL, "2 × 6 mm"), (222, SOL, "")]
for y, c, lab in ys:
    A(f'<line x1="378" y1="{y}" x2="470" y2="{y}" stroke="#fff" stroke-width="5"/>')
    A(f'<line x1="378" y1="{y}" x2="470" y2="{y}" stroke="{c}" stroke-width="2.2"/>')
text(404, 240, "existing", 7.5, MUTED, "middle"); text(404, 249, "sleeve", 7.5, MUTED, "middle")
# outdoor unit side profile (depth 300 mm, height 550 mm at 0.4 px/mm)
box(470, 66, 120, 210, "#8a93a3", "#fff", rx=6, sw=1.4)
A('<rect x="480" y="80" width="10" height="182" fill="#fde9e1"/>')
text(530, 150, "outdoor", 8.5, MUTED, "middle"); text(530, 161, "unit", 8.5, MUTED, "middle")
A('<circle cx="545" cy="200" r="22" fill="#fff" stroke="#c9ced6"/><path d="M545 200 l14 -5 M545 200 l-5 -14 M545 200 l-9 10 M545 200 l12 9" stroke="#c9ced6" stroke-width="2.4"/>')
text(545, 236, "fan + compressor", 7.5, MUTED, "middle")
A('<line x1="470" y1="282" x2="600" y2="282" stroke="#8a93a3" stroke-width="3"/><line x1="470" y1="282" x2="422" y2="260" stroke="#8a93a3" stroke-width="2"/>')
# re-dryer module on fan outlet face (depth 150, height 340)
box(590, 108, 60, 136, HOT, "url(#memw)", rx=5, sw=1.6)
text(620, 170, "re-", 8.5, "#b4521f", "middle", 600); text(620, 181, "dryer", 8.5, "#b4521f", "middle", 600)
pipe([(652, 176), (690, 176)], AIR, 2.2)
text(696, 172, "⑦ moist", 8.5); text(696, 183, "exhaust", 8.5)
A('<path d="M468 120 L 430 120" fill="none" stroke="#fff" stroke-width="0"/>')
pipe([(440, 150), (468, 150)], AIR, 2.2)
text(432, 140, "⑥", 8.5)
callouts_out = [(620, 108, 72, "310 × 340 × 150 mm, ~4.5 kg wet"),
                (650, 220, 214, "pump P2, 0.5 L sealed tank, solution HX"),
                (600, 130, 102, "hot-gas plate: 2 brazed joints (service centre)")]
for x, y, ty, s in callouts_out:
    A(f'<path d="M{x} {y} L 664 {ty-3} L 672 {ty-3}" fill="none" stroke="#9aa1ac" stroke-width="0.8"/>')
    text(676, ty, s if len(s) < 20 else s[:s.rfind(" ", 0, 20)], 8.2, INK2)
    if len(s) >= 20:
        rest = s[s.rfind(" ", 0, 20) + 1:]
        k = 1
        while rest:
            cut = rest if len(rest) < 20 else rest[:rest.rfind(" ", 0, 20)]
            text(676, ty + k * 11, cut, 8.2, INK2); rest = rest[len(cut):].strip(); k += 1
A('</svg>')
svg2 = "\n".join(out)
html = open(REPORT).read()
if "<!--INTEGRATION-START-->" not in html:
    html = re.sub(r'<svg viewBox="0 0 760 250".*?</svg>', "<!--INTEGRATION-START--><!--INTEGRATION-END-->", html, count=1, flags=re.S)
html = re.sub(r"<!--INTEGRATION-START-->.*?<!--INTEGRATION-END-->", lambda m: "<!--INTEGRATION-START-->\n" + svg2 + "\n<!--INTEGRATION-END-->", html, flags=re.S)
open(REPORT, "w").write(html)
print("integration drawing written")
