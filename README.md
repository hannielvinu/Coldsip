# Coldsip

**Cold to catch, warm to release.** A membrane liquid-desiccant add-on for standard split ACs. The salt solution is chilled on the AC's own refrigerant so it can soak up room moisture, then re-dried at **≤ 40 °C** on the condenser's reject heat.

Entry for **The Future-Cool Challenge** (Techfest IIT Bombay × Voltas), pathway 2: low-temperature liquid-desiccant dehumidification.

**Round 1 proposal (10 pages):** [`report/Coldsip_Round1_Proposal.pdf`](report/Coldsip_Round1_Proposal.pdf)

## The insight
Heating outdoor air on the condenser lowers its *relative* humidity but not its *water-vapour pressure*. A desiccant warm enough to sit at room temperature must be strong, and a strong desiccant cannot give its water back to humid Indian air at ≤ 40 °C. Chill the absorber to 13–18 °C and a weak, safe solution dries the room, and that weak solution re-dries easily at ≤ 40 °C.

## Results (hourly model, TMYx 2011–2025 weather, night bedroom)
| | Mumbai | Chennai | Kolkata | Delhi | Ahmedabad |
|---|---|---|---|---|---|
| ≤ 40 °C re-drying feasible, usual warm (27 °C) absorber | 2.0% | 1.6% | 0.3% | 10.7% | 24.2% |
| ≤ 40 °C re-drying feasible, **Coldsip** | **100%** | **100%** | **100%** | **100%** | **100%** |
| Electricity saving, same room state as a normal AC | 27.6% | 26.8% | 26.6% | 27.7% | 29.0% |
| Electricity saving, equal comfort (26 °C / 50% RH) | 45.0% | 45.4% | 43.4% | 39.8% | 38.5% |

Auxiliary power 13 W, no heater, LiCl kept at 20–29 wt% (saturation 44.9%). Validation: 9/9 checks in [`model/results/test_output.txt`](model/results/test_output.txt).

## Reproduce every number
```
pip install -r requirements.txt
bash scripts/fetch_weather.sh                  # 5 TMYx files into ./weather
cd model
python3 coldsip_model.py ../weather            # results/summary.json
python3 analysis.py ../weather                 # worked example, sweeps, daytime case
python3 extra_hours.py                         # two stress hours
python3 econ.py                                # cost, payback, CO2
python3 test_model.py ../weather               # 9 checks, all must PASS
python3 figures.py ../weather                  # report/fig/*.svg
cd .. && python3 scripts/schematic.py && node scripts/build_pdf.js   # report PDF (needs Playwright)
```

## Data sources
- LiCl osmotic coefficients: Hamer & Wu, J. Phys. Chem. Ref. Data 1 (1972), Table 9 (`model/data/`)
- Refrigerant properties: CoolProp (R32)
- Weather: climate.onebuilding.org TMYx 2011–2025 (Mumbai, Chennai, Kolkata, New Delhi, Ahmedabad)

## Limits
LiCl activity uses 25 °C data; membrane effectiveness is a design value (swept 0.50–0.80); costs are estimates; no hardware test yet. See section 10 of the report.

## Tools
Simulation code and text editing were assisted by an AI coding assistant; every result is checked by `model/test_model.py`.

Fonts: Poppins and Inter (SIL Open Font License, see `report/fonts/`). Code: MIT licence.
