---
diff_hash: cd4a3e8dd1d4e7d0a453dad90edbaa3b1b1760f966658a24fbeb7266762dbe76
reviewed_at: 2026-12-23T16:03:06Z
---

## Summary

Adds a second supported battery pack (60 V, 20S LiFePO4) next to the default 72 V (24S), chosen by a saved controller setting:
- Calcs: per-cell limits and `pack_limits()` in `params.py`; new `pack_performance.py`; phase 5 section 6 checks the hardware at 60 V.
- Firmware: new `pack.c/h` profiles; `vehicle.c` uses the pack's UV, derate, regen and OV limits; `ctrl.c` takes the regen-zero voltage from the pack; the new F_PACK fault; the `pack` CLI command (check, save, apply); `pack_setting` goes into a former padding byte of `store_t` (static assert, same STORE_VERSION).
- Tests: 7 new host scenarios, plus unit and sim updates.
- Docs: controller, integration, firmware, open issues (OI-36 to OI-39) and EOL/commissioning procedures.

The previous `brainx-review.md` described commit 8ed8555, which was already finalised in the ledger. This file is a fresh review of the new staged diff. The 17 deferred findings from 8ed8555 are kept in `.code-reviews/records/8ed8555...md`. This diff does not touch their lines, so they are not repeated here. The `store.h:22` "set by hall learn" comment is still wrong.

No stack marker matched (C firmware plus Python tooling), so this is a generic review.

Verification:
- `make test` (493 checks) and `make hosttest` (14 scenarios) pass.
- Rerunning `pack_performance.py`, `phase5_controller.py` and `gen_params.py` reproduces the staged `calc/out` files and `params_default.h` exactly.
- A probe build of host scenario 12 confirmed the first Medium finding: an F_OV record (code 2, 77.9 V) is saved to flash.
- No secrets were found.

Nothing is Critical or High.

## Findings

### Critical (0)

### High (0)

### Medium (2)
- **production/test-procedures.md:50** — The new EOL "Battery pack setting" step leaves a fault record in flash, so the commissioning check in section 5 step 6 ("Type `faults`: the log must be empty") then fails. *(correctness)*
  - status: open
  - dev_reasoning: N/A
  - ai_reasoning:
    - The step puts 78 V on a board set to 60 V. That is above the 60 V overvoltage stop of 76.7 V, so F_OV (a latching, logged fault) is raised as well as F_PACK. `status` shows 18434, not 16384.
    - `main.c:422` logs F_OV at standstill. The `pack 72` that ends the step calls `store_save()`, which writes the record to flash. Host scenario 12 already does this: the probe found `code=2 v=779` in the saved page.
    - The CLI has no command to clear the log.
    - Fix: run this step between 74.6 V and 76.7 V (for example 75.5 V). That raises F_PACK without F_OV and still makes `pack 60` refuse. Optionally, add a check to scenario 12 that the log stays empty.
- **docs/open-issues.md:40** — OI-37 covers only one wrong-setting direction. A nearly empty 72 V pack on the 60 V setting is not detected either, and the firmware then lets it discharge to 56 V (2.33 V per cell, against the 2.8 V cutoff). *(correctness)*
  - status: open
  - dev_reasoning: N/A
  - ai_reasoning:
    - Mismatch detection (`vehicle.c:92`) and `pack_check` only catch a 72 V pack above 74.6 V.
    - A 24S pack below about 74.6 V at rest (roughly the last 10 % of charge) on the 60 V setting raises no F_PACK and no F_UV. It runs with the 60 V undervoltage limit, and only the BMS cut-off stops it from being over-discharged.
    - `controller/README.md` names this voltage band only as a reason to check the label when the setting is entered. OI-37 and `integration/README.md` 4.1 describe only the overcharge case.
    - Add this case to OI-37 and the integration warning, so the BMS undervoltage cut-off gets tested as well.

### Low (2)
- **firmware/src/vehicle.c:92** — The pack-mismatch check is skipped in ST_READY, and the 0.5 s timer starts at key-on. A park press 0.3 to 0.5 s after key-on can therefore reach READY on a wrong 72 V pack sitting between 74.6 and 76.7 V, and the bike then drives with 60 V limits until the next PARK. *(correctness)*
  - status: open
  - dev_reasoning: N/A
  - ai_reasoning: The window is narrow (a 2 V band and a 0.2 s press window), so this is low risk. Two possible fixes: block READY entry until the timer has run for `PACK_MISMATCH_S` since key-on, or also run the check in READY while the speed is under 1 km/h and no regen is active.
- **calc/pack_performance.py:29** — `VLIN = 0.90`, `ID_FW_MAX = 60.0` and `I_PHASE = 225.0` are copied by hand from the firmware and from phase 5. Field weakening is now the normal operating mode on 60 V, and the 60 V results depend directly on these numbers. *(maintainability)*
  - status: open
  - dev_reasoning: N/A
  - ai_reasoning: If any of these changes in `ctrl.c` or phase 5, the 60 V speed, field-weakening and temperature results stay stale and nothing reports it. Take them from one source, such as `params.py` or phase 5 JSON that `gen_params.py` emits. Or add an assert against `params_default.h`, the way phase 5 asserts the pack limits.

## Reviewed files
- Full review:
  - firmware/src/pack.c, firmware/src/pack.h
  - firmware/src/main.c, firmware/src/vehicle.c, firmware/src/vehicle.h
  - firmware/src/ctrl.c, firmware/src/ctrl.h
  - firmware/src/store.c, firmware/src/store.h, firmware/src/params_default.h
  - firmware/Makefile, firmware/tools/gen_params.py
  - firmware/test/host_main/fake_hw.c, firmware/test/test_main.c, firmware/test/sim_plant.c
  - calc/pack_performance.py, calc/params.py, calc/phase5_controller.py
- Reviewed for consistency with the code:
  - production/test-procedures.md, docs/open-issues.md, docs/phase5-controller.md, docs/phase6-firmware.md
  - controller/README.md, integration/README.md, README.md
- Checked by regeneration, not read line by line: calc/out/pack_performance.json, calc/out/pack_performance.txt, calc/out/phase5_controller.json, calc/out/phase5_report.txt
