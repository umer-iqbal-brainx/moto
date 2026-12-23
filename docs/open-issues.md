# Open Issues

Updated: 2026-11-16 (final review)

| ID | Issue | Impact | Owner | Status |
|---|---|---|---|---|
| OI-01 | Swingarm width unknown (published nowhere; estimate 125 to 145 mm) | High | Design | **Closed (Rev B):** new swingarm rear section re-using the stock pivot tube and shock brackets (CD70EV-201); no measurement needed |
| OI-02 | Rear drum diameter 110 mm (vendor) vs 130 mm (databases) | Medium: drum liner and brake cover | User to measure (B1) | Open |
| OI-03 | Electrical system 6 V or 12 V; lights on magneto AC | Medium: all lighting moves to the DC-DC; bulbs may change | User to check (E1 to E4) | Open |
| OI-04 | Wheel construction | | User | Closed 2026-11-15: integrated cast wheel |
| OI-05 | Rear tire overloaded with stock 2.50-17 | High: safety | Phase 1 | Closed in design: 3.00-17 8 PR LI 52. **Availability in Pakistan to confirm** |
| OI-06 | 1500 W nameplate vs 2.5 kW needed for 60 km/h two up | High | Phases 1 and 3 | Closed in design: thermally rated for 2.5 kW continuous; grade time limit 13.5 min |
| OI-07 | YMMOTOR marketplace specs disagree | Low | | Noted |
| OI-08 | Regulatory: registration of converted vehicle, EDB / PSQCA requirements | Unknown | User to confirm locally | Open |
| OI-09 | Motor FEA | High | Design | **Closed (Rev B):** own 2D nonlinear FEA (`calc/fea/fea_motor.py`): flux within 0.5 %, 169 Nm at 225 A, cogging 0.11 Nm. Magnet eddy loss not yet computed (2D static) |
| OI-10 | Cast wheel strength: ISO 8644 tests and supplier FEA | High: safety | Casting supplier plus engineer | Open |
| OI-11 | Controller PCB not routed: all 336 parts placed, ERC 0/0, DRC clean except unrouted. Autorouter blocked by this environment's permission policy. Shunt land pattern to check against the Bourns drawing | High | PCB layout technician | Open |
| OI-12 | Firmware never run on hardware (passes closed-loop simulation, 444 unit checks and the main.c host test). ADC channel numbers and injected trigger code to confirm against DS12589 / RM0440 at first power-up | High | Bench test | Open |
| OI-13 | Display protocol: generic frame only; must match the chosen cluster | Medium | Firmware plus purchasing | Open |
| OI-14 | Film capacitor C4AE is NRND. Confirm the C4AQ ripple rating | Low | Purchasing | Open |
| OI-15 | LM5169 RT resistor value (switching frequency) to calculate from datasheet | Low | Electronics engineer | Open |
| OI-16 | Iron-loss and magnet data are typical values. Replace with the mill certificate (35W300) and supplier demag curves (N38UH) | Medium | Engineer plus suppliers | Open |
| OI-17 | Thermal model inputs (internal convection, thermal-via resistance) are estimates. Measure on the first prototype | Medium | Test engineer | Open |
| OI-18 | 28 BOM lines marked TO VERIFY | Medium | Purchasing | Open |
| OI-19 | Battery pack and BMS bought complete. Must meet 60 A continuous / 90 A 10 s, 15 A charge | Medium | Purchasing | Open |
| OI-20 | MOSFET switching checked with a datasheet-fitted SPICE model, not Infineon's official model. Confirm gate and Vds waveforms with a scope on the first board | Medium | Bench test | Open |
| OI-21 | Independent review: 18 findings | High | Design | **Closed (Rev B):** all fixed or documented, see revB section 6 |
| OI-22 | Earth (phase-to-chassis) faults not detected by low-side shunts | Low | Future revision | Open: consider a DC-link shunt |
| OI-23 | Current sensing is single-ended (internal PGA against MCU ground): 1 mV ground drop reads as about 4 A. Mitigated by the layout ground rule and an in-circuit test. A true differential front end (VINM0 pins) needs a pin-map change | Medium | Rev C / layout | Open |
| OI-24 | Phase lead temperature in the axle (PTFE 10 AWG, about 35 K above the axle at 83 A rms, estimate) | Medium | First motor test (thermocouple) | Open |
| OI-25 | Dead-time check assumes MOSFET Vth 2.5 V minimum when hot. Confirm from the IPB048N15N5 datasheet and with a scope | Medium | Bench test | Open |
| OI-26 | Second independent review: 14 findings plus 2 found during the fixes | High | Design | **Closed (Rev B):** all fixed or documented, see revB section 7 |
| OI-27 | DC-link film part C4AQGBW6100P3MK: 27.4 A rms rating conditions (frequency, temperature) and the 4-lead pitch are from distributor data; footprint is custom | High | Before PCB release | Open |
| OI-28 | Stock CD 70 brake panel: measure boss OD (d32 assumed), boss-to-lip offset (1.5 mm clearance needed), cam position vs the torque plate arm | High | Donor bike measurement | Open |
| OI-29 | Bearing end float 0.05-0.20 mm by measured-depth pressing: confirm on the first 3 motors; add selective shims if the spread is larger | Medium | First build | Open |
| OI-30 | FET-to-case 5 K/W and 2 s pad time constant are estimates; stall clamp 1 s depends on them | Medium | First board thermal test | Open |
| OI-31 | Hall ICs rated 150 C limit the winding to 150 C (grade 6.3 min before derate). Candidates rated 165-175 C junction: Melexis MLX92221, Allegro APS12205 (verify package and rating) would restore 140/160 C limits | Medium | Parts selection | Open |
| OI-32 | Third independent review: 20 findings | High | Design | **Closed (Rev B):** all fixed or documented, see revB section 8 |
| OI-36 | 60 V pack is assumed to be 20S LiFePO4 (64 V nominal, 73 V full). Some "60 V" packs are 19S. Confirm the cell count, the 73 V charger and a 20S BMS rated 70 A continuous / 90 A 10 s with the pack supplier | High | Purchasing | Open |
| OI-37 | A nearly full 60 V pack (67.2 to 74.6 V) on a controller still set to 72 V cannot be detected, and regen could then overcharge it. The reverse also cannot be detected: a nearly empty 72 V pack (below 74.6 V) on the 60 V setting can be drained to 56 V (2.33 V per cell). The 96 V hardware trip does not protect a 60 V pack. Protection is the commissioning step, labels, different charger plugs and the BMS. Test both BMS cut-offs, overvoltage and undervoltage | High: safety | Test engineer | Open |
| OI-38 | Simulation shows a battery current pulse of 1 to 3 ms when pulling away uphill at about 1 km/h: up to 67 A at 72 V and 85 A at 60 V (limit 55 A). Cause: the step in the hall start-up angle. Too short for the 80 A fuse and inside the 90 A BMS peak rating. Measure on the bench; smooth the angle hand-over if confirmed | Medium | Firmware | Open |
| OI-39 | 60 V pack: riding at 60 km/h depends on field weakening, never tested on hardware. With a low pack in 50 C air the winding settles at about 120 C, 5 K below the derate. Include both in the first motor test | Medium | Bench test | Open |
| OI-40 | Motor temperature protection when the NTC fails is calculated only (`calc/out/phase3_report.txt` section 3b, two up, 5 to 15 % climbs). NTC loose from the winding but giving a plausible reading: an independent guard model cuts power once the NTC reads more than 25 K below it. The winding then peaks at 106 to 158 C in 13 of the 15 cases. The other two, very long steady climbs that the guard does not catch (8 % at 40 C and 10 % at 5 C), reach 179 and 181 C (class H is 180 C, hall ICs 150 C). NTC open or shorted: the backup model holds the winding to 157 C or less. Limits: both models learn the air temperature at key-on, so a key-on in the cool followed by much hotter air weakens them; with a healthy sensor in cool weather the guard cuts power early on climbs of 12 % and steeper (12 % grade: 9.7 instead of 10.8 min at 25 C, 13.7 instead of 19.6 min at 5 C). Fit both models to the first motor's thermal run, repeat with the NTC lifted off the winding, and check at the stator test that the NTC follows the winding | High | Firmware plus test engineer | Open |
