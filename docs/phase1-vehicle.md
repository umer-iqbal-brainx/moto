# Phase 1: Vehicle Dynamics and Frozen Targets

> **Revision B (2026-12-09):** several values in this file were changed by the market research, FEA, SPICE and firmware simulation. Where numbers differ, `docs/revB-design-and-verification.md` is correct.

Date: 2026-11-15 (updated after Phase 4 CAD mass check)
Status: Internal draft. Requires review by a qualified engineer.
Source of every number: `calc/phase1_vehicle.py` (inputs in `calc/params.py`). Full output: `calc/out/phase1_report.txt`. Plot: `calc/out/phase1_power_speed.png`.

## 1. Mass budget [C from A]

| Item | kg |
|---|---|
| CD 70 dry weight [S] | 82.0 |
| Engine, exhaust, chain, stock rear wheel, lead-acid battery removed [A] | -37.5 |
| Motor wheel with 3.00-17 tire (Phase 4 CAD: 16.7 kg motor wheel + 3.2 kg tire and tube) | +20.0 |
| Battery with box, controller, DC-DC, harness, brackets [A] | +32.0 |
| **EV curb mass** | **96.5** |
| Gross, one rider (75 kg) | 171.5 |
| Gross, two up (180 kg) | 276.5 |

Replace the assumed weights with measurements F1 to F4.

## 2. Safety finding: the stock rear tire is overloaded

Static rear axle load with two riders: **190 kg** [C]. Selection rule: at least 5 % reserve over the static load.

| Rear tire | Typical load index [A] | Capacity | Result |
|---|---|---|---|
| 2.50-17 4 PR (stock) | 38 | 132 kg | **Overloaded, 144 %** |
| 2.75-17 6 PR | 47 | 175 kg | Overloaded, 108 % |
| 90/90-17 reinforced | 49 | 185 kg | Overloaded, 102 % |
| 3.00-17 6 PR | 50 | 190 kg | No reserve, 100 % |
| **3.00-17 8 PR** | **52** | **200 kg** | **OK, 95 %** |

**Decision (D2): 3.00-17 8 PR (LI 52 or higher) on a 1.85 x 17 cast rim.** Load indexes are typical values. Confirm the real load index with a local tire maker and check that 8 PR is available in this size. Also:
- Check that the wider tire clears the swingarm and mudguard (measurements A2, A10).
- State a **maximum gross vehicle weight of 275 kg** in the owner's manual.

Loaded rolling radius: 283 mm. It is used everywhere below.

## 3. Road load (flat, no wind) [C]

| Speed | Solo wheel power | Two-up wheel power |
|---|---|---|
| 40 km/h | 0.74 kW | 0.99 kW |
| 50 km/h | 1.24 kW | 1.61 kW |
| 60 km/h | 1.95 kW | **2.48 kW** |

The **1500 W nameplate** holds **48 km/h two up** and **54 km/h solo** on a flat road. Holding 60 km/h two up needs 2.5 kW continuous, so the motor is thermally sized for that (OI-06).

## 4. Frozen targets

| Target | Value | How set |
|---|---|---|
| Wheel speed at 60 km/h | 562 rpm | [C] |
| Continuous thermal rating | **2.5 kW at 562 rpm (42 Nm)**, 50 C ambient | [C] two-up cruise |
| Nameplate | 1500 W | [D] market label |
| Peak torque | **145 Nm** | [C] start on 12 % or hold 15 % two up, +10 % |
| Peak output | 3.0 kW (constant torque to 21 km/h) | [D] |
| Ke (phase peak) | 0.564 V/(rad/s) target | [C] 60 km/h reachable at 72 V loaded pack without field weakening |
| No-load speed | 751 rpm at 76.8 V (80 km/h) | [C] top speed is a firmware limit |
| Uncontrolled-regen speed | 91 km/h | [C] back-EMF equals full pack above this |
| Battery current limit | **55 A** | [C] |
| BMS rating | **60 A continuous, 90 A for 10 s minimum** | [C] (earlier 50 A figure was too low) |

## 5. Performance [C]

| Case | Solo | Two up |
|---|---|---|
| 0 to 40 km/h | 5.3 s | 9.1 s |
| 0 to 60 km/h | 13.8 s | 28.7 s |
| Climb speed at 2.5 kW: 6 % / 10 % / 15 % | | 37 / 27 / 20 km/h |

## 6. Range (30 Ah, 2,074 Wh usable, new pack) [C]

| Riding | Solo | Two up |
|---|---|---|
| City cycle (average 24 km/h) | 71 to 75 km | 50 to 53 km |
| Steady 50 km/h | 70 km | 54 km |
| Steady 60 km/h | 54 km | **42 km** |

The earlier "about 60 km" figure is optimistic. With two riders it is about 50 km in the city and 42 km at a steady 60 km/h. For more range, use a 40 Ah pack (about +33 %).

## 7. Exit check

| Item | Status |
|---|---|
| Torque, speed, power and current targets frozen | Done (`calc/out/phase1_targets.json`) |
| Rear tire decision | 3.00-17 8 PR, pending availability and clearance check |
