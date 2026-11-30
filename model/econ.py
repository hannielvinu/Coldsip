"""Economics and carbon from model results. Cost lines are engineering estimates (labelled in the report)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results", "report_numbers.json")))
S = {c["city"]: c for c in json.load(open(os.path.join(HERE, "results", "summary.json")))["cities"]}
TARIFF, EF = 8.0, 0.727          # Rs/kWh (assumed), kg CO2/kWh (CEA CO2 Baseline Database v20, FY2023-24)
BOM = {  # Rs per unit at volume, engineering estimates
    "Microporous PP/PTFE membrane, 6.1 m2": 1500, "Injection-moulded PP plates and frames (2 cores)": 1000,
    "LiCl solution, ~1.2 L at 23 wt% (+ buffer)": 400, "2 micro diaphragm pumps": 1000,
    "Refrigerant cold plate (absorber) + hot-gas plate (re-dryer)": 1200, "Polymer solution-to-solution heat exchanger": 300,
    "Level/conductivity leak sensor, RH sensor, controller board": 500, "Tank, tubing, leak tray, fittings": 400,
    "Assembly and test": 500}
kit = sum(BOM.values()); install = 1000; factory = 4500
rows = []
for name, case, base_key, cold_key in [
    ("Mumbai bedroom, nights, same room state", S["Mumbai"], "E_as_sold_kWh", "E_coldsip_same_state_kWh"),
    ("Mumbai bedroom, nights, equal comfort 26 C/50%", S["Mumbai"], "E_base_kWh", "E_coldsip_kWh"),
    ("Mumbai living room, days, same room state", R["day_scenario"]["Mumbai"], "E_as_sold_kWh", "E_coldsip_same_state_kWh"),
    ("Chennai living room, days, same room state", R["day_scenario"]["Chennai"], "E_as_sold_kWh", "E_coldsip_same_state_kWh")]:
    kwh = case[base_key] - case[cold_key]
    rs = kwh * TARIFF
    rows.append(dict(case=name, kWh_saved=round(kwh), rs_per_year=round(rs), kg_co2=round(kwh * EF),
                     payback_retrofit_y=round((kit + install) / rs, 1), payback_factory_y=round(factory / rs, 1)))
out = dict(tariff=TARIFF, ef=EF, bom=BOM, kit_cost=kit, install=install, factory_incremental=factory, cases=rows)
json.dump(out, open(os.path.join(HERE, "results", "econ.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
