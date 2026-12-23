# Test Procedures and End-of-Line Limits

Date: 2026-11-15 (Rev B limits 2026-12-09, review 3 changes 2026-12-10, 60 V pack 2026-12-23)
Status: Internal draft. Limits marked [C] come from the design calculations. Every limit must be re-centred on the first 20 prototypes; set final limits at mean +- 4 sigma within the design tolerance.

## 1. Stator test (before and after impregnation)

| Test | Method | Limit |
|---|---|---|
| Phase resistance | 4-wire milliohm meter, corrected to 20 C | 14.0 mOhm +-5 % per phase (13.3 to 14.7) [C]; imbalance < 2 % |
| Path balance | Before the parallel joint | Paths within 2 % |
| Insulation resistance | 500 V DC, winding to stack | > 100 MOhm |
| Hipot | 1,500 V AC 60 s (or 1,800 V 1 s production) | Leakage < 5 mA, no breakdown |
| Surge | 1,500 V impulse, compare phases | Waveform area difference < 5 % |
| Inductance | LCR meter 1 kHz, phase-phase | Record. Expected about 158 uH line-line in the assembled motor [C, +-30 %] |
| NTC | Resistance at known temperature | Within 3 % of datasheet |

## 2. Motor end-of-line test (assembled motor wheel)

| Test | Method | Limit |
|---|---|---|
| Back-EMF constant | Drive the wheel at 500 rpm with the test dyno, measure line-line voltage | 69.4 V rms per 1000 rpm at 80 C magnets [C]. At 20 C expect about 74.8 V rms per 1000 rpm. Tolerance +-5 % |
| Back-EMF balance and waveform | 3 phases on scope | Amplitude imbalance < 2 %, THD record |
| Hall timing | Halls vs back-EMF zero crossings | 120 degrees +-5 degrees electrical between sensors; offset recorded for the controller |
| No-load current | Run with the reference controller at 500 rpm | Record. Limit set at mean + 4 sigma (indicates bearing, rub or magnet faults) |
| Cogging torque | Slow rotation with torque sensor | < 1.0 Nm peak (FEA predicts 0.31 Nm) |
| Runout | Dial gauge on rim and shell | Rim radial and lateral < 0.8 mm; shell radial < 0.15 mm |
| Balance | Balancing machine | < 15 g at the rim (correct with rim weights) |
| Leak (IP67 equivalent) | Pressure decay 20 kPa through the cable gland | Decay < 0.5 kPa in 60 s |
| Hipot | 1,000 V AC 1 s, winding to shell | No breakdown |
| Noise | Microphone at 0.5 m, 500 rpm | Record, limit after prototypes |

**Type test (first 3 prototypes, then 1 per 500):**
- Torque vs current up to 225 A phase peak (expect 169 Nm by FEA), measured efficiency map.
- 2.5 kW thermal run at 562 rpm in a 50 C chamber until stable. Winding must stay under 125 C (design 108 C; firmware derate starts at 125 C).
- Grade cycle: 95 Nm at 281 rpm from cruise temperature: full torque for at least 6 min before the 125 C derate starts, then derated with no stop for 20 min [C].
- Demagnetization check: back-EMF before and after a 3-phase short at 800 rpm. Change < 1 %.
- Water immersion: 1 m for 30 min.
- **ISO 8644** wheel tests on the cast wheel: radial fatigue, cornering fatigue, impact.

## 3. Controller in-circuit and functional test (fixture, before case)

| Test | Limit |
|---|---|
| Supply rails with 72 V on KSI | 15 V +-5 %, 5 V +-3 %, 3.3 V +-2 % |
| Quiescent current at 72 V, PWM off | Record (expect < 60 mA). Bench supply 72 V current-limited to 0.5 A: below 43 V the regulator does not start, below 67.2 V the firmware shows F_UV (`diag` and `gate` still work in FAULT). These are 72 V setting values; for 60 V controllers see the pack test below |
| Current-sensor offsets (3 channels) | `diag` command: off_u/v/w = 2010 +-200 counts (1.62 V bias; firmware limit 1810 to 2210) |
| Current scaling | 20.0 A DC through each shunt (bench supply, FET held on by the fixture): `diag` iu_x10 / iv_x10 / iw_x10 reads 200 +-6. Also with 100 A through the adjacent phase shunt: reading of the unpowered phase changes < 2 A (ground-drop check, OI-23) |
| Bus voltage reading | `diag` vbus_x10: +-1 % at 72.0 V and 87.6 V. Controllers for a 60 V pack: also at 60.0 V |
| Battery pack setting | New board: `pack` shows `pack=72`. At 64 V, `pack 60` replies `pack saved` and `status` shows `pack=60 pack_check=0`; key off and on, still 60. Lower the supply: F_UV (4) appears at 56.0 V +-0.6 V. At 75.5 V (+-0.5 V), key off and on: after 1 s `status` shows F_PACK and F_PARAM (18432) and `pack 60` is refused. Stay below 76.7 V: above it an overvoltage entry is saved in the fault log, which must be empty at the end of section 5. For a 72 V order, finish with `pack 72` at 75.5 V |
| Inputs | `diag` in= bitmask: each switch input toggles its bit. thr_mv reads 800 / 2500 / 4200 within +-2 %. tfet and tmot read room temperature +-3 C |
| Gate drive | Type `gate` (PARK or FAULT, wheel still): 50 % PWM on all legs for 3 s. Scope all 6 gates: 15 V high, 0 V low, dead time 1000 +-100 ns, no overlap; off gate stays below 2.5 V during the opposite edge |
| Hardware overcurrent trip | During `gate`, drive each comparator node IU_CMP / IV_CMP / IW_CMP DIRECTLY (stiff source, under 10 ohm, no series resistor) to 3.0 V, then to 0.30 V: BKIN asserts and all gates go low within 3 us each time. These are about 0.26 V past the trip points (2.74 V / 0.56 V for +289 / -273 A) so tolerances cannot hide a fault [C]. Also check NO trip at 2.55 V and 0.75 V |
| Bus overvoltage trip | Raise the bus slowly from 90 V (current-limited supply) and record the trip voltage: 94.0 to 98.0 V (nominal 96.3 V, 2 % resistors) |
| Debug halt and watchdog | Halt the MCU via SWD: PWM outputs go to their off state at once (DBG_TIM1_STOP). Separately, a test build that stops kicking the watchdog must reset within 100 ms with gates low |
| Display and config UARTs | Loopback |

## 4. Controller end-of-line power test (in case)

| Test | Limit |
|---|---|
| Commissioning on reference motor | Section 5 sequence completes: learn, spin, confirm, save |
| Run at 50 A phase, 500 rpm | Current ripple < 10 % pk-pk, no faults |
| Peak current | 225 A phase peak on locked rotor (dyno brake) for 0.9 s: no trip. Hold the throttle: after 1.0 s +-0.1 s the current falls to 80 A and `status` shows F_STALL (512). FET NTC rise recorded |
| Regen | 40 A regen at 600 rpm into the supply: bus stays < 90 V (60 V setting, supply at 66 V: < 75 V), battery current limited to 15 A |
| Thermal | 60 A rms for 10 min at 50 C ambient: FET NTC < 85 C |
| Insulation | 500 V DC between power terminals and case > 10 MOhm |

## 5. Commissioning (each new controller or motor, laptop with USB-UART on the config port, 115200 8N1)

The controller ships blank: it powers up in PARK with F_PARAM (2048) set and cannot drive. This is normal.

1. Wheel lifted, bike on the centre stand, key on, PARK. **Read the battery label first.**
   - **72 V pack (24S):** type `status`: expect `state=1`, `faults=2048`, `pack=72`.
   - **60 V pack (20S):** the controller first shows undervoltage (`state=4`, `faults=2052`). A freshly charged pack may not show it. Type `pack 60`, expect `pack saved`, then `status`: `state=1`, `faults=2048`, `pack=60`.
   - If the reply says CHECK THE PACK LABEL, the voltage fits both packs. Go by the label.
2. Type `learn`. The wheel turns slowly forward and back for about 10 s. Expect `learn ok`.
3. Type `spin`. The wheel turns for 2 s at no more than 6 km/h.
4. Look at the wheel:
   - It turned FORWARD (the way the bike moves): type `confirm`.
   - It turned BACKWARD: type `swap`, then repeat from step 2 (`learn`, `spin`, `confirm`).
   - **Never swap motor phase wires to fix direction.** If wires are ever changed, run the whole sequence again.
5. Type `save`, wait for `saved`. Key off, key on, `status`: expect `state=1`, `faults=0` and the correct `pack=`.
6. Type `faults`: the log must be empty (normal key-on and key-off do not create entries).

## 6. Vehicle test (each converted bike)

1. Static checks: `pack=` matches the battery label and the charger (72 V: 87.6 V, 60 V: 73.0 V), wheel alignment, torque plate bolts, brake function, all lights, side-stand interlock (no drive with stand down), throttle return.
2. Wheel lifted: commission per section 5 (once per controller), then all 3 modes reach their speed limits (35 / 50 / 60 km/h on the display), reverse limited to 6 km/h.
3. Road (closed area): brake-regen, cruise engage and cancel, park mode, emergency stop by key off.
4. Record controller fault log (`faults`) after the test ride: must be empty.
