# Revision B: Final Design and Verification Evidence

Date: 2026-12-09 (third review fixes 2026-12-10)
Status: Internal draft. **This document supersedes all numbers in phase reports 1 to 10 where they differ.** Everything here was produced by simulation and calculation. Nothing has been built or physically tested.

## 1. Why Revision B

1. **Market research (17 inch hub motors, QS / YMMOTOR / Pakistani and Indian e-bikes).** Peers in the 2 to 3 kW class give 160 to 198 Nm; our 145 Nm was low. Every 17 inch drum-brake hub needs a 200 to 220 mm dropout, so no stock CD 70 swingarm takes one.
2. **CD 70 research.** The Atlas manual confirms a 12 V system, 2.50-17 rear tyre and 82 kg dry weight. Honda's C70 manual gives a 110 mm drum and 12 mm axle. The swingarm width is published nowhere; the best estimate is about 132 mm (range 125 to 145), too narrow for any hub motor.
3. **Firmware simulation of version A** showed a weak 15 % hill start with two riders (4.7 km/h after 6 s).
4. **FEA of version A** confirmed the magnetics: flux linkage within 4 %, cogging 0.13 Nm.

## 2. Final design (Revision B)

| Item | Value | Evidence |
|---|---|---|
| Requirement: hill start | 15 % grade, two riders (277 kg), 0.4 m/s2 acceleration, giving 158 Nm needed | `calc/phase1_vehicle.py` |
| Motor | 36 slots / 32 poles outer rotor, stator OD 244.0 / ID 167.2 mm, stack 46 mm, **air gap 0.70 mm** | `calc/phase2_motor_em.py` (leakage factor calibrated to FEA) |
| Magnets | N38UH, 32 pcs, 3.0 x 19.94 x 46 mm | Demagnetization check passes at 216 A / 150 C and a 3-phase short at 120 C |
| Winding | 8 turns x 9 strands 0.75 mm, 2 parallel paths, star; 14.0 mOhm at 20 C; L about 79 uH | |
| Constants | Ke 0.541 (analytical) / **0.544 (FEA)** V/(rad/s); flux 34.0 mWb (FEA) | `calc/fea/fea_motor.py` |
| Torque (FEA) | 41.0 Nm at 52 A, 135 Nm at 175 A, 164 Nm at 216 A, **about 169 Nm at 225 A** (firmware limit) | FEA with steel saturation |
| Torque ripple / cogging (FEA) | 0.5 % at 52 A, 2.3 % at 216 A / **cogging 0.31 Nm (0.7 % of cruise torque)** | Cogging re-run at 13 points per cogging period, 0.12 mm gap mesh (the first figure was aliased) |
| Cruise 60 km/h two up (2.5 kW) | Efficiency 92.4 %, winding 108 C, rotor 75 C in 50 C ambient | `calc/phase3_thermal_mech.py` |
| 10 % grade at 30 km/h two up | 6.3 min at full torque, then the firmware derates from 125 C (full derate 140 C, stop 150 C: hall IC rating). 18.3 min to 160 C if 165-175 C hall ICs are fitted (OI-31) | `calc/phase3_thermal_mech.py` |
| Motor wheel | 17.9 kg (21.1 kg with 3.00-17 8 PR tyre), shell OD 273.4 mm, body 74.2 mm, 101.2 mm over the drum (27 mm deep) | `motor/cad/build_motor_cad.py` |
| Axle | 42CrMo4; **28 mm centre**, 20 mm bearing seats, **18 mm double-D**, M20x1.5, **13 mm cable bore**, cable exit hole at z = -21.0 on the keyway side, h6 seats with d26 relief and R0.8 ground fillet, full-round thread, 227 mm long | Spans from the CAD (169.2 / 76.2 mm, checked by the CAD script). Fillet Goodman safety 1.8 (10^7 road, 10^5 peak launches); rare 3 g + shock torque 1.9 on nominal stress plus shock torque; 1.4 only if one plate is loose under shock torque |
| Phase leads | 3 x PTFE 10 AWG (260 C, OD 4.1 mm) through the axle, spliced 250 mm outside to the 10 mm2 harness | 6 mm2 silicone does not fit the 13 mm bore with the sensor cable (needs 14.5 mm); PTFE fits (12.1 mm), about 35 K above the axle at 83 A rms [E] |
| Swingarm | **New weldment**: RHS 50x25x2 S355, stock pivot tube and shock brackets re-used, 163 mm dropout spacing, 18.2 x 40 mm slots; dropout plates overlap the tube 80 mm (4 mm fillet all round); torque plates bolt straight through the dropout plate (M8 8.8, single shear) | Arm 3.1, weld 4.8, bolt 4.6, bolt-slot ligament 26 mm (safety 5.2) |
| Controller power stage | **24 x IPB048N15N5** (4 per switch), 225 A phase / 55 A battery | FET-to-case 5 K/W (review 3): grade 95 C, peak 60 s 112 C, locked rotor 225 A 1 s 113 C, then 80 A clamp |
| Gate network (per FET) / dead time | 4.7 ohm on, 1 ohm + MBR0540 Schottky off, **10 nF** gate-source; **dead time 1.0 us** | `calc/spice/half_bridge.py` with the real UCC27712 drive strength |
| Axle clamp path | DIN 985 nut > washer > dropout > torque plate > [panel boss, bored 20.2] > **C45 collar (brake: d32 flange)** > bearing inner ring > d26 shoulder relief; seals on the collars | 80 Nm, 20 kN: collar 95 MPa, thread 144 MPa, panel boss 41 MPa (safety 3.6, boss OD to measure) |
| Torque plates | Bolt at 80 mm, 30 deg down and forward (clear of the brake panel and the arm tube); horizontal lever 69.3 mm; DD flats horizontal | Swingarm reads the bolt position from the motor CAD; nut and bolt in the CAD interference check |
| Parameter storage | Two flash pages (A/B) with sequence number and CRC; no writes at key-on / key-off | Host test of the real main.c |
| Current sensing | **2 x 0.5 mOhm in parallel per phase (0.25 mOhm, 2 x 10 W)**, PGA x16, +-426 A range; hardware trip **+289 / -273 A** (design 280 A; software 259 A acts first); ADC filter 1 k / 220 pF, separate comparator filter 1 k / 1 nF and bus 96 V | Review fix |
| DC link | 6 x 100 uF 450 V film only (review 3: electrolytics took 86-96 % of ripple); 82 A rms at 50 % derating vs 52 A (grade) / 93 A (peak, 60 s, 1.76x on listed rating) | |
| 15 V supply | LM5169, RT 124k (about 300 kHz), 100 uH, ripple injection 475k / 3.3 nF / 100 nF, SMBJ90A clamp, 100 uF bulk | Review fix |
| Rider inputs | Pull-up 4.7k on the harness side, 10k series, 100 nF, clamp: closed switch = 0 V at the pin | Review fix (was 1.65 V, undefined) |
| Controller board / case | 240 x 205 mm 4 layers 2 oz, 351 parts / extrusion 260 x 225 x 72 mm | |
| Bearings | Brake: P7 + Loctite 641 to the step + DIN 472 circlip (locating). Cable: P7 + Loctite 641 pressed to a measured depth. Seats h6. Press only through the ring being fitted | Assembly sheet CD70EV-001 |
| Spider | A356 with a cast-in C45 insert; key 8x7x32 bears on steel (260 MPa at shock vs 387); Loctite 648; M6 set screw into the key as axial stop | Phase 3 calc |
| Battery side | Main fuse Littelfuse 0MBB080 (125 V DC, 3 kA); Amass AS150; non-isolated 40-120 V DC-DC (12 V negative = B-) plus always-on 0.5 A unit for the alarm; BMS with pre-charge or SC delay >= 100 us | `integration/` |

## 3. Verification performed

| Check | Tool | Result |
|---|---|---|
| Motor magnetics | Own 2D nonlinear FEA (Gmsh + scikit-fem, 84,000 elements, B-H curves for 35W300 and ring steel) | Flux linkage within 0.5 % of the calibrated analytical model; torque saturation quantified; cogging 0.11 Nm |
| Power stage switching | ngspice transient: 4+4 FETs, 216 A, 88 V, 12 nH loop, driver 8.3 / 5.4 ohm (UCC27712 datasheet), 1.0 us dead time | Vds peaks 108 V / 99 V vs 120 V limit; off FET gate 2.0 V during the opposite edge (threshold 3.8 V); dead-time margin 265 ns (high-side gate below 2.5 V before the low side reaches 2.5 V). With 500 ns the margin was negative; without the gate network the off gate reached 4.8 V |
| Firmware in the loop | Real firmware modules (current loop, hall estimator, hall learn, vehicle logic) driving a PMSM + inverter + battery + bike model at 16 kHz with sensor noise and FEA saturation | **All 10 scenarios pass** (also: wiring mistake shown by the spin test; 2 us hall glitch at 59 km/h has no effect; BMS opening during regen peaks at 92 V): hall learn within 1.7 deg of truth with an unknown sensor offset; 0-40 km/h in 8.3 s two up; top speed held at 59 km/h; phase current 225 A max; battery current 54.9 A (limit 55); 15 % hill start two up reaches 10.4 km/h in 6 s; regen keeps the bus at 88.2 V with a full pack; throttle wire break cuts torque within 20 ms; no drive without learned halls; robust to motor flux -8 % and inductance +30 % |
| Firmware unit tests | clang with address and undefined-behaviour sanitizers | 448 checks pass; mutation checks fail as expected |
| Firmware supervisor (main.c) | `make hosttest`: the real main.c against a fake hardware layer, 7 scenarios | 17 checks pass (incl. hot FET NTC chattering and a loose throttle: 1 flash write in 10 min each): blank board can be commissioned, no flash write at boot, break and hall faults clear, watchdog starves when the 16 kHz loop stops, torn flash write falls back to the other page |
| Firmware build | arm-none-eabi-gcc 16.2, -Wall -Wextra -Wshadow | 0 warnings, 19.3 KB flash |
| Schematic | KiCad 10.0.8 ERC, 351 parts, 179 nets | **0 errors, 0 warnings**; MCU pins match KiCad's STM32G431 symbol |
| PCB | KiCad DRC on the starter board | All 351 parts placed, no overlaps, no shorts, no clearance errors; **not routed** (see section 4) |
| Mechanical | CAD interference on 60 part pairs (incl. collars, seals, key, insert, circlip, set screw, torque-plate bolts and nuts); STEP validity; axle spans vs stress calc | All clear, spans match |
| Parts | Distributor and datasheet check | 26 verified, 39 still to verify (production/bom.csv) |

## 4. What is NOT done (honest list)

1. **PCB routing.** The autorouter (Freerouting) could not be run in this environment: the session's permission policy blocked running the downloaded program. A layout technician must route the board following `controller/README.md` section 5. The power paths must be copper pours plus bus bars, never autorouted traces.
2. **No physical prototype or test.** The simulations cover the mechanisms that usually cause first-build failures (shoot-through, overcurrent, hall alignment, saturation, thermal, axle strength), but cannot cover manufacturing defects, wiring mistakes or unknown real-part behaviour.
3. **Official MOSFET SPICE model not used.** The SPICE check used a model fitted to the datasheet (Infineon's official model download was not completed). The gate network has margin, but confirm the switching waveforms on the first board with a scope.
4. **Cast wheel strength:** needs the casting supplier's FEA and ISO 8644 tests.
5. **39 BOM lines** still to confirm with suppliers; no prices.
7. **Single-ended current sensing (OI-23):** the internal PGA measures against MCU ground. Layout must follow the ground rule in `controller/README.md` section 5; the in-circuit test checks it.
8. **PCB preview image** (`controller/kicad/board_preview.png`) is from before the review 2 and 3 changes (filters, film-only DC link); open the .kicad_pcb for the current placement.
6. **Display protocol:** must match the chosen cluster.

## 5. First-build safety plan (do in this order)

1. Controller powered from a **current-limited 72 V supply (0.5 A)**, no motor: check rails, gate waveforms, dead time (1.0 us) and the overcurrent trip (inject on IU_CMP / IV_CMP / IW_CMP, `production/test-procedures.md` section 3).
2. Motor on the bench with the wheel lifted: commission (learn, spin, confirm or swap, save; test-procedures section 5).
3. Locked rotor 20, 50, 100 A (dyno or wheel clamped): current-loop stability, temperature rise.
4. Only then a real battery, then road tests in a closed area following `production/test-procedures.md`.

## 6. Independent review (2026-12-09) and fixes

A separate reviewer agent checked the code, circuit and calculations without seeing my conclusions. All findings were accepted and fixed:

| # | Finding | Fix | Verified by |
|---|---|---|---|
| 1 | Current-amp gain x16 in firmware vs x8 in the circuit: the controller would never start | Shunts changed to 2 x 0.5 mOhm in parallel; whole chain now x16 consistently | gen_params, comparator values, ERC |
| 2 | Switch inputs only reached 1.65 V when closed (undefined logic level) | Pull-up moved to the harness side | Schematic, ERC |
| 3 | Mirrored wiring drove backward at full torque with no fault | Mandatory `spin` + `confirm` direction test; drive blocked until confirmed; `swap` forces re-learn | SIL scenario 8 |
| 4 | `swap` accepted while riding and kept the old hall table | Only in PARK at standstill; invalidates halls and direction | Code |
| 5 | Software overcurrent not latched; fault-clear race | Latched in the 16 kHz loop with integrator reset; only sampled latches are cleared | Unit tests, SIL |
| 6 | Watchdog did not supervise the 16 kHz loop | Watchdog fed only while the ADC interrupt runs; otherwise outputs off | Code |
| 7 | No hall glitch filter; stuck hall undetected | 3 us re-read in the interrupt, impossible-jump rejection, glitch bounce undo, fault on 4 rejects in 100 ms | Unit test, SIL scenario 9 |
| 8 | Regen battery limit ineffective; slow overvoltage response | Integrating regen limiter; per-cycle regen cut above 89.5 V in the 16 kHz loop | Unit test, SIL scenario 10 |
| 9 | 15 V supply: RT missing, no ripple injection, inductor marginal, TVS clamp above abs max | RT 124k, ripple injection, 100 uH, SMBJ90A behind 10 ohm | Schematic |
| 10 | Single shunt overloaded | 2 x 10 W shunts in parallel | Phase 5 calc |
| 11 | Hardware trip too close to the 225 A command; software trip never acts | Hardware 280 A, software 259 A; break filter 140 ns | Phase 5 calc |
| 12 | Cogging result aliased | Fine re-run: 0.31 Nm | FEA |
| 13 | Voltage limit 0.95 vs SVPWM linear 0.90 | Current loop uses 0.90 | Code, SIL |
| 14 | Torque-plate M8 bolt in bending (unsupported span) | Bolted through the dropout plate, single shear | Swingarm calc |
| 15 | Dropout joint not checked; axle nut could hit the tube | 80 mm overlap weld (safety 4.5); tube ends 50 mm before the axle (10 mm nut clearance) | Swingarm calc |
| 16 | Reverse with throttle open; single throttle glitch parks the bike; open FET NTC unprotected | Fixed: closed-throttle reverse, 20 ms throttle debounce, NTC plausibility (50 % derate) | Unit tests |
| 17 | 15 V sag at first PWM enable | 100 uF bulk on 15 V | Schematic |
| 18 | Earth faults not detectable with low-side shunts | Design limitation, accepted: main fuse covers a hard short. Noted for a future DC-link shunt | Documented |

## 7. Second independent review (2026-12-09) and fixes

The second review compiled the real `main.c` into a host test, which the earlier tests did not cover. That harness is now part of the project (`make hosttest`).

| # | Finding | Fix | Verified by |
|---|---|---|---|
| 1 | New controller could never be commissioned: F_PARAM forced FAULT, CLI only works in PARK | F_PARAM blocks arming but keeps PARK; commissioning steps written (test-procedures section 5) | Unit test, host test 1 |
| 2 | Overcurrent and hall faults never cleared (clear condition read the latches) | Clear on raw conditions (BKIN pin, hall valid); hall fault shown in PARK; BIF cleared after op-amp start-up | Unit tests, host tests 2 and 4 |
| 3 | Flash written at every key-on (false UV); torn write could brick the controller | Bus filter seeded; no UV in INIT or at key-off; A/B pages with sequence and CRC; NMI handles flash ECC; save also in FAULT at standstill | Host tests 1 and 5 |
| 4 | Torque plate could not be bolted on (arm 90 deg to the flats) | Double-D at 45 deg to the arm; bolt at exactly 60 mm | CAD, drawing CD70EV-106 |
| 5 | No distance collars: nut clamp crushed the seals | C45 collars both sides, seals TC 28x40x7 on the collars, new drawing CD70EV-108 | CAD interference, collar and thread stress |
| 6 | Workshop documents carried Revision A numbers (9 turns, 15.7 mOhm, 145 Nm, 155 mm, 16 mm, 3 FETs, 200 A) | winding-procedure, test-procedures, motor, controller and integration READMEs, drawings updated | Grep for old values |
| 7 | 1 nF ADC filter too slow for the low-side window at high duty; Kelvin return unused | ADC filter 220 pF, separate 1 nF comparator filter; ground rule and test added (single-ended PGA remains, OI-23) | Schematic ERC |
| 8 | Direction swap gaps (old spin result reused, learn kept confirmation, wire list said swap phases) | learn and swap clear confirmation and spin result; wire list and winding sheet forbid swapping wires | Code |
| 9 | Hall reject counter saturated at 255, then noise detection went blind | Counter wraps | Code |
| 10 | Held break re-entered the interrupt forever (reboot loop) | Break interrupt disabled in the handler, re-armed on clear | Code |
| 11 | Blocking UART slowed all 1 ms timers by about 11 % | Non-blocking TX buffers; timers use real elapsed time | Code, host test |
| 12 | Dead time too short with the real driver strength | 1.0 us dead time, 10 nF gate-source | SPICE |
| 13 | Debug halt left PWM running; NMI did not clear MOE; offset wait could hang | DBG_TIM1_STOP set; NMI handler; 500 ms offset timeout (F_OFFSET) | Code |
| 14 | Cable bore fill unchecked | 6 mm2 silicone does not fit; PTFE 10 AWG leads fit (12.1 mm in 13 mm) | phase 3 calc |
| 15 | (Found while fixing 5) Cable exit hole cut 2.4 mm into the bearing seat and was half covered by the spider hub | Hole moved to z = -23.5, key shortened to start at z = -14, spider notched | CAD assertion |
| 16 | (Found while fixing 5) Axle stress used assumed spans 150 / 90 mm; CAD gives 160.2 / 76.2 mm (40 % more bending) | Calc updated to CAD spans, CAD now checks they match; centre section bending added | Phase 3 calc |

## 8. Third independent review (2026-12-10) and fixes

Twenty findings. All are fixed in the files or carried as open issues with a test.

| # | Finding | Fix | Verified by |
|---|---|---|---|
| 1 | Flash wear: a FET NTC chattering at the cut wrote flash about 36,000 times a day | OT hysteresis 10 K (FET and motor); each fault code logged once per key cycle; auto-save at most every 60 s and 8 per key cycle | Unit test; host tests 6 and 7 (1 write in 10 min) |
| 2 | Drawings and a schematic comment still said 15 nF | 10 nF everywhere; drawings Rev B | Grep |
| 3 | Electrolytics took 86-96 % of the DC-link ripple | Film only: 6 x KEMET C4AQGBW6100P3MK 100 uF 450 V (27.4 A rms listed, 50 % derated); custom 4-pin footprint (verify); BMS-open peak 93.2 V | Phase 5 calc, SIL scenario 10, ERC/DRC |
| 4 | MIDI/ANL main fuse is a 32 V part | Littelfuse 0MBB080, 125 V DC, 3 kA | Wire list, BOM |
| 5 | Brake stack: no lip clearance, drum shorter than the shoes, panel boring and boss stress missing, torque bolt inside the panel | Drum 27 mm deep, 1.5 mm lip clearance, panel bored 12 -> 20.2 H9, d32 collar flange, clamp 20 kN (boss 41 MPa), bolt at 80 mm | CAD (60 pairs clear), phase 3 |
| 6 | BOM sizes did not match the CAD | Made-to-drawing sizes read from the CAD parameters; M8 bolts and nyloc added | BOM regenerated |
| 7 | Test plan could not run (30 V bench, no diag, stall test vs 80 A clamp, trip injections on the threshold) | 72 V current-limited bench; `diag` and `gate` CLI; stall test 0.9 s then check the clamp and F_STALL (512); stiff injection 0.26 V past each trip and no-trip checks; OV trip recorded 94-98 V | test-procedures.md, host test |
| 8 | KTY84 listed as an NTC alternate | Removed; firmware uses the NTC beta equation | BOM, READMEs |
| 9 | Bearing location, fits and press path | Brake bearing locating (step + circlip), cable bearing pressed to measured depth, P7 + Loctite 641, h6 seats, d26 relief, outer-ring-only pressing | CAD, assembly sheet |
| 10 | Spider key 160/240 MPa in A356, no axial stop | Cast-in C45 insert, Loctite 648, M6 set screw into the key | Phase 3, CAD |
| 11 | Torque lever only 42.4 mm effective; dropout ligament 11.3 mm overstressed | Bolt 80 mm at 30 deg (lever 69.3 mm); ligament 26 mm, safety 5.2 | Swingarm calc |
| 12 | No axle fatigue check, no fillet; cross hole 1.1 mm from the shoulder | R0.8 ground fillet, Goodman 1.8 (two duty cases); hole moved to z = -21 (3.6 mm) | Phase 3 assert, CAD assert |
| 13 | Nut engagement short; flats through the thread | Axle ends +6 mm, DIN 985 nut named, DD stops past the dropout | CAD report |
| 14 | XT90-S at 88 V; BMS reconnect inrush | AS150 only; BMS pre-charge or SC delay requirement | integration README |
| 15 | UART RX overrun | RX FIFO + 128-byte ring drained every loop pass | Build, host test |
| 16 | NTC table 15-25 K high above 130 C | Beta equation, error < 0.05 K over -20..220 C | Unit test |
| 17 | 12 V DC-DC isolation and key-off alarm feed | Non-isolated 40-120 V converter; separate always-on 0.5 A unit | Wire list |
| 18 | OC trip weaker at high duty | Worst current at trip about 324 A, inside demag (856 A) and FET limits; B+ to phase short goes to the fuse | Phase 5 calc |
| 19 | Leads near the rotating ribs, cable threading, hall 150 C vs 160 C winding limit | Leads routed inside the spider (lead notch); threading procedure and trial pull; motor limits 125/140/150 C; PTFE 200 C sensor cable | CAD report, firmware params |
| 20 | Smaller items | Enclosure size; torque bolt position shared by CAD and swingarm; no adjuster needed (slip safety 8); FET-to-case 5 K/W with 1 s stall clamp; stale numbers; elapsed-time timers; IRQ lock on hall update; cache reset after flash; UCC27712 temperature to measure | Calcs, code |

Trade-off accepted in fix 19: with 150 C hall ICs the 10 % grade runs 6.3 min at full torque before derating (was 18.3 min to 160 C). OI-31 restores it with hotter-rated hall ICs.

