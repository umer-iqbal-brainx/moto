# Phase 2: Motor Electromagnetic Design

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. **Analytical design only, no field (FEA) solution.** FEMM was not available on this machine (it runs on Windows). An FEA check is mandatory before the lamination die and magnets are ordered (section 7).
Source: `calc/phase2_motor_em.py`. Full output: `calc/out/phase2_report.txt`. Machine-readable design: `calc/out/phase2_design.json`.

## 1. Topology

Outer-rotor surface-magnet PMSM, double-layer tooth-coil (concentrated) winding, hall sensors plus winding NTC.

### Slot/pole choice [C]

| Q / 2p | kw1 | Cogging factor | Force mode | Freq. at 60 km/h | Verdict |
|---|---|---|---|---|---|
| 27/30 | 0.945 | 3 | 3 | 140 Hz | Noisier (low force mode) |
| **36/32** | **0.945** | **4** | **4** | **150 Hz** | **Selected** |
| 36/40 | 0.945 | 4 | 4 | 187 Hz | Equal, but 8 more magnets and more iron loss |
| 36/42 | 0.933 | 6 | 6 | 197 Hz | Lower kw |
| 48/44, 54/48 | 0.945+ | | | 206+ Hz | Too many coils for in-house winding |

## 2. Method

A constrained grid search over about 100,000 geometries (stator diameter, stack, magnet thickness, tooth flux density, slot depth, parallel paths, magnet grade) kept only designs that meet all of these:
- Copper fill at or below 0.40 (realistic for needle winding of strand bundles).
- Slot bottom at least 3 mm wide.
- Stator ID at least 140 mm (room for the spider and axle).
- Stack at most 46 mm (width limit until the swingarm is measured).
- Ke within -5 % to +3 % of target, and no field weakening needed at cruise with a low battery.
- Peak tooth flux at or below 1.95 T.
- Demagnetization field below 85 % of the knee field, in two cases: peak current at 150 C magnets, and a three-phase short transient at 120 C magnets.
- Strand bundle of 10 or fewer.

The best design scored lowest on cruise loss, grade loss, active mass, diameter and magnet cost. **No N42SH design passed the demagnetization margin**, so the selected design uses **N38UH**.

## 3. Selected design [C]

### Dimensions

| Item | Value |
|---|---|
| Stator OD / ID | 238.0 / 164.7 mm |
| Stack length | 46 mm, 35W300 0.35 mm laminations |
| Slots / poles | 36 / 32 (16 pole pairs) |
| Tooth width (parallel) | 10.79 mm |
| Slot depth / opening | 28.0 / 3.5 mm |
| Tooth tip | 1.0 mm lip + 1.5 mm wedge |
| Stator yoke | 6.14 mm |
| Air gap | 0.90 mm |
| Magnets | **N38UH**, 32 pcs, 3.0 x 19.47 x 46 mm, arc ratio 0.83, total 0.64 kg |
| Rotor ring | ID 245.8 mm, steel (10# / Q235), 6.0 mm thick (5.16 mm magnetic minimum) |
| Air-gap flux density | 0.848 T at 20 C, 0.787 T at 80 C |

### Winding

| Item | Value |
|---|---|
| Type | Double-layer tooth coil, star connection |
| Parallel paths | 2 per phase (6 coils in series per path) |
| Turns per coil | **9** |
| Conductor per turn | **9 strands of 0.75 mm bare**, grade 2 enamel, class H (200 C) = 3.98 mm2 |
| Copper fill | 0.399 |
| Mean turn length | 133.7 mm |
| Phase resistance | 15.7 mOhm at 20 C, 21.8 mOhm at 120 C |
| Copper mass | 1.53 kg |

Coil phase by tooth (a minus sign means wound in reverse):

```
 1:+A  2:-A  3:-C  4:+C  5:-C  6:-B  7:+B  8:-B  9:-A 10:+A 11:-A 12:-C
13:+C 14:-C 15:-B 16:+B 17:-B 18:-A 19:+A 20:-A 21:-C 22:+C 23:-C 24:-B
25:+B 26:-B 27:-A 28:+A 29:-A 30:-C 31:+C 32:-C 33:-B 34:+B 35:-B 36:-A
```

The layout repeats in four identical 9-tooth sectors. The physical order around the stator is A, C, B, which is normal for this winding. Forward direction is set at the end-of-line test, either by firmware auto-learn or by swapping two phase leads (see `motor/winding-procedure.md`).

### Motor constants (hand these to firmware)

| Constant | Value |
|---|---|
| Ke | 0.542 V/(rad/s) phase peak at 80 C (0.584 at 20 C, 0.514 at 120 C) |
| Ke line-line | 98.3 V peak per 1000 rpm (69.5 V rms) |
| Kt | 0.813 Nm/A phase peak (1.150 Nm/A rms) |
| Flux linkage | 33.9 mWb |
| Ld = Lq | about 91 uH per phase (+-30 %, FEA to confirm) |
| Pole pairs | 16 |
| Halls | In slot openings after teeth 1, 4, 7 (0 / 120 / 240 electrical) |

## 4. Operating points (winding 120 C, magnets 80 C) [C]

| Point | Torque | rpm | Phase current (peak) | Copper loss | Iron loss | Efficiency |
|---|---|---|---|---|---|---|
| Nameplate 1500 W, 60 km/h | 25.5 Nm | 562 | 31 A | 32 W | 81 W | 91.8 % |
| **Cruise 2.5 kW, 60 km/h, two up** | **42.2 Nm** | **562** | **52 A** | **88 W** | **81 W** | **92.5 %** |
| Cruise 50 km/h two up | 32.8 Nm | 468 | 40 A | 53 W | 64 W | 92.2 % |
| 10 % grade, 30 km/h, two up | 95.6 Nm | 281 | 118 A | 452 W | 34 W | 84.6 % |
| Peak torque (to 21 km/h) | 145 Nm | 198 | **178 A** | 1040 W | 23 W | 73.3 % |

At cruise the drive needs 33.3 V of the 39.5 V available at a low pack, and 35.0 V when the motor is cold. No field weakening is needed.

## 5. Demagnetization [C]

| Case | Field | Limit (85 % of knee) | Result |
|---|---|---|---|
| Peak current on -d axis, magnets 150 C | 292 kA/m | 533 kA/m | OK |
| Three-phase short transient, magnets 120 C | 622 kA/m | 761 kA/m | OK |

Phase 3 confirms that the rotor stays well below 120 C (75 C at cruise).

## 6. Comparison with the YMMOTOR benchmark

| Item | This design | YMMOTOR 17 inch (official page) |
|---|---|---|
| Peak torque | 145 Nm | 100 to 150 Nm |
| Efficiency | 92.5 % at the real cruise point | "90 % or more" |
| Magnet stack | 46 mm | 30 to 40 mm (listings) |

The longer stack is the price of a real 2.5 kW continuous rating in 50 C ambient.

## 7. Risks and required checks (for the reviewing engineer)

1. **FEA (mandatory):** 2D magnetostatic and transient model of one 9-tooth sector (FEMM, Ansys Maxwell, JMAG or Motor-CAD). It must confirm back-EMF, torque at 52 A and 178 A, cogging torque (target under 1 % of rated), tooth saturation, inductance and magnet loss. Expect Ke within +-5 % and inductance within +-30 % of the values above.
2. Magnet eddy loss is estimated, not calculated (tooth-coil windings have strong MMF sub-harmonics). If FEA shows more than 40 W at cruise, segment each magnet axially into 2.
3. Iron-loss coefficients are a typical 35W300 fit with a 1.6 build factor. Replace them with the steel mill's certified curve.
4. Magnet grade minimums are from GB/T 13560. Get the supplier's demagnetization curves at 20, 100 and 150 C.
