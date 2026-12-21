---
diff_hash: 94be9204c5b2c1cfbf5b28f8e934068ed29ff59a4b935147daf2bbc5c3eda8f4
reviewed_at: 2026-12-21T16:11:13Z
---

## Summary

Initial commit of the CD70 electric hub-motor project. It contains:
- Python design calcs (vehicle, motor EM, thermal and mechanical, controller, FEA, SPICE)
- KiCad generators for the controller board
- CadQuery motor and integration CAD scripts and their STEP/DXF outputs
- BOM and drawing generators
- Bare-metal STM32G431 FOC firmware with host tests (two CMSIS submodules)
- Design docs

No stack marker matched (C firmware plus Python tooling), so this was a generic review covering correctness, security, consistency and maintainability.

I read all of the firmware in full. `make test` (448 checks) and `make hosttest` (7 scenarios) pass. The four calc phases and `gen_params.py` reproduce the committed `calc/out` files and `params_default.h` exactly. The firmware's pin map, ADC channels, PLL, dead-time and break-filter settings and scaling constants match the schematic and the generated params. No secrets were found in the staged files.

Nothing is Critical. The two High findings are in the verification tooling: both can report a pass without checking the real worst case.

## Findings

### Critical (0)

### High (2)
- **motor/cad/build_motor_cad.py:481** — The interference check catches every exception and sets `common = 0.0`. A failed or empty boolean intersect, or a misspelt part name (KeyError), is reported as "OK". `interference_clear` is only written to JSON and never asserted. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: A failed intersect means "unknown", not "clear". Record a failure or re-raise for anything except a genuinely empty result, and exit non-zero when `all_ok` is False.
- **calc/spice/half_bridge.py:21** — The SPICE pass/fail does not cover the design worst case. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning:
    - `I_PH = 216.0`, but the firmware limit is 225 A and the hardware trip is about 273 to 289 A.
    - `VBUS = 88.0`, but the hardware overvoltage trip is 96 V. Vds already reaches 107.8 V against the 120 V criterion, so the margin at the real worst case is unverified.
    - Line 57 still models the 660 uF electrolytic that phase 5 removed.
    - The docstring states 3.3 ohm and 500 ns; the code uses 4.7 ohm and 1000 ns.

### Medium (8)
- **firmware/src/main.c:112** — The gate test bypasses `cc_step` entirely, so the software overcurrent trip is skipped. The CLI also allows the test in ST_FAULT for any fault except a latched hardware break, including F_OV and F_OFFSET. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Equal duty gives no line voltage, so this is low risk on a healthy board. But the test exists to diagnose faulty boards, where only the hardware break protects. Either run the phase-current magnitude check in the gate-test path, or refuse the test while F_OV is set.
- **firmware/src/hw.c:383** — If `hw_adc_regular` times out, it returns whatever is in DR with no error indication. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: The throttle is read through this function. A stalled regular conversion would leave a stale throttle value in a valid range and raise no fault. Return a sentinel or flag on timeout and treat it as F_THROTTLE.
- **firmware/src/ctrl.c:4** — `DMAX` and `TS` are redefined locally instead of using `PWM_DMAX` and `CTRL_TS` from board.h. *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: If PWM_HZ changes, ctrl.c silently keeps 16 kHz. That makes the PI integral gain and the field-weakening ramp rate wrong. board.h is defines only, so ctrl.c can include it (or a shared header) and stay host-testable.
- **calc/params.py:86** — The voltage limit differs between the calcs and the firmware. *(consistency)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning:
    - `params.py` sets `SVPWM_MOD_MAX = 0.95`, and `phase2_motor_em.py:106` hardcodes the same 0.95.
    - The firmware uses `VLIN 0.90` (`ctrl.c:5`).
    - So phases 1 and 2 size Ke and the no-field-weakening cruise check against 39.5 V, while the firmware delivers 37.4 V at 72 V.
    - Cruise needs 33.1 V, so it still fits, but the margin is overstated by 5.6%.
- **calc/phase3_thermal_mech.py:203** — The peak-torque thermal transient uses phase 2's 215.6 A instead of the 225 A that the firmware and phase 5 use. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Copper loss is about 9% low, so `t_peak_s` is optimistic.
- **calc/phase2_motor_em.py:266** — Road-load constants are typed in by hand (0.015, 1.2, 0.65; also lines 365 and 369) instead of being imported from params.py. *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: A change to params.py will not reach the grade and 50 km/h operating points.
- **production/build_bom.py:100** — The `"LUG" not in footprint` test never matches `MountingHole_6.4mm_M6_Pad_Via`. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning:
    - The M6 power lugs (J1, J2, J8 to J10) are listed with the alternate "Any thick-film or X7R/C0G".
    - The 0.1% current-sense and divider resistors (R3 to R5, R30 to R37 and the other phases) get the same generic alternate, which could lead to a wrong substitution at purchasing.
- **calc/phase3_thermal_mech.py:210** — The report hardcodes "No design case exceeds 108 C". *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Line 200's own result shows the 10% grade case reaching the 125 C derate in 6.3 min. Generate this sentence from the computed results.

### Low (7)
- **firmware/src/main.c:237** — `params_ok` is computed once at boot. On a fresh board, F_PARAM stays set after learn, spin, confirm and save until the next power cycle. *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Set `params_ok = true` after a successful `store_save()`, or have the CLI tell the operator to power-cycle.
- **firmware/src/store.h:22** — The comment says `phase_swap` is "set by hall learn", but only the `swap` CLI command sets it. *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Fix the comment.
- **controller/kicad/gen_schematic.py:268** — The overcurrent notes say "+280 A / -281 A". *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: With the 1.62 V bias and inverted shunt polarity, the actual trips are about 273 A motoring and 289 A regen. The signs are swapped, and the motoring margin over the 259 A software trip is overstated.
- **calc/params.py:19** — The motor-and-wheel mass is 20.6 kg, labelled as Phase 4 CAD, but the CAD report says 21.1 kg. *(consistency)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Update the value or the label.
- **calc/fea/fea_motor.py:353** — Several values are hardcoded and stale. *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning:
    - The default currents are 52/178/215, but `fea_results.json` holds 175/216.
    - `fea_cogging.py:21` hardcodes 42.2 Nm.
    - The `phase3` plot title says 140 Nm; the target is 175 Nm.
    - `gen_params.py` hardcodes the regen and thermal-model values instead of deriving them.
- **calc/spice/half_bridge.py:97** — An absolute local path is written into the committed `half_bridge.cir:88` (`wrdata /Users/brainxtechnologies/...`). *(maintainability)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: Use a path relative to the .cir file so other machines can run it. This also avoids leaking a local username.
- **controller/kicad/gen_pcb.py:76** — Pads missing from the net map are silently left unconnected (also lines 73 to 74). A failed footprint load is only printed, and the script still saves the board with exit code 0. *(correctness)*
  - status: skipped
  - dev_reasoning: Deferred by the project owner on 2026-12-21 so the rev B internal draft could be pushed. To be fixed in the next revision. The whole design is an internal draft that needs engineering review before build.
  - ai_reasoning: `check_netlist.py` does not compare symbol pins with footprint pads, so neither script would catch this. Make the script exit non-zero on unmapped pads or failed footprint loads.

## Reviewed files
- Full review:
  - firmware/src/*
  - firmware/test/*
  - firmware/Makefile
  - firmware/linker/stm32g431cb.ld
  - firmware/tools/gen_params.py
- Python reviewed (by delegated pass, then spot-checked):
  - calc/*.py, calc/fea/*.py, calc/spice/half_bridge.py
  - controller/kicad/*.py
  - integration/*.py
  - motor/cad/*.py
  - production/build_bom.py
  - production/drawings/make_drawings.py
- Skimmed: docs/*.md, README files, DESIGN_BRIEF.md, .gitignore, .gitmodules, requirements.txt, calc/spice/half_bridge.cir
- Skipped as generated or binary:
  - calc/out/*, calc/spice/hb_out.txt
  - controller/kicad/*.kicad_* and the board previews and reports
  - motor/cad/out/*, integration/out/*
  - production/bom.csv, production/drawings/*.pdf
  - controller/kicad/bom_controller.csv, controller/kicad/netlist_source.json
- Submodules: firmware/vendor/cmsis_core, firmware/vendor/cmsis_device_g4 (vendored ST code, not reviewed)
