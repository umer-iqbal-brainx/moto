# Design Brief: CD 70 Electric Conversion, Hub Motor and Controller

Date: 2026-11-15
Status: Internal draft. Requires review by a qualified engineer before any tooling or production.

This file is the single source of truth for the design work. Read all of it before starting. Work phase by phase (section 9) and do not skip the checks in section 8.

---

## 1. Goal

Design a production-ready rear hub motor and a matching controller to convert a Honda CD 70 (Pakistan) to electric. Both must be documented well enough to build: calculations, CAD, winding data, schematics, PCB, firmware, BOM, assembly and test procedures.

## 2. Decisions already made by the user (do not reopen)

| Item | Decision |
|---|---|
| Bike | Honda CD 70, engine and chain removed |
| Motor position | Rear wheel, 17 inch rim |
| Motor type | Gearless outer-rotor BLDC/PMSM hub motor with hall sensors |
| Rating | 1500 W rated (nameplate), about 3000 W peak |
| System voltage | "72 V" LiFePO4, 24S (76.8 V nominal, 87.6 V full, about 67 V cutoff) |
| Top speed | 60 km/h |
| Load | Rider plus passenger |
| Brake | Drum, reuse stock CD 70 rear shoes, brake panel and pedal |
| Controller | Custom sine-wave/FOC design. Not VESC-based (GPL license conflict with a closed commercial product) |
| Controller features | 3 speed modes, reverse, park mode, regen braking, brake cutoff, side-stand cutoff, cruise, anti-theft, display output, key switch |
| Stator | Wound in-house |
| Manufacturing access | CNC machining, laminations, imported magnets available |
| Volume | 1,000 units per month |
| Wheel construction | Integrated cast-aluminum wheel: motor shell and rim in one die casting (decided 2026-11-15). Spoked wheel allowed for first prototypes only. Section 5.1 item 5 (spokes) applies to prototypes only |
| Cost target | Not set. Do not quote prices or lead times |
| Battery | Spec only, not a pack design (see section 6) |
| Benchmark | Wuxi Yuma Power (YMMOTOR) 17 inch hub motors, as a reference only. Do not copy their design |
| Language | English only |

## 3. Important correction to carry forward

The earlier estimate said 1500 W continuous would hold 60 km/h with one rider. A road-load check does not support that. Recalculate it in Phase 1, but expect roughly:

| Case | Speed | Wheel power needed |
|---|---|---|
| Two riders, about 270 kg total | 60 km/h | about 2.4 to 2.6 kW |
| One rider, about 190 kg total | 60 km/h | about 2.2 to 2.4 kW |
| Two riders | 50 km/h | about 1.6 kW |

Assumptions used: Crr 0.015, CdA 0.65 m2, air density 1.2 kg/m3, flat road, no wind.

Consequence: the nameplate stays "1500 W" (this is how the market labels these motors), but the motor and controller must be **thermally sized to deliver about 2.5 kW continuously at about 570 rpm in 45 to 50 C ambient**. If that cannot be met inside the size limits, say so clearly and give the real sustained speed. Do not hide it.

## 4. Starting targets (verify each one, then freeze)

| Parameter | Starting value | Note |
|---|---|---|
| Tire | 2.50-17 stock | Check load rating at the new weight. Consider 2.75-17 |
| Rolling radius | about 0.28 m | Verify from tire data |
| Wheel speed at 60 km/h | about 570 rpm | |
| No-load speed at 76.8 V | about 640 to 680 rpm | So 60 km/h is reachable at low battery without heavy field weakening |
| Nameplate torque | about 25 Nm at 570 rpm | 1500 W |
| Sustained torque | about 42 Nm at 570 rpm | 2.5 kW, the real cruise point |
| Peak torque | 120 Nm or more | Launch on a 15 percent grade with two riders |
| Battery current | about 40 A cruise, about 50 A peak | |
| Phase current | about 120 to 150 A peak | Depends on final Kt |
| Target efficiency | 88 percent or better at the cruise point | |
| Ingress protection | IP65 minimum, IP67 preferred | Monsoon and flooded streets |

## 5. Things that must not be missed

### 5.1 Fitment and vehicle safety (highest risk area)

1. **Swingarm width.** The CD 70 swingarm is narrow and built for a small spoked hub. Look up the dropout spacing, then require the user to measure a real bike before tooling. The motor width (stator stack, side covers, brake drum) must fit, or the design must include a new or widened swingarm. State which.
2. **Axle torque reaction.** In a hub motor the axle is fixed and carries the full motor torque (120 Nm or more). The stock dropouts were never meant for this. Design axle flats, torque arms on both sides and reinforced dropouts. A spinning axle rips out the cables and can lock the wheel.
3. **Axle size and cable exit.** The stock axle is small (verify, about 12 mm). A hub motor axle needs a bore or slot for 3 phase wires plus hall and temperature wires, typically M14 to M16 or larger. Check axle stress at the cable slot, which is a known failure point.
4. **Drum brake integration.** Cast-iron liner in the side cover, sized for the stock shoes (verify drum diameter, about 110 mm). Keep the stock brake panel and torque stay. Check brake heat next to magnets and seals. Recheck braking capacity at the higher vehicle weight.
5. **Spokes and rim.** Spoke flange on the rotor shell matching the stock rim hole count (verify, 36). The larger hub needs shorter, thicker spokes and a different lacing pattern. Give spoke length and gauge.
6. **Weight and suspension.** Unsprung mass rises a lot. Check rear shock rating, tire load rating and wheel bearing life.
7. **Battery and controller mounting.** Engine cradle and tank space. Check weight distribution, ground clearance and water exposure.
8. **12 V system.** Verify whether the donor bike is 6 V or 12 V. Provide a 72 V to 12 V DC-DC converter for lights, horn and indicators.

### 5.2 Motor electromagnetic design

1. Compare at least three slot/pole combinations. Report winding factor, cogging (LCM of slots and poles), radial force balance and ease of winding. Tooth-coil concentrated windings suit in-house winding at volume.
2. Lamination: 0.35 or 0.5 mm electrical steel. Pick a real grade and use its real B-H and loss data.
3. Magnets: temperature grade SH (150 C) minimum. Check demagnetization at peak current and maximum temperature together.
4. Check tooth and yoke flux density for saturation at peak torque, not only at rated.
5. Back-EMF at the highest downhill speed must stay below full battery voltage. Above that, the motor rectifies into the battery through the MOSFET body diodes with no control.
6. Winding: turns, strands in hand, wire gauge, slot fill (be realistic, about 40 to 45 percent for hand or needle winding), phase resistance, inductance, current density. Insulation class H. Slot liners and phase insulation.
7. Hall sensors: placement angle, a hall PCB, and a winding temperature sensor (NTC or KTY) wired to the controller.

### 5.3 Motor thermal design

1. Build a lumped thermal model (winding, stator, air gap, shell, ambient). A sealed hub motor sheds heat poorly, so do not assume open-frame figures.
2. Ambient 45 to 50 C plus solar load.
3. Check three duty points: (a) 2.5 kW cruise, continuous, (b) 10 percent grade at 30 km/h with two riders, state how many minutes until the winding limit, (c) peak torque launch, state allowed seconds.
4. Controller must derate from the motor temperature sensor before damage.

### 5.4 Motor mechanical and production

1. Bearings sealed (2RS), sized for the real radial load and life.
2. Sealing: shaft seals, O-rings on covers, sealed cable exit, drain or breather strategy, corrosion protection on the rotor and magnets.
3. Magnet retention: adhesive type, bond gap, and a mechanical backup.
4. Two build routes, both documented: **prototype** (laser-cut laminations, CNC covers) and **production at 1,000 per month** (progressive stamping die, die-cast covers, needle or flyer winding, varnish dip or VPI, balancing).
5. End-of-line tests: winding resistance, hipot, surge, back-EMF constant, hall timing, no-load current, noise, balance, leak test.

### 5.5 Controller power stage

1. **MOSFET voltage.** Full pack is 87.6 V before ringing and regen. 100 V parts have too little margin. Use 120 V minimum, 150 V preferred. Same thinking for bus capacitors (not 100 V parts).
2. Parallel MOSFETs per switch, sized from conduction and switching loss at peak phase current with a hot case. Show the loss and junction temperature calculation.
3. Gate drive: correct gate resistors, dead time, dv/dt immunity, bootstrap sizing for low speed and 100 percent duty behavior.
4. Bus capacitor ripple current rating and life at high ambient.
5. Layout: tight DC loop, Kelvin shunt sensing, separate power and signal grounds joined at one point, creepage and clearance for 90 V.
6. Aluminum extruded case as heatsink, conformal coating or potting, sealed connectors.
7. Pre-charge or anti-spark at connect. Reverse polarity protection. Main fuse.

### 5.6 Controller protection and functional safety

1. Hardware overcurrent trip (comparator into the timer break input), independent of firmware.
2. Throttle fault detection: valid window (about 0.8 to 4.2 V), open, short to supply and short to ground all give zero torque. Throttle must be at zero at power-on before drive is allowed.
3. Brake input always overrides throttle. Side stand and park mode block drive.
4. Undervoltage, overvoltage, controller and motor overtemperature, hall fault, phase loss, stall protection.
5. **Regen overvoltage.** If the BMS opens its charge path during regen, the bus voltage jumps. Taper regen near full charge and survive a sudden battery disconnect.
6. Define the safe state at every speed (all switches off versus phase short) and justify it.
7. Watchdog, brown-out reset, and a fault log.
8. Reverse limited to walking speed.

### 5.7 Firmware

1. FOC with hall sensors: hall-interpolated angle or PLL, with a clean fall-back when a hall fails. Smooth start from standstill under load.
2. Torque (current) control from the throttle, speed limits per mode, battery current limit and phase current limit as separate limits.
3. Hall and phase auto-learn routine for production line setup.
4. **Licensing.** No GPL code (VESC and similar). If a vendor motor library is used, check that its license allows closed commercial use and only on that vendor's MCU. Record the license of every third-party file.
5. Pick an MCU that is in stock at volume in China. Confirm availability before fixing the choice.
6. Display: choose the instrument cluster first, then match its protocol. Many Chinese clusters use a one-wire protocol. Verify the real one, do not assume.
7. Firmware delivered is a starting point. Say so. It cannot be called tested until it runs on hardware.

### 5.8 Production and sourcing

1. Every BOM line: manufacturer part number, at least one alternate, and a source (Pakistan or China). Verify each part exists and is active. Do not invent part numbers.
2. Controller: SMT-friendly design, test points, a programming and functional test fixture.
3. Do not state prices, duties, lead times or certification claims without a source. Mark them "to be confirmed".
4. Flag regulatory items for the user to confirm locally (PSQCA or other standards, vehicle registration after conversion). Do not guess the rules.

## 6. Battery spec (for the design, pack bought ready-made)

| Item | Spec |
|---|---|
| Chemistry | LiFePO4, 24S |
| Voltage | 76.8 V nominal, 87.6 V full, about 67 V cutoff |
| Capacity | 30 to 32 Ah (about 2.3 to 2.5 kWh) |
| BMS | Recheck. Earlier figure was 50 A continuous and 100 A peak. With the corrected cruise power, 60 A continuous is likely the safer choice |
| Charger | 87.6 V, 5 A or 10 A |

Recalculate range in Phase 1 with the corrected road load. Steady 60 km/h with two riders will give noticeably less than mixed city riding.

## 7. Deliverables

1. `docs/` design report: requirements, calculations, assumptions, risks, open issues.
2. `calc/` scripts (Python) for vehicle dynamics, motor sizing, thermal model, controller losses. Every number in the report must come from a script, not from mental arithmetic.
3. `motor/` CAD (STEP and DXF): lamination, stator, rotor shell, magnets, axle, side covers, brake drum, hall PCB. Winding diagram and step-by-step winding procedure.
4. `controller/` schematic, PCB (KiCad), BOM, layout notes, enclosure drawing.
5. `firmware/` source, build instructions, parameter table.
6. `integration/` wiring harness diagram, swingarm and torque arm drawings, mounting.
7. `production/` process flow, tooling list, test procedures, end-of-line limits.

## 8. Working rules

1. **Label every figure** as measured, sourced (with link), calculated (with script), or assumed. No unlabeled numbers.
2. **Verify, do not recall.** Look up CD 70 dimensions, YMMOTOR specs, material data and component data sheets. If a value cannot be verified, list it under "to be confirmed by measurement".
3. **Run the checks.** Run the Python scripts. Use FEMM or another field solver for the magnetic design if it can be installed, otherwise state that the design is analytical only. Run KiCad ERC and DRC from the command line. Open every generated CAD file once to confirm it is valid.
4. **Be honest about limits.** A fully routed high-current PCB and motor-control firmware produced without hardware are high risk. Deliver them, but mark them as unverified and say what an engineer must check.
5. **Never claim "tested" or "production ready"** for anything that has not run on hardware.
6. **Stop and ask** when a decision changes cost, tooling or safety (for example, a new swingarm).
7. Keep a running `docs/open-issues.md` and `docs/assumptions.md`.
8. No em dashes in written content. Dates as YYYY-MM-DD. Currency in USD with symbol and code if any figure is sourced.

## 9. Phases (finish and report each before the next)

| Phase | Work | Exit check |
|---|---|---|
| 0 | Research: CD 70 rear dimensions, tire, brake, electrical system, YMMOTOR benchmark | Table of values with sources and a "measure this" list for the user |
| 1 | Vehicle dynamics: road load, grade, acceleration, range | Frozen torque, speed, power and current targets |
| 2 | Motor electromagnetic design | Slot/pole chosen, winding data, field check |
| 3 | Motor thermal and mechanical design | Three duty points pass or limits are stated |
| 4 | Motor CAD and winding documents | Files open and dimensions match the calculations |
| 5 | Controller hardware | Loss calculation, schematic passes ERC, PCB passes DRC |
| 6 | Firmware | Builds cleanly, limits and faults match section 5.6 |
| 7 | Vehicle integration and harness | Torque arm and dropout design, wiring diagram |
| 8 | BOM and sourcing | Every part verified as real and active |
| 9 | Production and test plan | Prototype route and volume route both covered |
| 10 | Final review | Open issues, assumptions, and the list for the reviewing engineer |

## 10. How to start

Tell the model: "Read DESIGN_BRIEF.md and start Phase 0."
