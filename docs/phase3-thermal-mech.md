# Phase 3: Thermal and Mechanical Design

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. Lumped-parameter thermal model and hand calculations, not FEA/CFD. Requires review by a qualified engineer and prototype thermal testing.
Source: `calc/phase3_thermal_mech.py`. Full output: `calc/out/phase3_report.txt`. Plot: `calc/out/phase3_transient.png`.

## 1. Thermal model

Nodes: winding, stator iron, stator spider, internal air, rotor (ring and magnets), cast shell, ambient. Inputs: 50 C ambient, 40 W solar load, black powder-coated shell (emissivity 0.85), external convection reduced to 60 % for swingarm and mudguard shielding. Losses come from Phase 2 and are rescaled with temperature at each step.

Limits: winding 160 C (class H 180 C minus 20 K for hot spots), magnets 120 C.

## 2. Results [C]

| Duty | Winding | Rotor | Shell | Result |
|---|---|---|---|---|
| Nameplate 1500 W, 60 km/h | 92 C | 68 C | 68 C | Pass |
| **Cruise 2.5 kW, 60 km/h, two up** | **111 C** | **75 C** | **74 C** | **Pass** |
| Cruise 50 km/h, two up | 95 C | 70 C | 70 C | Pass |
| 10 % grade, 30 km/h, two up | No steady state (keeps heating) | | | Time limit below |

Sensitivity of the cruise case to the uncertain inputs:

| Case | Winding | Result |
|---|---|---|
| Internal convection 15 W/m2K (poor) | 118 C | Pass |
| Internal convection 50 W/m2K (with stirring ribs) | 105 C | Pass |
| Heavy shielding (0.4) | 121 C | Pass |

The cruise case keeps at least 39 K of margin across every sensitivity case.

### Time limits (starting from steady cruise at 50 km/h)

Rev B motor, from `calc/out/phase3_report.txt` section 3. The controller starts cutting power at 125 C and stops at 150 C, so the 160 C column only shows the margin without it.

| Duty | Time to 125 C (derate starts) | Time to 160 C without the controller |
|---|---|---|
| 10 % grade, 30 km/h, two up | **6.3 minutes** | 18.3 minutes |
| Peak torque 175 Nm | Not calculated | 116 s (66 s if already hot from 60 km/h cruise) |

**Controller requirement (Phase 6):** derate on the winding NTC: full current up to 125 C, linear ramp to nameplate current at 140 C, stop at 150 C (hall IC rating). A backup thermal model takes over if the NTC is open or shorted. A second, independent model (the guard) cuts power if the NTC reads more than 25 K below it, which catches a loose sensor. Both models take the air temperature from the NTC at key-on and allow for the weaker cooling at low speed. Their constants are fitted to this calculation, not to a real motor (OI-40).

**Long climbs (calculated, two up, 30 km/h, 50 C air, starting from 50 km/h cruise; `calc/phase3_thermal_mech.py`, report section 3b):**

| Slope | Derate starts | Below 90 % of the climb speed | Almost stopped |
|---|---|---|---|
| 8 % | 13 min | 18 min | 22 min |
| 10 % | 6.3 min | 9 min | 11 min |
| 12 % | 3.5 min | 5 min | 6 min |

Nameplate torque (25.5 Nm) cannot hold a steep slope: a 10 % grade needs about 95 Nm two up at any speed. So on a long steep climb, such as a road up to Murree, the bike does not just slow down. It can come almost to a stop and must rest. Cooler air helps: at 25 C the 10 % climb lasts about 19 min before the derate. **This goes in the owner's manual.**

**Design features that help, and are included in Phase 4:**
- Stirring ribs cast inside both side covers (adds about 6 K of margin).
- Black powder coat on the shell.
- Cast spokes act as cooling fins.
- Winding impregnated by vacuum dip (no air pockets).

## 3. Mechanical design [C]

| Part | Design | Check |
|---|---|---|
| Axle | 42CrMo4 (Chinese 42CrMo / 40Cr) quenched and tempered. 25 mm centre (keyed to spider), 20 mm bearing seats, both ends 20 mm round with 16 mm double-D and M20x1.5 thread, 10 mm cable bore on the cable side. Length 207 mm | Safety 2.8 at the bearing seat with the cable bore (rear load x 3 dynamic plus 218 Nm shock torque) |
| Torque path | **Torque plates inboard of both dropouts on the 16 mm double-D section** | Both plates sharing shock torque: safety 2.7. One loose plate at peak torque: safety 2.1. Rejected layouts: torque through 14 mm flats alone (safety 1.1); M16 ends (too thin for a 10 mm cable bore) |
| Dropout slots | **16 mm**. The CD 70 dropouts need new slotted plates | See Phase 7 |
| Torque plates | 8 mm S355 steel, 16 mm double-D hole, 60 mm lever, M8 8.8 bolt to a clamp on the swingarm | 3.6 kN worst-case force |
| Bearings | 6204-2RS both sides (6205-2RS option on brake side) | L10 over 2.5 million km |
| Seals | Lip seal (FKM, TC type) outboard of each bearing, O-rings on both covers, potted cable gland | Target IP67 |
| Rotor ring | 10# / Q235 steel ring, 6.0 mm, cast into the aluminum wheel with knurled outer surface | Magnetic minimum 5.16 mm |
| Magnets | Structural adhesive, glass-epoxy spacers between magnets, aluminum end retaining ring | Centrifugal force pushes magnets into the ring (outer rotor). Adhesive shear safety over 100 |
| Wheel | Integrated cast aluminum wheel (A356-T6 low-pressure or gravity casting recommended over ADC12 die casting for wheel fatigue), 1.85 x 17 rim, 5 spokes | **Must pass ISO 8644 (motorcycle light-alloy wheels) radial fatigue, cornering fatigue and impact tests.** Wheel FEA by the casting supplier is required |
| Brake | Grey cast iron HT250 drum liner, 110 mm ID (confirm B1), cast into the brake-side cover with anti-rotation keys | Up to 313 Nm brake torque. About 15 kJ per stop at the rear without regen, so the shell rises about 3 K per stop |

Unbalanced magnetic pull at 0.15 mm eccentricity is about 200 N, which the bearings and axle easily carry. Rotor runout must stay within 0.15 mm TIR (Phase 9 test).

## 4. Envelope

| Item | Value |
|---|---|
| Shell OD | about 268 mm |
| Shell width (motor body) | about 75 mm |
| Required dropout inner spacing | **155 mm** with the drum brake and inboard torque plates (Phase 4 CAD stack-up). **Must be checked against measurement A1** |
| Motor wheel mass | 16.7 kg (19.9 kg with tire and tube) |

## 5. Exit check

| Item | Status |
|---|---|
| Three duty points (cruise, grade, peak) | Cruise passes. Grade and peak have stated time limits, enforced by controller derating |
| Mechanical sizing | Done. Wheel casting needs ISO 8644 testing and supplier FEA |
