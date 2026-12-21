# Phase 4: Motor CAD and Winding Documents

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. CAD is parametric and generated from the Phase 2 and 3 data. Casting draft angles, fillets and machining allowances are **not** modelled; the casting supplier adds them during tool design.

## 1. What was produced

See `motor/README.md` for the full file list and bill of parts, `motor/winding-procedure.md` for winding, and `motor/cad/out/cad_report.txt` for the check sheet.

## 2. Checks run [C]

| Check | Result |
|---|---|
| Every STEP file re-imported and checked with OpenCascade `isValid` | All valid |
| Interference (common volume) on 25 part pairs: stator, magnets, ring, coils, wheel, cover, spider, axle, bearings, seals, drum, brake panel envelope, torque plate | **All zero** |
| Air gap in CAD vs design | 0.90 mm = 0.90 mm |
| End turn to cover clearance | 3.0 mm each side |
| Lamination drawing vs Phase 2 dimensions | Same source data, visually checked (`stator_lamination.png`) |

## 3. Results that feed back into the design

| Item | Value | Effect |
|---|---|---|
| Motor wheel mass | 16.7 kg (19.9 kg with tire) | Phase 1 rerun: curb mass 96.5 kg, rear load 190 kg, so the rear tire was changed to **3.00-17 8 PR** and peak torque to **145 Nm** |
| Required dropout inner spacing | **155 mm** | Stock CD 70 spacing is unknown. New dropout plates or a swingarm modification are likely (OI-01, Phase 7) |
| Axle | 207 mm, M20x1.5, DD 16, 10 mm cable bore | Dropout slots 16 mm |
| Shell OD / body width | 268 mm / 75 mm (99 mm including the drum) | |

## 4. Errors found and fixed during this phase

1. The cable-side bearing was first placed overlapping the 25 mm axle shoulder. The interference check did not include bearings at first, so it missed this. Bearings and seals are now modelled and checked.
2. The first stator spider was solid (2.05 kg). Redesigned as hub, web and rim (0.94 kg).

## 5. Exit check

| Item | Status |
|---|---|
| Files open and dimensions match calculations | Done |
| Fit to the real CD 70 | **Open**: needs measurements A1 to A10 and B1 |
