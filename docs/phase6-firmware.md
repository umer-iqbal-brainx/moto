# Phase 6: Controller Firmware

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. **Starting point, not tested on hardware.** The control algorithms and vehicle logic pass 430 host unit-test checks. The whole firmware compiles for Cortex-M4F with zero warnings. Nothing has run on a real controller yet.

## 1. Structure (`firmware/`)

| File | Content | Hardware-free / tested |
|---|---|---|
| `src/foc.c/h` | sin/cos, Clarke, Park, PI with anti-windup, SVPWM, voltage circle | Yes / unit-tested |
| `src/hall.c/h` | Hall decoding, direction, speed (6-edge average), angle interpolation (max 60 degrees) | Yes / unit-tested |
| `src/vehicle.c/h` | State machine, throttle, modes, reverse, park, cruise, regen, derating, stall, battery-current regulator, faults | Yes / unit-tested |
| `src/store.c/h` | Parameters and fault log in the last flash page with CRC32 | Target only |
| `src/pack.c/h` | Battery pack profiles (72 V and 60 V limits) and the voltage check | Yes / unit-tested |
| `src/hw.c/h`, `src/board.h` | Register-level drivers: 170 MHz clock, TIM1 PWM and break, OPAMP PGA, ADC injected, EXTI halls, UARTs, IWDG, flash | Target only |
| `src/main.c` | 16 kHz current loop, hall learn, 1 kHz supervisor, display frame, config CLI | Target only |
| `src/startup.c`, `linker/stm32g431cb.ld` | Startup without newlib, memory map | Target only |
| `src/params_default.h` | **Generated** from `calc/out/*.json` by `tools/gen_params.py` (motor R, L, flux, Kt, scaling, limits, NTC tables) | |
| `test/test_main.c` | Host unit tests | |
| `vendor/` | ST CMSIS device and core headers (Apache-2.0) | |

Build commands:

```bash
make -C firmware test
```

```bash
make -C firmware check
```

```bash
make -C firmware
```

- `test` runs the host unit tests.
- `check` is the clang compile-only check for the target.
- The plain build needs `arm-none-eabi-gcc` (see section 7 for status).

## 2. Control

- **Current loop at 16 kHz.** Injected ADC is triggered at the PWM counter peak, when all low-side FETs are on. The two phases with the longest low-side window are used, and the third is reconstructed from them.
- **PI gains** come from the motor model: Kp = L x 2pi x 1 kHz, Ki = R x 2pi x 1 kHz. Decoupling feed-forward uses L and flux.
- **SVPWM** is limited to 95 % duty, which keeps the bootstrap capacitors refreshed. The voltage vector is limited to the inscribed circle with d priority.
- **Field weakening:** id is pushed negative (down to -60 A) only when the voltage circle saturates. On a 72 V pack this is needed only with a cold motor and a low battery at top speed. On a 60 V pack it is normal above about 56 to 59 km/h (section 9).
- **Angle:** the hall edge angle comes from the learned table, extrapolated with speed by at most 60 degrees. Below about 2 edges of history it uses the sector centre, so start-up torque is never below cos 30 = 87 %.
- **Hall learn** (CLI `learn`, wheel lifted) drives 30 A on the d axis and rotates the angle 8 electrical turns forward, then 8 back. It records the angle at each edge in both directions and stores the transition table. **Driving is blocked until halls are learned AND the direction is confirmed (F_PARAM). F_PARAM keeps the bike in PARK (not FAULT), so the CLI still works.** Commissioning steps: `production/test-procedures.md` section 5.

## 3. Vehicle features (Pakistani market feature set)

| Feature | Behaviour |
|---|---|
| Park (P) | Default at key-on. P button arms READY only with throttle closed, stand up, no faults. P again (under 3 km/h) returns to park |
| 3 speeds | Mode 1 eco 35 km/h, 120 A, 30 A battery. Mode 2 normal 50 km/h, 160 A, 42 A. Mode 3 sport 60 km/h, 180 A, 55 A. Torque fades out over the last 3 km/h |
| Reverse | Engages only under 2 km/h. 6 km/h and 60 A limit |
| Cruise | Hold the button 1 s above 15 km/h. PI speed hold. The rider can override upward. Cancels on brake, button, park, or below 12 km/h |
| Regen (EBS) | On brake (high or low input) above 5 km/h, up to 40 A phase, full above 15 km/h. Tapers to zero between 86 and 89.5 V bus (60 V pack: 71.7 and 74.6 V). Battery charge current limited to 15 A |
| Side stand | Forces park under 3 km/h and blocks drive |
| Anti-theft | Lock state. At standstill all low-side FETs are on, which makes the wheel hard to push |
| Display | Generic 12-byte frame every 100 ms on the one-wire bus (9600 baud) |
| Config port | 115200 baud CLI: `status`, `diag`, `pack`, `gate`, `learn`, `spin`, `confirm`, `swap`, `save`, `faults`. Output is buffered and never blocks the control loop |

## 4. Protection

| Protection | Level | Action |
|---|---|---|
| Phase OC +289 / -273 A, bus OV 96 V | **Hardware** (LM339 to TIM1 BKIN, locked) | All gates off within the break filter time. Clears after the input is released and the throttle is closed for 2 s |
| Phase current > 259 A | Firmware, every PWM cycle | Outputs off, latched |
| Phase / battery limits | Firmware | 225 A maximum; battery current regulated to the mode limit |
| Bus OV 92 V / UV 67.2 V (72 V pack) | Firmware | Stop. Derate from 70 V down to 67.2 V |
| Bus OV 76.7 V / UV 56.0 V (60 V pack) | Firmware | Stop. Derate from 58.3 V down to 56.0 V |
| Pack setting unknown, or bus above 74.6 V at rest on the 60 V setting | Firmware | F_PACK (16384) and F_PARAM: drive blocked, stays in PARK so the pack can be set |
| FET temperature | Firmware | Derate from 85 C, stop at 105 C |
| Motor temperature | Firmware (NTC; a backup model takes over if the NTC is open or shorted; an independent guard model acts if the NTC reads more than 25 K below it) | Derate from 125 C, down to nameplate torque at 140 C, stop at 150 C (hall IC rating), release 10 K lower. The backup model follows a working NTC, so it carries on from the last real temperature. The guard model never follows the NTC after key-on, so it can catch a loose sensor. While it is cutting power its 25 K margin shrinks by 0.1 K/s, and the margin returns once the two agree again. Both models take the air temperature from the NTC at key-on (limits: OI-40). Backup model only: extra 20 % derate |
| Stall | Firmware | Above 100 A under 1 km/h for 2 s: limit to 80 A |
| Throttle | Firmware | Outside 0.8 to 4.2 V: immediate zero torque, re-arm via park. Open at key-on or arming: blocked until released |
| Hall | Firmware | Invalid state for more than 5 ms, or 4 rejected transitions in 100 ms: fault. Shown in PARK too; clears when the halls read valid again |
| Current-sensor offset | Firmware, at start | Outside 2048 +-200 counts: fault |
| Watchdog | Hardware IWDG, 100 ms | Reset. Gates are pulled low by the 10 k pull-downs during reset. The event is logged |
| HardFault / NMI | Firmware | MOE cleared, then the watchdog resets. A flash ECC error (torn parameter write) is handled: that copy is rejected |
| Parameter storage | Flash pages 62 and 63, alternate writes with sequence number and CRC | A power loss during a save keeps the previous copy. No writes at key-on or key-off |

## 5. Licensing

All firmware is original, plus ST CMSIS headers under Apache-2.0 (`vendor/*/LICENSE.md`). There is no GPL code and no ST HAL or Motor Control SDK. It is suitable for a closed commercial product.

## 6. Must be done on hardware before road use (bench plan)

1. **Check the pin map** against DS12589:
   - Alternate functions: PB15 TIM1_CH3N (AF4?), PB12 BKIN.
   - ADC channel numbers.
   - The injected trigger code `ADC_JEXTSEL_TIM1_CC4`.
2. **First power-up:** current-limited 72 V supply (0.5 A limit), motor disconnected. Below 43 V the 15 V regulator does not start, and below 67.2 V (60 V setting: 56.0 V) the firmware reports F_UV; use `diag` and `gate` (allowed in PARK or FAULT). Check rails, PWM and dead time (1.0 us) on a scope, and break-input response.
3. **Current-sense polarity and scaling:** inject a known DC current through each shunt.
4. **Locked-rotor tests** at 20, 50, 100 A: tune the current PI and check stability.
5. **Commission** with the wheel lifted: `learn`, `spin`, then `confirm` or `swap` and repeat, then `save` (test-procedures section 5).
6. **No-load spin** up to 60 km/h equivalent. Check field-weakening behaviour when cold.
7. **Dyno:** torque vs current against the motor test, thermal derating, regen into a battery (never into a lab supply that cannot sink current).
8. **Display:** replace `display_send()` with the protocol of the chosen cluster. Many Chinese one-wire clusters use undocumented framing, so get it from the cluster supplier.
9. **CAN:** hardware is fitted; firmware support is not written.
10. Set option bytes in production: nSWBOOT0 = 0, BOR level, read-out protection level 1.

## 7. Build status

Updated 2026-12-23 with the 60 V pack: 494 unit checks, 42 host-test checks in 15 scenarios and 12 simulation scenarios pass. The 72 V simulation results are the same as before the change. The arm-gcc build has 0 warnings and uses 20.7 KB of flash. Later the same day the motor temperature logic was changed (the NTC decides while it reads plausibly; see OI-40): 509 unit checks pass, all simulation and host-test scenarios still pass, and the arm-gcc build still has 0 warnings. The table below is the first build.

| Check | Result |
|---|---|
| Host unit tests (`make test`, clang with address and undefined-behaviour sanitizers) | **430 checks, 0 failures** |
| Mutation check (brake override removed; throttle window disabled) | Tests fail as expected (2 and 4 failures), so the tests do detect these faults |
| Target compile (`make check`, clang `thumbv7em-none-eabihf`, `-Wall -Wextra -Wshadow -Wdouble-promotion`) | **0 errors, 0 warnings** |
| Target build and link, arm-none-eabi-gcc 16.2.0 (`make`) | **0 errors, 0 warnings.** 15,068 B flash (of 126 KB), 812 B RAM (of 22 KB) |

## 8. Link result

The first real link found one defect: hall learning used `atan2f`, which needs a maths library that this freestanding build does not link. It was replaced by an own `foc_atan2` (error < 2e-4 rad), which has its own unit test. GCC also flagged one misleading-indentation line, now fixed.

Checks on `build/fw.elf`:
- Vector table at 0x08000000.
- Initial stack pointer 0x20005800.
- Reset vector points to `Reset_Handler`.
- The ADC, EXTI and TIM1 break handlers are linked.

Outputs: `build/fw.elf`, `build/fw.bin` and `build/fw.hex`, flashed via SWD (ST-LINK).

## 9. Battery pack setting (added 2026-12-23)

**Storage.** `store_t.pack_setting` uses a byte that was zero padding, so `STORE_VERSION` stays 1 and saved hall calibration still loads. 0 means 72 V. The 60 V pack is stored as its number of cells (20). Any other value blocks drive.

**Command.** `pack 60` and `pack 72` check the bus voltage, save to flash, then apply. If the flash write fails, the old setting stays. Details: `controller/README.md` section 1.1.

**60 V performance**, two riders (`calc/out/pack_performance.txt`). The firmware uses 0.90 of the linear voltage limit, not the 0.95 used in phases 1 and 2, and these figures use 0.90.

| | 72 V | 60 V nominal | 60 V low pack |
|---|---|---|---|
| Voltage before field weakening starts (33.1 V needed at 60 km/h) | 36.8 V (low pack) | 32.8 V | 30.7 V |
| Highest speed without field weakening | 66 km/h | 59 km/h | 56 km/h |
| Field-weakening current at 60 km/h | 0 | 5 A | 33 A (limit 60 A) |
| Same, cold motor | 0 | 33 A | 60 A (at the limit) |
| Winding at steady 60 km/h, 50 C air | 108 C | 109 C | about 120 C (derate starts at 125 C) |

- **Top speed stays 60 km/h.** The simulation holds 59 km/h on a low 60 V pack.
- **Climbing is slower** because the 55 A battery limit gives 17 % less power: 29 km/h on a 10 % grade against 34 km/h.
- **Launch current pulse:** pulling away uphill at about 1 km/h, the simulation shows a battery current pulse of 1 to 3 ms, up to 67 A at 72 V and 85 A at 60 V. It comes from the hall start-up angle, not from the pack setting (OI-38).
- **Steep downhill:** the motor charges a full 60 V pack through the FET diodes above about 74 km/h with a cold motor (72 V: 88 km/h). The firmware cannot stop this.
