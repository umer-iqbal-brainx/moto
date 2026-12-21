# Production Plan: Hub Motor and Controller

Date: 2026-11-15
Status: Internal draft. Volumes, takt times and tooling are planning estimates [A]. No prices or lead times are stated; get quotations.

Target: **1,000 motor wheels and 1,000 controllers per month.** That is about 46 per day over 22 working days, or about 6 per hour on one shift.

## 1. Two build routes

| Step | Prototype route (first 5 to 20 sets) | Production route (1,000 per month) |
|---|---|---|
| Laminations | Laser or wire-EDM cut 35W300, deburred, stacked and glued or welded | Progressive stamping die with interlock or in-die rivet, or laser welding at 4 ID grooves |
| Stator insulation | Nomex 410 liners, PA66-GF30 end caps | Epoxy powder coating (fluidized bed), end caps |
| Winding | Manual on a rotary jig with a turn counter | CNC needle winder, 36 teeth, 9 strands in hand (multi-spindle for 46 per day) |
| Impregnation | Vacuum dip, oven cure | Trickle or VPI line with conveyor oven |
| Magnets | Bought N38UH arcs, bonded by hand in a non-magnetic fixture | Bonding fixture with dispensing robot or semi-automatic dispenser, oven or UV/activator cure |
| Cast wheel | Machined from billet or a single sand casting (rim + barrel) | Low-pressure die casting A356-T6 with steel ring and iron drum liner cast in, then CNC machining |
| Brake cover | Machined billet with pressed-in liner | Gravity or low-pressure casting, liner cast in |
| Axle | Turned and milled from 42CrMo4 bar | CNC turning plus milling, heat treatment by batch |
| Controller PCB | Hand-assembled THT plus reflow of SMT by a local PCB house | Full SMT line (outsourced EMS or in-house), selective solder or wave for THT, conformal coating |
| Controller case | Machined aluminum block | 6063-T5 extrusion cut to length, CNC end machining, anodize |

## 2. Motor process flow (production)

1. Incoming inspection: steel coil (loss certificate), magnets (sample BH curve, coating, dimensions), wire (enamel grade, diameter), castings (X-ray sample, porosity).
2. Stamping, then stack to 46.0 mm at the set pressure, then weld.
3. Powder coat, then hipot the bare stack.
4. Needle winding: 6 paths per stator.
5. Terminate, NTC, hall PCB, then stator test (`test-procedures.md` section 1).
6. Impregnate and cure, then repeat the stator test.
7. Spider: shrink onto the stator (heated), then onto the axle with key, Loctite 648 and the M6 set screw (no press force on bearings).
8. Wheel casting: ring and liner inserts placed in the die, then cast, heat treat (T6), X-ray (sample), machine (bearing bores, rim, drum).
9. Magnet bonding into the ring, cure, polarity and flux check.
10. Bearings into the covers: tool on the outer ring only, P7 + Loctite 641; brake side to the step + circlip, cable side to the measured depth. Then seals.
11. Final assembly on a guided press (magnetic pull is large, never by hand).
12. Leak test (IP67), balance, runout.
13. End-of-line test (`test-procedures.md` section 2), then label with serial number and test data.
14. Tire fit (3.00-17 8 PR), inflation, final balance.

## 3. Controller process flow (production)

1. SMT: solder paste print, then SPI, place, reflow, AOI.
2. THT: DC-link film capacitors, connectors, lugs (selective solder).
3. Bus bars: solder copper bus bars on the B+, B- and phase paths (see layout notes).
4. Flash firmware through Tag-Connect / SWD. Set option bytes (nSWBOOT0 = 0, BOR level 4, read protection level 1).
5. In-circuit / functional test on a bed-of-nails fixture (`test-procedures.md` section 3).
6. Conformal coating (acrylic or silicone, mask the connectors and thermal interface).
7. Mount to the case with a gap pad, torque the FET clamp bars, close.
8. End-of-line power test on a load dyno or reference motor (`test-procedures.md` section 4).
9. Burn-in: 2 h at 50 C ambient at cruise current (sample 100 % for the first 3 months, then 10 %).

## 4. Tooling list

| Tool | Purpose | Notes |
|---|---|---|
| Progressive die, stator lamination | 36-slot lamination from coil | Design from `motor/cad/out/stator_lamination.dxf` |
| Stacking and welding fixture | 46 mm stack, 4 weld lines | |
| Needle winding machine plus tooling | 36-tooth outer-slot stator, 9-strand nozzle | Nozzle width must pass the 3.5 mm slot opening |
| Low-pressure casting die, wheel | Barrel, rim, spokes, ring insert | Casting supplier designs gating, draft, fillets |
| Casting die, brake cover | With drum liner insert | |
| Magnet bonding fixture | 32 arcs, N-S alternating, spacers | Non-magnetic (aluminum, POM) |
| Assembly press with guide | Closing the motor against magnetic pull | Guide pins on axle centre |
| Leak tester | Pressure decay, IP67 equivalent | |
| Balancing machine | Wheel balance | |
| Motor test bench (dyno) | Back-EMF, torque, efficiency, thermal | Section 2 |
| Stator tester | Resistance, hipot, surge, inductance | Section 1 |
| Controller ICT / functional fixture | Bed of nails, programming | Section 3 |
| Controller load test | Reference motor plus dyno, or inductive load | Section 4 |

## 5. Quality plan

- First-article inspection (FAI) on every new die or casting tool: full dimensional report against the CAD.
- **Statistical process control:** stator resistance, back-EMF constant, no-load current and controller bus-current offset. Plot each on a control chart.
- Traceability: motor serial number links stator batch, magnet lot, casting heat number and test data. Controller serial links PCB lot, firmware version and test data.
- Under ISO 9001: control plan, PFMEA for motor and controller, work instructions per station.
