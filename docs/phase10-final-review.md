# Phase 10: Final Review

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-16
Status: Internal draft. **Design package complete for engineering review. Not reviewed, not built, not tested.** Sign-off belongs to the responsible BrainX technical lead and a qualified power-electronics and mechanical engineer. It is not given by this document.

## 1. What was delivered

| Phase | Deliverable | Verification actually performed |
|---|---|---|
| 0 Research | CD 70 data, Pakistani kits, YMMOTOR benchmark, measurement list | Sources linked; weak sources flagged |
| 1 Vehicle | Mass budget, road load, tire check, frozen targets, range | Script; results cross-checked by hand (60 km/h two up = 2.48 kW) |
| 2 Motor EM | 36/32 outer-rotor design, winding, constants, demagnetization | Constrained search of about 100,000 geometries; **analytical only, no FEA** |
| 3 Thermal / mechanical | Lumped thermal model, sensitivity, axle, bearings, magnets, brake | Script; sensitivity cases all pass at cruise |
| 4 Motor CAD | Lamination DXF, magnet, ring, cast wheel, cover, spider, axle, plates, assembly STEP, winding diagram | All STEP files valid after re-import; 25 interference pairs at zero; air gap and clearances measured from CAD |
| 5 Controller | Power-stage calculations, schematic (249 parts, 133 nets), starter PCB (placed, not routed), BOM, layout rules, enclosure | Independent netlist check: 0 errors. **KiCad ERC: 0 errors, 0 warnings.** MCU pins match the KiCad library. PCB DRC: no overlaps, shorts or clearance errors; 490 unrouted (expected) |
| 6 Firmware | FOC, halls, vehicle logic, protections, storage, comms | 430 host test checks pass (with sanitizers); mutation checks fail as intended; clang and GCC builds with 0 warnings; links to 15 KB |
| 7 Integration | Swingarm/dropout plan, battery/controller mounting, 12 V system, fusing, harness diagram, wire list | Review only |
| 8 BOM | 127-line consolidated BOM with alternates, sources, status | 26 parts verified, 6 placeholders corrected, 28 still to verify |
| 9 Production | Process flow (prototype and 1,000 per month routes), tooling, test procedures with limits | Review only |

## 2. Key results

| Item | Value |
|---|---|
| Continuous rating | 2.5 kW at 562 rpm (60 km/h two up), winding 111 C in 50 C ambient |
| Peak torque | 145 Nm (178 A phase) |
| Efficiency at cruise | Motor 92.5 %, controller about 99 % |
| Motor wheel mass | 16.7 kg (19.9 kg with tire) |
| Range, two up | about 50 km city, 42 km at a steady 60 km/h (30 Ah) |
| Long climb | 10 % at 30 km/h two up for 13.5 min, then derate to nameplate |
| Required dropout spacing | 155 mm, 16 mm slots |

## 3. Controller ERC and PCB status

- **KiCad 10.0.8 ERC:** 0 errors, 0 warnings, with all footprints resolved. A mutation test confirms ERC sees the connectivity.
- **Starter PCB:** 220 x 178 mm, all parts placed, inner planes poured. Routing is left to the layout engineer. Details in `docs/phase5-controller.md`.

## 4. Corrections made during the work (honest record)

These were found by the checks and fixed before delivery:

1. The brief's claim that 1500 W holds 60 km/h solo was wrong. The real need is 2.5 kW continuous two up. The motor is sized for it.
2. The first motor geometry needed 63 % slot fill. The design search now enforces 40 %.
3. N42SH magnets failed the short-circuit demagnetization margin. Changed to N38UH.
4. Torque through 14 mm axle flats had a safety factor of 1.1. Changed to torque plates on a 16 mm double-D section.
5. An M16 axle end was too thin for the cable bore. Changed to M20.
6. The cable-side bearing overlapped the axle shoulder in CAD. Bearings were added to the interference check.
7. The heavier motor wheel made the stock tire (and the 6 PR alternative) unsafe. Changed to 3.00-17 8 PR, and peak torque rose to 145 Nm.
8. The hardware overcurrent trip of 230 A was outside the ±213 A measurement range. Set to 200 A.
9. Duplicate schematic references were caught by the netlist checker.
10. Six BOM placeholders did not exist or were wrong (including a 5 V regulator divider that would have given 6.2 V).
11. The firmware used `atan2f`, which fails to link without libm. Replaced with its own tested function.
12. KiCad found two wrong inductor footprint names and a missing shunt footprint. Fixed, with the shunt pin order matched to the 4026 Kelvin footprint.
13. The controller board estimate of 210 x 130 mm was too small for the real footprints. Now 220 x 178 mm; enclosure 245 x 200 x 70 mm.

## 5. What the reviewing engineer must do before any tooling or road use

**Measurements and design checks**

1. **Measure the bikes** (A1 to A10, B1, E1 to E4, F1 to F5). Then confirm the 155 mm dropout plan or the swingarm change.
2. **Motor FEA** (`calc/fea/femm_motor.py` is a first draft to debug on Windows). Confirm Ke, Kt, cogging, saturation and magnet loss.
3. **Cast wheel:** supplier FEA and ISO 8644 tests.
4. **Controller:**
   - Review the schematic.
   - Complete the PCB layout per `controller/README.md` section 5.
   - Check the open items in that README, section 7.

**Prototype bring-up and testing**

5. **Firmware bring-up** on the bench, per `docs/phase6-firmware.md` section 6, before any road use.
6. **Prototype tests** per `production/test-procedures.md`: thermal run at 2.5 kW, locked-rotor current, demagnetization check, IP67, wheel tests.

**Supply and local confirmations**

7. **Confirm suppliers** for the TO VERIFY BOM lines. Confirm 3.00-17 8 PR tire availability.
8. **Regulatory:** registration of converted vehicles and any local type approval.

## 6. Limits of this work

- **No physical testing of any kind.** All performance numbers are calculated from stated assumptions (`docs/assumptions.md`).
- **Possible hallucination risk:** part numbers were checked against distributor and manufacturer pages on 2026-11-16, but marketplace listings for the YMMOTOR benchmark disagree with each other, and lines marked TO VERIFY are not confirmed.
- **No prices, lead times or delivery commitments are stated.** Under BrainX policy those need approval (SaaS/AI fixed-cost: Junaid; web/AI technical: Soban) before anything reaches a client.
