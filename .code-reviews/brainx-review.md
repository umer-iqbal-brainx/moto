---
diff_hash: 3a6cec7eee121810deb046e36ff1c814bb637b923d4420d8eeefd3ae7d56d30c
reviewed_at: 2026-12-23T16:34:53Z
---

## Summary

This changes how the firmware estimates motor temperature:
- `vehicle.c`: a working winding NTC now decides. Before, the firmware used the higher of the NTC and the thermal model. The backup model is used only when the NTC reads open or shorted.
- While the NTC works, the backup model follows it with a 10 s time constant (`MTH_SYNC_TAU_S`). If the NTC then fails, the model starts from the last real temperature.
- New since the last review: an independent guard model (`t_guard_rise`) runs the same equation but never follows the NTC after key-on. It raises the estimate when the NTC reads more than `MTH_GUARD_MARGIN_K` (50 K) below it, to catch a loose sensor. Both constants are in `gen_params.py` and `params_default.h`.
- New since the last review: `calc/phase3_thermal_mech.py` section 3b simulates long climbs with the firmware derate and the guard model, reading the limits from `params_default.h`. The report and results JSON are regenerated.
- Tests: new unit checks for a long climb with a working sensor, the sensor failing mid-climb, the sensor failing on a cool motor, a loose sensor on a 15 % climb, a hot key-on, init from garbage memory, and no sensor from key-on.
- Docs: phase 3 controller requirement and long-climb table, phase 6 protection table and build status, and the new OI-40 (High, open).

This is a re-review. The staged diff changed since the last review. No stack marker matched (C firmware plus Python tooling), so this is a generic review.

Verification on this run:
- `make -C firmware test`: 505 checks, 0 failures (matches the phase 6 build status).
- `make -C firmware sim`: SIL PASSED, 0 failures. `make -C firmware hosttest` passes.
- Rerunning `calc/phase3_thermal_mech.py` (scratch venv with numpy and matplotlib) reproduces the staged `phase3_report.txt` and `phase3_results.json` byte for byte.
- The long-climb table in `docs/phase3-thermal-mech.md` matches report section 3b (8 %: 12.6 / 18.4 / 22.0 min; 10 %: 6.3 / 8.9 / 10.7; 12 %: 3.5 / 5.0 / 6.2). The 25 C, 10 % figure (18.4 min) matches "about 18 min".

## Findings

### Critical (0)

### High (0)

### Medium (1)
- **firmware/src/vehicle.c:73** — While the NTC reads valid, the model is pulled toward it with a 10 s time constant. The model's own thermal time constant is about 660 s (0.33 K/W x 2000 J/K). So in the OI-40 case 1 failure (NTC loose from the winding but still reading plausibly), the model follows the wrong low reading within seconds. It cannot reveal the fault, and the "sensor plausibility check" that OI-40 plans cannot be built from this model. *(correctness)*
  - status: fixed
  - dev_reasoning: N/A
  - ai_reasoning: Fixed by the first suggested option. `vehicle.c:71-73` adds `t_guard_rise`, a second copy of the model that is seeded from the NTC only while in `ST_INIT` and then runs free. `vehicle.c:122-123` raises `t_motor` to `t_guard - MTH_GUARD_MARGIN_K` when the NTC reads too low, and this also applies after the NTC goes open. `vehicle_init` clears the new field. The unit tests cover the loose-sensor case (derates within 10 min on a 15 % climb with the NTC stuck at 70 C), the hot key-on seed, and the guard still holding if the loose sensor then breaks. Its remaining limits on 8 to 10 % climbs are recorded in OI-40 and backed by report section 3b.

### Low (1)
- **docs/phase3-thermal-mech.md:43** — The new long-climb table and its text cannot be reproduced from any committed calculation: the 8 % row, the "below 90 %" and "almost stopped" columns, the 95 Nm figure and "19 min at 25 C". Neither can the "simulated" 185 to 200 C figures in OI-40 (`docs/open-issues.md:43`). Only the 10 % / 6.3 min value comes from `calc/phase3_thermal_mech.py` (`t_grade10_to_derate_min`). *(maintainability)*
  - status: open
  - dev_reasoning: N/A
  - ai_reasoning:
    - Mostly fixed. Section 3b of `calc/phase3_thermal_mech.py` now produces the whole long-climb table, the 96 Nm torque (the doc's "about 95 Nm"), the 25 C figure, and OI-40 case 1 (loose sensor: 185, 189 and 196 C on 8 to 10 % climbs; 159 C on 12 to 15 %). The phase 3 doc cites it, and a rerun reproduces it exactly.
    - Still not reproducible: OI-40 case 2 ("NTC open or shorted on a long 8 % climb ... about 200 C"). Section 3b only has "sensor OK" and "sensor loose" columns. `climb()` has no mode where the estimate is the backup model alone with the 20 % extra derate. No sim scenario in `firmware/test/sim_plant.c` runs a long climb either, so "the firmware in the loop" in OI-40 points at nothing committed.
    - Also, OI-40 says "185 to 197 C", but the highest loose-sensor value in section 3b is 196 C.
    - To close: add a "sensor open" column to section 3b (estimate = `MTH_AMBIENT_C + rise`, current limit x 0.8) and cite it in OI-40, or drop the 200 C figure. Change 197 to 196.

## Reviewed files
- Full review:
  - firmware/src/vehicle.c, firmware/src/vehicle.h
  - firmware/src/params_default.h, firmware/tools/gen_params.py
  - firmware/test/test_main.c
  - calc/phase3_thermal_mech.py
- Regenerated outputs, checked by rerunning the script: calc/out/phase3_report.txt, calc/out/phase3_results.json
- Read for context (not in the diff): firmware/src/main.c (NTC sampling and open/short detection), firmware/test/sim_plant.c
- Reviewed for consistency with the code:
  - docs/phase3-thermal-mech.md, docs/phase6-firmware.md, docs/open-issues.md
