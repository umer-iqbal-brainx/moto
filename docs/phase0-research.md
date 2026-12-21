# Phase 0: Research Report

Date: 2026-11-15
Status: Internal draft. Requires review by a qualified engineer.

Labels used: **[S]** sourced (link given), **[C]** calculated, **[A]** assumed, **[M]** must be measured on a real bike.

---

## 1. Honda CD 70 (Atlas Honda, Pakistan): what is confirmed

| Item | Value | Label | Source |
|---|---|---|---|
| Dry weight | 82 kg | [S] | Atlas Honda official product page [1] |
| Front tire | 2.25-17 (4 PR) | [S] | [1] |
| Rear tire | 2.50-17 (4 PR) | [S] | [1] |
| Overall L x W x H | 1897 x 751 x 1014 mm | [S] | [1] |
| Ground clearance | 136 mm | [S] | [1] |
| Frame | Backbone type | [S] | [1] |
| Starting | Kick start only (no starter motor) | [S] | [1] |
| Fuel tank | 8.5 L | [S] | [1] |
| Wheelbase | 1206 mm | [S] secondary | Atlas spec quoted by third-party listing [2]. Not on the official page |
| Brakes | Drum front and rear | [S] | [2] |
| Rear brake shoe | Same part fits CD 70 front, CD 70 rear and CG 125 rear | [S] | Atlas Honda genuine parts page [3] |
| Rear drum diameter | 110 mm (shoe listed as 110 x 22 mm) | [S] weak | One Chinese vendor listing [4]. Foreign databases say 130 mm, which looks like a different market model. **[M]** |
| Rear rim | 17 x 1.40, 36 hole | [S] weak | Aftermarket listings [5]. One listing says 1.60 x 17. **[M]** |
| Rear spokes | 36, about 3.2 mm diameter | [S] weak | Aftermarket listing [5] |

## 2. CD 70: not found online (must be measured)

These are the values that decide whether the motor fits. No reliable public source exists. See `docs/measure-list.md`.

- Swingarm inner width at the axle (dropout spacing). **This is the most important unknown.**
- Rear axle diameter and thread.
- Electrical system voltage (6 V or 12 V) and whether lights run on AC from the magneto. **Important:** once the engine is removed the magneto is gone, so every light, the horn and the indicators must run from the new 72 V to 12 V converter. If the bike uses 6 V bulbs, they must be replaced.
- Rear shock rating, drum diameter, rim width (confirm the weak values above).

## 3. Existing CD 70 hub motor kits in Pakistan

| Finding | Label | Source |
|---|---|---|
| Kits sold for CD 70 and 125 cc bikes: BLDC hub motor, about 244 mm motor diameter, 17 inch rim, 1500 W, 48 to 60 V, drum brake | [S] seller claim, unverified | [6] |
| Seller lists 800 W to 3000 W motors for CD 70, GS 150, CG 125, YBR 125, with drum or disc | [S] seller claim | [7] |
| Hybrid kits (engine kept, rear hub motor added) shown at the Pakistan EV Expo, Lahore | [S] | [8] [9] |

Takeaway: a hub motor of about 244 mm diameter with a drum brake is already being fitted to CD 70 rear swingarms in Pakistan. That is good evidence the fit is possible. It does not tell us the width limit, so measurement is still needed.

## 4. Benchmark: Wuxi Yuma Power (YMMOTOR), 17 inch hub motor

### 4.1 Official product page ("17 Inch 1.6 Hub Motor, Drum") [10]

| Item | Value |
|---|---|
| Rated power | 1500 to 3000 W (family range) |
| Rated voltage | 48 to 96 V |
| Rated speed | 40 to 75 km/h |
| Efficiency | 90 percent or better |
| Peak torque | 100 to 150 Nm |
| Rim width | 55 mm |
| Brake | Drum |
| Protection | IP67 |
| Cooling | Air |
| Sensor | Hall |

### 4.2 Marketplace listings (Alibaba, Made-in-China) [11] [12] [13] [14]

Listings disagree with each other. Treat as indicative only.

| Item | Values seen |
|---|---|
| Model numbers | YM-HY-171500, YM-HY-173000 |
| Peak torque | 120 to 140 Nm, 128 to 135 Nm, 150 to 160 Nm |
| Rated speed | 750 rpm, 950 rpm (62 to 85 km/h claimed) |
| Magnet height (stack length) | 30, 35, 40 mm by power level |
| Poles | "24 pole pairs" and "28 poles" both appear |
| Dropout width | 200 to 220 mm (wide-rim variants) |
| Ingress | IP67 mostly, one listing IP65 |
| Certification marks | CCC, CE, ISO 9001 claimed |

Listing prices exist but are left out here, as the brief sets no cost target yet.

### 4.3 What the benchmark tells us

1. **Our torque target (120 Nm peak) sits in the middle of the market.** YMMOTOR's 100 to 160 Nm range for this class confirms it.
2. **Magnet stack of 30 to 40 mm** is the market norm for 1500 to 3000 W in this frame size. It is a useful starting point for Phase 2. Our sustained 2.5 kW requirement points to the 35 to 40 mm end.
3. **Rated speeds of 750 to 950 rpm are higher than our target (about 640 to 680 rpm no-load).** The market tunes these motors for high top speed, which costs low-speed torque per amp. Our lower Kv suits two-up riding and hills better. Recheck in Phase 1.
4. **Construction (observed in product photos [10]):** YMMOTOR 17 inch units are an **integrated cast-alloy wheel**: the motor shell and a 5 or 6 spoke rim are one casting, with no wire spokes. This affects our design choice (see decision D1 below).
5. **Efficiency claims of 90 percent or more** are peak-point marketing figures. We will report our efficiency at the actual cruise point.

## 5. Decisions needed from you

### D1. Wheel construction (affects tooling)

| Option | What it means | Good | Bad |
|---|---|---|---|
| **A. Spoked** | Motor shell has spoke flanges; laced to the stock 17 x 1.40 rim | Cheaper tooling. Uses stock or common rims. Looks stock | Lacing 1,000 wheels a month is labor heavy. The large hub needs short, heavy spokes. Stock 1.40 rim limits tire size |
| **B. Integrated cast wheel** (like YMMOTOR) | Motor side shell and rim are one aluminum die casting | No lacing. Fast assembly at 1,000 a month. Rim width can be chosen (1.60 or 1.85) for a stronger tire. Stiffer and better sealed | Higher die cost up front. Rim damage means replacing the shell |

**Recommendation: B** for a 1,000 per month production run. A is acceptable for the first prototypes while the die is being made.

**Decision (user, 2026-11-15): B, integrated cast wheel.**

### D2. Rear tire (decide after Phase 1)

The stock 2.50-17 4 PR was chosen for a light 70 cc bike. With a battery, a hub motor and two riders, the rear tire load rises. Phase 1 will calculate the rear axle load. If it exceeds the tire rating, the fix is a 2.75-17 6 PR tire on a 1.60 or 1.85 rim, which works best with option B.

## 6. Phase 0 exit check

| Exit item | Status |
|---|---|
| Table of values with sources | Done (sections 1, 3, 4) |
| "Measure this" list for the user | Done (`docs/measure-list.md`) |
| Fit-critical dimensions confirmed | **Not done.** Swingarm width, axle diameter and drum diameter are not available online. Phase 4 (CAD) cannot be frozen until they are measured |

Phases 1 to 3 (vehicle dynamics, electromagnetic, thermal) can proceed on estimates while the measurements are taken.

## Sources

1. Atlas Honda, CD70 product page: https://www.atlashonda.com.pk/product/cd-70-black/
2. Bikes4Sale, Honda CD 70 specifications: https://www.bikes4sale.com/details/honda/cd-70/
3. Atlas Honda, Brake Shoe Front and Rear CD70 and Rear CG125: https://www.atlashonda.com.pk/product/brake-shoe-front-rear-cd70-rear-cg125/
4. Made-in-China, CD70 brake shoe listings: https://www.made-in-china.com/products-search/hot-china-products/Motorcycle_Brake_Shoe_Cd70.html
5. eBay, CD50/CD65/CD70 rim 17 x 1.40 36 hole: https://www.ebay.com/itm/152788575452 ; Amazon spoke set: https://us.amazon.com/NICECNC-36Pcs-Spokes-Nipples-Compatible/dp/B0DQ7KK1Y8
6. DND, Electric Bike Kit in Pakistan: https://dnd.com.pk/electric-bike-kit-in-pakistan/270820/
7. Electrobes, hub motor listings: https://electrobes.com/product/48-60-72v-1500w-brushless-electric-bike-hub-motor-e-bike-bldc-motor/
8. Autopower, CD70 hybrid upgrade: https://autopower.com.pk/cd70-hybrid-upgrade/
9. Gari.pk, Convert your Honda CD70 into hybrid: https://www.gari.pk/news/convert-your-honda-cd70-into-hybrid-electric-bike-5254/
10. YMMOTOR, 17 Inch 1.6 Hub Motor, Drum: https://www.ymmotor-e.com/moto/17-inch-1-6-hub-motor-drum/
11. Alibaba, YM 17 inch 1500 W 72 V: https://www.alibaba.com/product-detail/YM-17-inch-1500W-72V-high_1600288302279.html
12. Alibaba, Yuma 17 inch 1500 W 72 V: https://www.alibaba.com/product-detail/yuma-motor-17-inch-1500W-72v-1600330993743.html
13. Alibaba, 17 inch 1500 W 72 V hub: https://www.alibaba.com/product-detail/17-Inch-1500W-72-Volt-Hub_62014327700.html
14. Made-in-China, YM 17 inch 1500 W/3000 W 72 V kit: https://yumamotor.en.made-in-china.com/product/oxwUJdrgskRQ/China-Ym-Motor-17-Inch1500W-3000W-72V-Motorcycle-Electric-Motor-BLDC-Hub-Motor-Conversion-Kit.html
