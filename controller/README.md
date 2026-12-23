# Controller: 72 V, 55 A Battery / 225 A Phase, Sine-Wave FOC

> **Revision B (2026-12-09):** values updated after the second design review. If any number still differs, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15
Status: Internal draft. **Schematic passes KiCad ERC (0 errors, 0 warnings). Starter PCB has all parts placed and inner planes poured, but is not routed. Not built, not tested.** A power-electronics engineer must review the schematic and route and review the PCB. Then the board must be bench-tested with a current-limited supply before it ever sees a battery.

## 1. Specification

| Item | Value |
|---|---|
| Battery (default) | 72 V: 24S LiFePO4, 67.2 to 87.6 V (absolute max 96 V, hardware trip) |
| Battery (option) | 60 V: 20S LiFePO4, 56.0 to 73.0 V. Same board, chosen by a saved setting (section 1.1) |
| Battery current | 55 A max (sport), 42 A (normal), 30 A (eco); regen 15 A |
| Phase current | 225 A peak (159 A rms) for 60 s; 118 A peak (83 A rms) for 18 min; 52 A peak continuous |
| Control | Field-oriented control, hall sensors, 16 kHz centre-aligned PWM, 1.0 us dead time |
| Features | 3 speed modes, reverse (6 km/h), park mode, cruise, regen (EBS) on brake, side-stand cut-off, anti-theft lock, high and low brake inputs, one-wire display, speed pulse, config port, CAN (hardware only) |
| Protection | Hardware OC (+289 / -273 A, all phases, both directions; 1 us filtered copy of each current signal) and bus OV (96 V) on comparators straight to the timer break input. Firmware: phase and battery current limits, OV/UV, FET and motor temperature derate, motor thermal model, stall limit, throttle fault, hall fault, watchdog |
| Efficiency | about 99 % at cruise [C] |
| Enclosure | Finned 6063 aluminum extrusion 260 x 225 x 72 mm (272 x 225 x 87 over fins and glands), IP65 with glands |

### 1.1 Battery pack setting

One firmware supports both packs. New controllers, and controllers updated from older firmware, start as 72 V.

| Firmware limit | Per cell | 72 V (24S) | 60 V (20S) |
|---|---|---|---|
| Undervoltage stop | 2.80 V | 67.2 V | 56.0 V |
| Undervoltage derate starts | 2.917 V | 70.0 V | 58.3 V |
| Regen starts to fade | 3.583 V | 86.0 V | 71.7 V |
| Regen off | 3.729 V | 89.5 V | 74.6 V |
| Overvoltage stop | 3.833 V | 92.0 V | 76.7 V |

- **Set it** on the config port: `pack 60` or `pack 72`. The command saves at once. `pack` or `status` shows the setting.
- **When:** at standstill in PARK. It is also accepted in FAULT when bus voltage is the only fault, because a 60 V pack on a new controller shows undervoltage.
- **Not guessed:** between 67.2 V and 74.6 V the pack could be a nearly full 60 V or a nearly empty 72 V. The command then warns you to check the pack label (`pack_check=1`). A wrong setting in this range is not detected, and only the BMS protects the pack (OI-37).
- **Refused:** a pack that cannot give the measured voltage.
- **Drive blocked (F_PACK, 16384):** the saved value is unknown, or the bus is above 74.6 V at rest on the 60 V setting.
- **The 96 V hardware trip protects the board, not a 60 V pack** (4.8 V per cell). That pack relies on the firmware limits and its BMS (OI-37).
- **Other cell counts** (for example 19S): change `CELLS_SERIES_60V` in `calc/params.py`, then run `calc/pack_performance.py`, `calc/phase5_controller.py` and `make -C firmware params`. A controller saved with the old count then blocks drive until the pack is chosen again.

**No schematic change is needed for 60 V** (`calc/out/phase5_report.txt` section 6):

| Check at 60 V | Result |
|---|---|
| 15 V supply | Starts by 45.6 V and runs down to 42.4 V (worst case), at least 10 V below the 56 V cutoff. Gate drive stays at 15 V |
| Voltage reading | 27 mV per count. The 2.3 V derate band is 84 counts |
| MOSFETs | Within 3 C of the 72 V case; hottest 112 C (limit 135 C) |
| Capacitor ripple | 97 A rms at peak torque (72 V: 93 A), 1.69x inside the listed rating for 60 s |
| Connect inrush | Lower: 1.6 J against 2.3 J |

## 2. Architecture

```
B+ ──┬── 6 x 100 uF 450 V film (KEMET C4AQGBW6100P3MK) + 9 x 1 uF 250 V MLCC (no electrolytics)
     │
     ├── 3 half bridges, each 4 + 4 x IPB048N15N5 (150 V, 4.8 mOhm, D2PAK)
     │      driven by UCC27712 (bootstrap); per FET 4.7 ohm on, 1 ohm + MBR0540 off, 10 nF gate-source
     │      low-side 2 x 0.5 mOhm 4-terminal shunts in parallel -> 1 k / 220 pF -> STM32G431 internal PGA x16
     │
KSI ─┴── S1M -> 10 ohm -> SMBJ90A -> LM5169 (15 V) -> TPS560430 (5 V) -> TLV75533 (3.3 V)

STM32G431CBT6 @ 170 MHz (8 MHz crystal)
  TIM1 PWM + BKIN  <── 2 x LM339 window comparators (I_U, I_V, I_W +289/-273 A via 1 k / 1 nF, VBUS 96 V)
  ADC1/ADC2 injected on TIM1 CC4 (counter peak, low sides on)
  Halls on EXTI, NTCs, throttle, speed selector on ADC
  USART3 one-wire display, USART2 config, FDCAN1 + TCAN1042V
```

## 3. Calculated performance (`calc/phase5_controller.py`, Tamb 50 C) [C]

| Case | Phase current | Loss | FET junction |
|---|---|---|---|
| Cruise 60 km/h two up (continuous) | 37 A rms | 23 W | 63 C |
| 10 % grade (18 min) | 83 A rms | 68 W | 87 C |
| Peak torque (60 s) | 159 A rms | 178 W | 93 C |
| Stall at peak current (5 s) | 159 A rms | 505 W | 126 C |

DC-link ripple: 52 A rms on the long grade and 93 A rms at peak (60 s). The capacitor bank is rated 96 A rms: margin at peak is only 1.03x, acceptable for 60 s because of thermal mass. Measure capacitor temperature on the first board.

Hardware OC trip is at +289 / -273 A (design value 280 A; the 31.6 k bias divider scales the signal by 0.969), inside the ±426 A measurement range. Firmware trip 259 A, current limit 225 A. The shunts are low side, so at 95 % duty a trip is seen in the next low-side window (3.1 us): worst current at trip about 325 A, well inside the magnet demag limit (856 A) and FET pulse rating. A short from B+ to a phase with the high FET on bypasses the shunts and is cleared by the main fuse.

## 4. Connector pinout

**J3 main harness (16-pin):**

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | KSI (key, battery voltage) | 9 | Reverse switch |
| 2 | GND | 10 | P (park) button |
| 3 | +5 V sensor supply (PTC 0.1 A) | 11 | Cruise button |
| 4 | Throttle signal | 12 | Side stand switch |
| 5 | Brake low (to ground) | 13 | Anti-theft input |
| 6 | Brake high (12 V) | 14 | Speed pulse out |
| 7 | Speed switch L | 15 | Display one-wire |
| 8 | Speed switch H | 16 | GND |

**J5 motor sensors:** 1 +5 V, 2 GND, 3 hall A, 4 hall B, 5 hall C, 6 NTC.

**Other connectors:**
- J6 config (JST-GH): 3.3 V, TX, RX, GND.
- J7 CAN: CANH, CANL, GND.
- J4 SWD: 3.3 V, SWDIO, SWCLK, NRST, GND.

## 5. PCB layout rules (mandatory for the layout engineer)

1. **Board:** 4 layers, 2 oz (70 um) copper on all layers, 1.6 mm FR4 with Tg 170 or higher. Size 240 x 205 mm in the starter placement.
2. **Power loop:** each half bridge (high FET, low FET, shunt, 1 uF MLCCs) is a tight loop under 15 nH. Put the 1 uF 250 V MLCCs directly across each leg's VBAT and shunt return. Place the film capacitors next to the bridges along the bus.
3. **Current paths:** B+, B- and the three phases carry up to 159 A rms (60 s). Use all four layers in parallel plus soldered copper bus bars (2 x 6 mm or wider). Target a 30 K rise at 90 A rms (IPC-2152). Phase lugs are M6 studs pressed into the board or onto the bus bars.
4. **Shunt Kelvin sensing:** route S+ and S- as a differential pair straight from the shunt pads to the RC filter at the MCU. The internal PGA is single-ended (it measures against MCU ground), so every 1 mV of ground drop between a shunt and the MCU reads as about 4 A (OI-23). Put the three shunt low ends on one short, wide common bar at the bulk-capacitor return, tie MCU ground to that bar at ONE point, and keep all phase and battery current out of the path between that point and the MCU.
5. **Grounds:** use one ground with a star point at the shunts. The logic ground plane (layer 2) must not carry phase current. Keep the gate-driver COM return short to the low-side source and shunt node.
6. **Gate loops:** put the drivers within 20 mm of their FETs, route HO/HS and LO/COM as pairs, and place a gate resistor at each FET gate.
7. **Thermal:** each D2PAK tab gets at least 40 thermal vias (0.3 mm, filled or tented) to a bottom copper pad. The bottom is pressed onto the aluminum case through a 1.5 W/mK or better gap pad (insulating, 3 kV). Clamp bars over the FETs. Place the FET NTC (Murata NCP18) between the low-side FETs.
8. **Creepage and clearance:** 100 V working. Keep 1.5 mm or more between B+ and logic nets (IPC-2221B), and 2 mm or more at connectors.
9. **Analog:** keep VREF+/VDDA filtered, with the current-amplifier inputs away from switch nodes. Shield the PGA input traces with ground on both sides. The ADC path filter is 1 k / 220 pF (0.21 us, so it settles in the short low-side window at high duty). The comparator path has its own 1 k / 1 nF after the amplifier output (IU_CMP, IV_CMP, IW_CMP), which keeps diode-recovery spikes from tripping the break.
10. **Test points:** all supplies, the six gates, three current-amp outputs, the three comparator filter nodes (IU_CMP, IV_CMP, IW_CMP, used by the trip test), BKIN, KSI, SWD (Tag-Connect TC2030 footprint).
11. **Conformal coating** over everything except connectors and the thermal interface.

## 6. Design decisions

| Decision | Reason |
|---|---|
| 4 FETs per switch (24 total) | Needed for 225 A peak: 3 FETs reach Tj 163 C at stall. 4 FETs keep every case under the 135 C design limit |
| 1.0 us dead time, 10 nF extra gate-source capacitance | SPICE with the real UCC27712 strength (1.8 A / 2.8 A): 500 ns gave negative margin. 10 nF holds the off FET at 2.0 V during the opposite edge (Vth 3.8 V) and gives 265 ns dead-time margin |
| 150 V MOSFETs, 160 V/600 V capacitors, 120 V buck | 87.6 V bus plus regen and ringing. 100 V parts have too little margin |
| Low-side shunts with the MCU's internal PGA | The ±250 A hall current sensor (ACS772) is only offered in an 85 C grade, which is too low for the controller enclosure. Shunts are cheaper and accurate |
| External comparators to TIM1 BKIN | Overcurrent and overvoltage trip without any CPU involvement. The timer break is a hardware path, and its configuration is locked after start-up |
| No internal pre-charge or reverse-polarity MOSFETs | Cost. An anti-spark connector plus a keyed connector plus the 80 A fuse cover connect inrush and reverse connection (the fuse clears through the FET body diodes). An electronic pre-charge stage can be added later if required |
| Custom firmware, not VESC | GPL licence conflict with a closed commercial product |

## 7. Items the reviewing engineer must check (open)

1. LM5169 RT resistor value (pinout and the 1.2 V reference are now confirmed from the datasheet).
2. STM32G431CBT6 alternate functions (TIM1 CH3N on PB15 = AF4?, BKIN on PB12) and ADC channel numbers. Check against ST DS12589. **All 48 pin numbers match the KiCad library symbol.**
3. UCC27712 has a newer TI version with a different pinout. Confirm the orderable part matches the pinout used (LI 1, HI 2, VDD 3, COM 4, LO 5, HS 6, HO 7, HB 8).
4. IPB048N15N5 Qg, Qgd and Qrr from the Infineon datasheet. The switching-loss estimate uses Qg 80 nC and Qrr 166 nC [A]. Check minimum Vth at 125 C: the dead-time check assumes 2.5 V.
5. DC-link film part C4AQGBW6100P3MK: confirm the 27.4 A rms rating conditions and the 4-lead footprint (52.5 x 20.3 mm pitch assumed) against the KEMET drawing.
6. Thermal-via resistance assumption (5 K/W FET to case, review 3) and the 2 s pad/via time constant. Measure on the first board. Also measure the UCC27712 case temperature (about 0.37 W, limit 125 C).

## 8. Files

| File | Content |
|---|---|
| `kicad/gen_schematic.py` | Circuit source (Python): components, values, MPNs, nets |
| `kicad/cd70_ctrl.kicad_sch` | Generated schematic (open in KiCad 8 or newer) |
| `kicad/cd70_ctrl.kicad_pcb`, `kicad/gen_pcb.py` | Starter PCB (placed, inner planes, not routed) and its generator (run with KiCad's Python) |
| `kicad/erc_report.txt`, `kicad/drc_report.txt`, `kicad/board_preview.png` | KiCad check reports and placement preview |
| `kicad/cd70_ctrl.kicad_sym` | Symbol library |
| `kicad/bom_controller.csv` | Grouped BOM with MPNs |
| `kicad/netlist_source.json` | Component and net list for scripts |
| `../calc/phase5_controller.py` | Loss, thermal, ripple, sensing and protection calculations |
| `../integration/out/controller_case.step` | Enclosure |

## 9. Verification status

See `docs/phase5-controller.md` for the ERC result and PCB status.
