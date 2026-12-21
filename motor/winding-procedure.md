# Stator Winding Procedure: 36 Slots / 32 Poles

Date: 2026-11-15 (Rev B numbers 2026-12-09)
Status: Internal draft. Prove it on the first 5 prototype stators before release to production.
Data source: `calc/out/phase2_design.json`. Diagram: `motor/cad/out/winding_diagram.png`. Coil table: `motor/cad/out/winding_table.csv`.

## 1. Winding data

| Item | Value |
|---|---|
| Stator | 36 teeth, OD 244.0 mm, stack 46 mm |
| Winding | Double-layer tooth coils (one coil around each tooth), star connection |
| Paths | 2 parallel paths per phase, 6 coils in series per path |
| Turns per coil | **8** (Rev B. Nine turns will NOT fit: fill about 45 %) |
| Conductor | **9 strands in hand of 0.75 mm bare** enamelled copper, grade 2, class H (200 C), polyester-imide / polyamide-imide overcoat. Laid flat, not twisted |
| Copper area per turn | 3.98 mm2 |
| Copper fill target | 0.40 (do not exceed: the coil will not fit the slot) |
| Phase resistance target | 14.0 mOhm at 20 C per phase (28.0 mOhm line-line) +-5 %, after connecting the parallel paths |
| Copper per stator | about 1.58 kg including end turns (plus about 0.15 kg leads) |

## 2. Insulation system (class H, 180 C)

| Item | Prototype | Production (1,000 per month) |
|---|---|---|
| Slot insulation | Nomex 410 (or DMD 0.25 mm) slot liners with 3 mm cuffs at both ends | Epoxy powder coating of the stator stack, 0.3 to 0.5 mm, fluidized bed |
| End insulation | PA66-GF30 insulating end caps on both stack faces | Same, or included in the powder coat |
| Phase separator | Nomex 0.13 mm strip between the two coil sides in each slot | Same |
| Lead sleeving | Silicone fibreglass sleeving, 200 C | Same |
| Phase leads | 3 x PTFE 10 AWG, 260 C (M22759/12-10 or equal, OD 4.1 mm max), 1.0 m long, through the axle | Same |
| Impregnation | Vacuum dip in class H polyester-imide varnish, cure per varnish datasheet | VPI or trickle impregnation with class H resin |
| Temperature sensor | 10 kOhm glass NTC (B 3950 K, rated 200 C or more; not a KTY84), bonded into the cable-side end turn of tooth 1 before varnish | Same |

## 3. Coil direction convention

- View each tooth **from outside, looking at the tooth tip** (radially inward).
- **CW** = the wire goes clockwise around the tooth, starting from the lead on the cable side.
- A **group** is 3 adjacent teeth wound continuously without cutting the wire: **CCW, CW, CCW**.

## 4. Coil order

| Path | Terminal | Teeth in order (direction) | End |
|---|---|---|---|
| A1 | A | 36 CCW, 1 CW, 2 CCW, then jumper to 9 CCW, 10 CW, 11 CCW | Star |
| A2 | A | 18 CCW, 19 CW, 20 CCW, then jumper to 27 CCW, 28 CW, 29 CCW | Star |
| B1 | B | 6 CCW, 7 CW, 8 CCW, then jumper to 15 CCW, 16 CW, 17 CCW | Star |
| B2 | B | 24 CCW, 25 CW, 26 CCW, then jumper to 33 CCW, 34 CW, 35 CCW | Star |
| C1 | C | 3 CCW, 4 CW, 5 CCW, then jumper to 12 CCW, 13 CW, 14 CCW | Star |
| C2 | C | 21 CCW, 22 CW, 23 CCW, then jumper to 30 CCW, 31 CW, 32 CCW | Star |

Tooth 1 is the tooth centred on the keyway at 0 degrees (the keyway nearest the cable exit). Mark it with paint on the stack before winding.

## 5. Steps

1. **Inspect the stack.** Check burrs (0.03 mm max), the insulation coat and lamination alignment. Mark tooth 1.
2. **Insulate.** Fit the end caps and slot liners (prototype), or check the powder-coat thickness and do a 1,500 V hipot on the bare coated stack (production).
3. **Prepare wire.** Take 9 strands from the tensioner rack at equal tension (about 10 N per strand for 0.75 mm). Keep them parallel; do not twist.
4. **Wind group 1 of path A1.** Leave a 300 mm lead (start A1) on the cable side. Wind tooth 36: 8 turns CCW, then tooth 1: 8 turns CW, then tooth 2: 8 turns CCW. Lay each layer neatly from the tooth root outward. Keep the coil inside the half-slot: it must not cross the slot centre line.
5. **Jumper.** Route the wire along the cable-side end face, in silicone sleeving, to tooth 9. Wind group 2 (9, 10, 11). Leave a 150 mm lead for the star point.
6. **Repeat** for paths A2, B1, B2, C1, C2 in the order of section 4.
7. **Check each coil while winding.** Count turns (a needle machine counter, or tally by hand). One wrong turn changes resistance by 1 percent and causes circulating current between the paths.
8. **Fit separators and wedges.** Insert phase separators between coil sides. Fit slot top wedges if used (slot opening 3.5 mm).
9. **Bond the NTC** into the tooth 1 end turn on the cable side with high-temperature epoxy. Route its leads with the hall cable.
10. **Connect.**
    - Strip enamel chemically or thermally. Do not scrape.
    - Join the two A paths to the A lead, the two B paths to B, and the two C paths to C, using crimp ferrules plus solder or TIG fusing. Use the PTFE 10 AWG leads (260 C); they must pass the 13 mm axle bore together with the sensor cable (OD 5.0 mm max).
    - Join all six path ends at the star point with a crimped and soldered ferrule. Insulate with sleeving and tie down.
11. **Electrical test before varnish** (section 6).
12. **Impregnate** by vacuum dip, drain, and cure.
13. **Fit the hall PCB** on the cable-side stack face, with the sensor tabs in the slot openings after teeth 1, 4 and 7. Bond with epoxy.
14. **Final electrical test** (section 6), then mark the stator serial number.

## 6. Stator test limits

| Test | Limit |
|---|---|
| Phase resistance at 20 C (correct for temperature) | 14.0 mOhm +-5 % (13.3 to 14.7). Phase-to-phase imbalance under 2 %. Measure with a 4-wire milliohm meter |
| Path balance | Measure each path before the parallel joint: within 2 % of each other |
| Insulation resistance at 500 V DC, winding to stack | Over 100 MOhm |
| Hipot, winding to stack | 1,500 V AC for 60 s (or 1,800 V for 1 s in production), leakage under 5 mA |
| Surge (impulse) test | 1,500 V, waveform match between phases (detects turn-to-turn shorts) |
| Inductance at 1 kHz | Record. Expected about 79 uH per phase in the assembled motor (+-30 %) (confirm on prototypes, then set limits) |
| NTC resistance | Within 3 % of its datasheet value at the measured temperature |
| Halls (after assembly) | All three switch, 120 degrees apart (checked in the motor end-of-line test) |
