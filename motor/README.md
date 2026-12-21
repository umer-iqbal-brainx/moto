# Hub Motor: Build Package

> **Revision B (2026-12-09):** values updated after the second design review. If any number still differs, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. **Analytical design, not yet built or tested.** FEA, wheel casting tests (ISO 8644) and prototype testing are required before tooling. See `docs/phase2-motor-em.md`, `docs/phase3-thermal-mech.md` and `docs/phase4-motor-cad.md`.

## 1. Key data

| Item | Value |
|---|---|
| Type | Outer-rotor surface-magnet BLDC/PMSM hub motor, 36 slots / 32 poles, hall sensors plus winding NTC |
| Rating | 1500 W nameplate; 2.5 kW continuous at 60 km/h (50 C ambient); 169 Nm peak at 225 A phase (FEA) |
| Voltage | 72 V (24S LiFePO4, 67 to 87.6 V) |
| Kt / Ke | 0.81 Nm/A (phase peak) / 98.2 V line-line peak (69.4 V rms) per 1000 rpm at 80 C; FEA flux linkage 34.0 mWb |
| Phase R / L | 14.0 mOhm at 20 C / about 79 uH |
| Wheel | Integrated cast A356-T6 wheel, 1.85 x 17 rim, 5 spokes, 3.00-17 8 PR tire |
| Brake | 110 mm drum (HT250 liner, cast in), uses the stock CD 70 rear brake shoes, panel and pedal |
| Mass | 17.5 kg motor wheel; 20.7 kg with tire and tube |
| Dropout spacing needed | 154 mm inner (new swingarm CD70EV-201), 18.2 mm slots, torque plates both sides, distance collars both sides |

## 2. Files

All CAD files are produced by `motor/cad/build_motor_cad.py`. Rerun it after any design change; it reads `calc/out/phase2_design.json` and `phase3_results.json`.

| File (`motor/cad/out/`) | Content | Use |
|---|---|---|
| `stator_lamination.dxf` / `.png` | Full 36-slot lamination, true arcs, keyways and weld grooves | Laser cutting (prototype), progressive die design (production) |
| `magnet.dxf` | Arc magnet section | Magnet supplier drawing |
| `hall_pcb_outline.dxf` | Hall board outline with sensor tabs | Hall PCB fabrication |
| `torque_plate.dxf` | Torque plate profile | Laser or plasma cutting, 8 mm S355 |
| `assembly_hub_motor.step` | Full coloured assembly | Design review, casting supplier |
| `stator_stack.step`, `magnets_32.step`, `rotor_ring.step`, `cast_wheel.step`, `brake_cover.step`, `drum_liner_HT250.step`, `stator_spider.step`, `axle_42CrMo4.step`, `axle_key_8x7.step`, `torque_plate*.step`, `distance_collar_*.step`, `bearing_*`, `seal_28x40x7_*` | Individual parts | Machining, casting tool design |
| `coil_envelopes.step`, `cd70_brake_panel_envelope.step` | Space envelopes, not parts | Interference checks |
| `half_section.png` | Half-section with the axial stack-up | Assembly reference |
| `winding_diagram.png`, `winding_table.csv` | Winding layout | Winding shop |
| `cad_report.txt` | Masses, validity, interference and stack-up | Check sheet |

## 3. Bill of parts (motor)

| # | Part | Material / standard | Qty | Process (production) | Key dimensions and tolerances |
|---|---|---|---|---|---|
| M1 | Stator lamination | 35W300 non-oriented steel, 0.35 mm, C5 coating (GB/T 2521) | about 126 per stack (46 mm at 0.96 stacking factor) | Progressive stamping die, burr 0.03 mm max | OD 244.00 -0.03 / ID 167.21 +0.03, profile +-0.02 |
| M2 | Stator stack | Laminations laser-welded at 4 ID grooves | 1 | Stack, press to 46.0 +-0.2 mm, weld | Squareness 0.05 mm |
| M3 | Stator spider | A356-T6 aluminum with a cast-in C45 hub insert (OD 40, knurled + 2 flats) | 1 | Gravity or low-pressure casting, machined | OD press fit to stack ID (H7/p6 equivalent), 4 keys; insert bore 28 H7 + 8 mm keyway, Loctite 648 on the axle; M6 set screw over the key (axial stop); lead notch in the outer rim |
| M4 | Axle | 42CrMo4 Q+T (28 to 32 HRC) | 1 | Turned, milled flats, drilled cable bore | Bearing seats 20 h6, shoulder relief d26 x 1, fillet R0.8 ground, centre 28 k6 with 8 x 7 key, DD 18 -0.05 (stops 1 mm past the dropout), M20x1.5 6g full-round thread, 13 mm cable bore, exit hole at z = -21.0 on the keyway side, length 227 (CD70EV-103) |
| M5 | Key | C45, 8 x 7 x 32 (DIN 6885 A) | 1 | Bought, add a 0.6 mm dimple for the set screw | |
| M6 | Magnets | **N38UH**, NiCuNi coated (GB/T 13560), radially magnetized arc | 32 (16 N, 16 S) | Bought | R122.70 / R125.70, 9.34 deg, 46.0 mm. Tolerance +-0.05 on thickness |
| M7 | Rotor ring | 10# or Q235 seamless steel tube, knurled outside | 1 | Turned, cast into M8 | ID 251.40 H7, OD 263.40, length 52 |
| M8 | Cast wheel (barrel, cable-side cover, rim, spokes) | A356-T6 aluminum | 1 | Low-pressure die casting, heat treat, machine | Rim 1.85 x 17 (bead seat 431.8), ring bore, bearing bore 47 P7 (Loctite 641), pressed to measured depth, seal bore 40 H8, 12 x M5 |
| M9 | Brake-side cover | A356-T6 with cast-in HT250 drum liner | 1 | Casting, machine drum to 110.0 +0.1 (confirm B1) | Bearing bore 47 P7 (Loctite 641) to the step + DIN 472 circlip, seal bore 40 H8, 12 x 5.5 holes; drum 110 x 27 deep |
| M10 | Drum liner | Grey cast iron HT250 | 1 | Cast, rough machined, cast in | ID 110 (finish after casting), wall 7 |
| M11 | Bearings | 6204-2RS C3 (SKF, NSK, NTN, or C&U / ZWZ in China) | 2 | Bought | |
| M12 | Shaft seals | TC 28 x 40 x 7, FKM, running on the distance collars | 2 | Bought | |
| M13 | Cover O-ring | FKM, about 250 x 2.5 mm (size from cover groove) | 1 | Bought | |
| M14 | Cover bolts | M5 x 16, A2-70 stainless with threadlocker | 12 | Bought | |
| M15 | Magnet spacers | G10 / FR4 glass-epoxy strips, 2 mm | 32 | Cut | |
| M16 | Magnet retaining ring | Aluminum 6061, 2 mm | 2 | Turned | |
| M17 | Magnet adhesive | Structural acrylic or epoxy rated 150 C (for example Loctite AA 326 + activator, or 3M DP460) | | Bought | |
| M18 | Winding wire | 0.75 mm grade 2 class H enamelled copper | about 1.6 kg | Bought | |
| M19 | Insulation | Nomex 410 0.25 mm, end caps PA66-GF30, class H varnish (or epoxy powder coat) | | Bought | |
| M20 | Hall sensors | Allegro A1220LLHLX-T (SOT-23W, latch, -40 to 150 C) or equivalent 150 C latch | 3 | On hall PCB | |
| M21 | Winding NTC | 10 kOhm glass NTC, B 3950 K, 200 C rated. Not a KTY84 (the firmware uses the NTC beta equation) | 1 | Bought | |
| M22 | Phase leads | PTFE 10 AWG, 260 C, OD 4.1 mm max (M22759/12-10 or equal), 1.0 m | 3 | Bought | Spliced to the 10 mm2 harness 250 mm outside the axle |
| M23 | Signal cable | 6-core 0.35 mm2, shielded, PTFE insulated, rated 200 C, OD 5.0 mm max, 1.0 m | 1 | Bought | |
| M24 | Cable gland and potting | Cable exit sleeve plus 2-part polyurethane potting | 1 | | |
| M25 | Torque plates | S355 steel 8 mm, zinc plated | 2 | Laser cut | 18 mm double-D hole (flats horizontal when fitted), M8 hole at 80 mm, arm 30 deg down and forward (CD70EV-106) |
| M26 | Axle nuts and washers | DIN 985 M20x1.5-8 nyloc (h 20) + ISO 7089 20 washer | 2 + 2 | Bought | 80 Nm (20 kN clamp); at least 2 threads protrude |
| M27 | Distance collars | C45, seal track hardened or chromed | 2 | Turned | Cable side 28.5, brake side 19.0 long (brake with d32 x 3 flange on the panel boss); d28 h9 / d20.2 H9, d26 x 3 contact step (CD70EV-108) |
| M28 | Bearing circlip | DIN 472 47 x 1.75 | 1 | Bought | Brake cover, inboard of the bearing |
| M29 | Torque-plate bolts | M8 x 25 8.8 + ISO 7089 washer + ISO 10511 nyloc | 2 | Bought | 25 Nm |

Supplier part numbers and alternates are in `production/bom.csv` (Phase 8).

## 4. Assembly sequence

1. **Stator:** wind per `winding-procedure.md`, varnish, fit the hall PCB, then test.
2. **Stator onto spider:** heat the spider to about 150 C and press the stack on, aligning keys to keyways. Let it cool.
3. **Spider onto axle:** trial-pull the cables through the empty axle first (acceptance step). Fit the key, coat the insert bore with Loctite 648, slide the spider on, then fit the M6 cone-point set screw into the key dimple (Loctite 243). Pull the cables one at a time (sensor cable first, PTFE leads greased) through the radial hole and out of the cable bore. Route the leads inside the spider and across the outer rim in the lead notch; tie them to the web with PTFE-sleeved steel ties.
4. **Rotor:** clean the ring bore (cast wheel). Bond the 32 magnets N-S alternating, with G10 spacers, using a non-magnetic fixture. Fit the retaining rings and cure. Check polarity with a gauss meter (N, S, N, S...).
5. **Bearings and seals (press only through the ring being fitted):**
   - Brake cover: press the 6204-2RS (tool on the OUTER ring, Loctite 641) to the outboard step, fit the DIN 472 circlip.
   - Cast wheel: measure the axle shoulder spacing and both bearing widths, then press the cable-side bearing (tool on the OUTER ring, Loctite 641) to the depth that puts its inner ring exactly at the shoulder position. The bore step is 1 mm beyond, as a stop only.
   - Fit the TC 28x40x7 seals (lip greased). The axle seats are h6, so the inner rings slide on during close-up; the axle nuts clamp them.
6. **Close up:** lower the stator and axle into the wheel using a guided press. The magnets pull very hard, so never close the motor by hand. Fit the brake cover with its O-ring and 12 x M5 bolts (threadlocker, 6 Nm).
7. **Collars and brake panel:** slide the distance collars onto the axle, contact step toward the bearing, through the seals. Bore the stock brake panel from 12 to 20.2 H9, true to its drum spigot; check the drum lip clears the panel lip by 1.5 mm. Torque the DIN 985 nuts to 80 Nm and check end float 0.05 to 0.20 mm with a dial gauge at the rim.
8. **Seal the cable exit:** pot the cable exit at the axle end, then leak test (Phase 9).
9. **End-of-line test** per `production/test-procedures.md` (Phase 9).
