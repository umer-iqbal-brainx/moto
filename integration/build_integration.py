"""Phase 7: vehicle integration CAD and wiring harness.

Outputs (integration/out/):
  controller_case.step          finned aluminum enclosure envelope
  harness_diagram.png           wiring diagram
  wire_list.csv                 every wire: from, to, gauge, colour, fuse, notes
Run: .venv/bin/python integration/build_integration.py
"""
import csv
import json
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
CAD = json.load(open(os.path.join(ROOT, "motor", "cad", "out", "cad_summary.json")))

# dropouts are part of the new swingarm weldment (integration/build_swingarm.py); the old adapter plate is withdrawn


# ------------------------------------------------------------------ controller enclosure
L, W, H = 260.0, 225.0, 72.0   # fits the 240 x 205 mm PCB (gen_pcb.py) plus walls
case = cq.Workplane("XY").box(L, W, H).translate((0, 0, H / 2))
case = case.cut(cq.Workplane("XY").box(L + 2, W - 10, H - 10).translate((0, 0, H / 2 + 2)))   # extrusion hollow, open ends
for i in range(11):                                                                           # bottom fins
    y = -W / 2 + 10 + i * (W - 20) / 10
    case = case.union(cq.Workplane("XY").box(L, 3, 15).translate((0, y, -7.5)))
end_cap = cq.Workplane("YZ").rect(W, H).extrude(6).translate((L / 2, 0, H / 2))
for i, y in enumerate((-50, -25, 0, 25, 50)):                                                 # 5 x M16 glands: B+ B- U V W
    end_cap = end_cap.cut(cq.Workplane("YZ").workplane(offset=L / 2).center(y, H / 2).circle(8.1).extrude(6))
end_cap2 = cq.Workplane("YZ").rect(W, H).extrude(6).translate((-L / 2 - 6, 0, H / 2))
end_cap2 = end_cap2.cut(cq.Workplane("YZ").workplane(offset=-L / 2 - 6).center(-30, H / 2).rect(48, 22).extrude(6))  # main harness
end_cap2 = end_cap2.cut(cq.Workplane("YZ").workplane(offset=-L / 2 - 6).center(35, H / 2).rect(20, 12).extrude(6))   # sensor
asm = cq.Assembly(name="controller_case")
asm.add(case, name="extrusion_6063T5", color=cq.Color(0.7, 0.7, 0.72))
asm.add(end_cap, name="end_cap_power", color=cq.Color(0.3, 0.3, 0.3))
asm.add(end_cap2, name="end_cap_signal", color=cq.Color(0.3, 0.3, 0.3))
asm.save(os.path.join(OUT, "controller_case.step"))

# ------------------------------------------------------------------ wire list
W_ = [
    # from, to, gauge, colour, fuse, note
    ("Battery + (BMS P+)", "Main fuse 80 A", "10 mm2 silicone", "Red", "80 A, 125 V DC, >= 3 kA: Littelfuse 0MBB080 (MBB)", "Fuse within 150 mm of the battery. NOT a MIDI/ANL (32 V DC parts)"),
    ("Main fuse 80 A", "Anti-spark connector Amass AS150 (+)", "10 mm2 silicone", "Red", "", "Anti-spark: pre-charges the 0.6 mF bus. Do not use XT90-S at 88 V"),
    ("Anti-spark connector (+)", "Controller B+ (M6 lug)", "10 mm2 silicone", "Red", "", ""),
    ("Battery - (BMS P-)", "Controller B- (M6 lug)", "10 mm2 silicone", "Black", "", ""),
    ("Controller U/V/W (M6 lugs)", "Motor leads U/V/W (8 mm bullets, heat shrink)", "10 mm2 silicone to a crimped adhesive-lined splice 250 mm outside the axle; motor side 3 x PTFE 10 AWG (M22759/12-10) through the axle", "Yellow / Green / Blue", "", "Never swap phase wires to fix direction: use the controller CLI (learn, spin, confirm / swap, save). See production/test-procedures.md section 5"),
    ("Motor sensor cable", "Controller J5 (6-pin)", "6 x 0.35 mm2 shielded", "Red 5V, Black GND, Yellow HA, Green HB, Blue HC, White NTC", "", "Shield to controller GND only"),
    ("Battery + (after main fuse)", "Key switch", "1.0 mm2", "Red/White", "2 A", "Stock CD 70 ignition switch can be reused if rated 100 V DC; otherwise replace (check)"),
    ("Key switch out", "Controller J3-1 KSI", "1.0 mm2", "Orange", "", "Controller power on"),
    ("Key switch out", "DC-DC 72/12 V enable pin (or input relay)", "1.0 mm2", "Orange", "", "Main DC-DC is off with the key off"),
    ("Battery + (after main fuse)", "DC-DC 72 V -> 12 V 10 A input", "1.5 mm2", "Red", "5 A", "NON-isolated (12 V negative = B-), 40-120 V input"),
    ("Battery + (after main fuse)", "Always-on DC-DC 72 V -> 12 V 0.5 A (alarm only)", "0.5 mm2", "Red/Green", "1 A", "Non-isolated, 40-120 V input, no-load current < 2 mA; feeds the alarm with the key off"),
    ("DC-DC 12 V out", "12 V fuse box", "2.5 mm2", "Red/Blue", "15 A", "Lights, horn, indicators, brake light"),
    ("12 V fuse box", "Headlight / tail / indicators / horn", "stock CD 70 loom", "stock", "per circuit", "Replace 6 V bulbs with 12 V LED if the bike is 6 V (E1-E4)"),
    ("Front brake lever switch + rear pedal switch", "Brake light + controller J3-6 BRK_H", "0.5 mm2", "Green/Yellow", "", "12 V when braking: brake light and regen together"),
    ("Throttle (hall, 3-wire)", "Controller J3-3 5V, J3-2 GND, J3-4 THR", "0.35 mm2", "Red, Black, Green", "", "Hall throttle 0.8-4.2 V"),
    ("3-speed switch", "Controller J3-7 SPD_L, J3-8 SPD_H, GND", "0.35 mm2", "Brown, Purple, Black", "", "Middle position = mode 2"),
    ("P (park) button", "Controller J3-10, GND", "0.35 mm2", "White", "", "Momentary, normally open"),
    ("Reverse switch", "Controller J3-9, GND", "0.35 mm2", "Grey", "", ""),
    ("Cruise button", "Controller J3-11, GND", "0.35 mm2", "Pink", "", "Momentary"),
    ("Side stand switch", "Controller J3-12, GND", "0.35 mm2", "Black/White", "", "Closed = stand down"),
    ("Alarm module lock output", "Controller J3-13 THEFT_IN", "0.35 mm2", "Blue/White", "", "Low = locked"),
    ("Display one-wire", "Controller J3-15 DISP_LINE", "0.35 mm2", "Blue", "", "Match protocol to the chosen cluster"),
    ("Speed sensor output", "Controller J3-14 SPD_OUT (optional)", "0.35 mm2", "Brown/White", "", "1 pulse per wheel revolution"),
    ("Charger port (3-pin XLR or Anderson SB50)", "BMS charge port C- / P+", "4 mm2", "Red / Black", "10 A", "LiFePO4 87.6 V charger"),
]
with open(os.path.join(OUT, "wire_list.csv"), "w", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["from", "to", "gauge", "colour", "fuse", "note"])
    wr.writerows(W_)

# ------------------------------------------------------------------ harness diagram
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(16, 10))
ax.set_xlim(0, 160); ax.set_ylim(0, 100); ax.axis("off")


def blk(x, y, w, h, text, col="#eef"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6", fc=col, ec="k", lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.5)


def wire(x0, y0, x1, y1, col, lab="", lw=2.0):
    xm = (x0 + x1) / 2
    ax.plot([x0, xm, xm, x1], [y0, y0, y1, y1], color=col, lw=lw)
    if lab:
        ax.text(xm + 0.6, (y0 + y1) / 2, lab, fontsize=7, color="k")


blk(4, 40, 22, 22, "BATTERY\n24S LiFePO4 30 Ah\n76.8 V nom / 87.6 V full\nBMS 60 A cont, 90 A 10 s", "#ffe9c6")
blk(36, 60, 12, 7, "MAIN FUSE\n80 A", "#fdd")
blk(54, 60, 14, 7, "ANTI-SPARK\nAmass AS150", "#fdd")
blk(78, 30, 30, 42, "CONTROLLER\n72 V 55 A batt / 225 A phase\nSTM32G431 FOC\n\nB+  B-   U V W\nJ3 main harness 16-pin\nJ5 motor sensors 6-pin\nJ6 config  J7 CAN", "#e6f2ff")
blk(130, 40, 24, 22, "HUB MOTOR\n17 in cast wheel\n1500 W nameplate\n2.5 kW cont / 169 Nm (FEA)\nhalls + NTC", "#e9f7e9")
blk(36, 80, 14, 7, "KEY SWITCH\n(2 A fuse)", "#f5f5f5")
blk(56, 84, 18, 8, "DC-DC 72 V -> 12 V\n10 A (5 A fuse in)", "#f5f5f5")
blk(84, 84, 30, 8, "12 V LOADS: head/tail LED, indicators,\nhorn, alarm, brake light (15 A fuse)", "#f5f5f5")
blk(36, 6, 20, 16, "HANDLEBAR\nthrottle (hall)\n3-speed, P, reverse,\ncruise, brake levers", "#f5f5f5")
blk(62, 6, 14, 10, "DISPLAY\none-wire", "#f5f5f5")
blk(82, 6, 16, 10, "SIDE STAND SW\nALARM MODULE", "#f5f5f5")
blk(4, 10, 22, 12, "CHARGER PORT\n87.6 V LFP charger\n(10 A fuse)", "#ffe9c6")

wire(26, 58, 36, 63, "red", "10 mm2")
wire(48, 63, 54, 63, "red")
wire(68, 63, 78, 63, "red", "B+ 10 mm2")
wire(26, 44, 78, 40, "black", "B- 10 mm2")
for i, (c, n) in enumerate((("gold", "U"), ("green", "V"), ("blue", "W"))):
    wire(108, 55 - i * 3, 130, 55 - i * 3, c, f"{n} 10 mm2" if i == 0 else "")
wire(108, 42, 130, 44, "purple", "sensors 6x0.35", 1.2)
ax.plot([51, 51, 43, 43], [63, 76, 76, 79.4], color="firebrick", lw=1.2)   # key switch fed after the main fuse
wire(50, 83, 78, 68, "orange", "KSI", 1.2)
wire(50, 85, 56, 88, "orange", "", 1.2)
wire(74, 88, 84, 88, "darkred", "12 V", 1.5)
wire(56, 14, 78, 34, "dimgray", "throttle, switches", 1.2)
wire(69, 16, 80, 36, "navy", "", 1.0)
wire(90, 16, 92, 30, "dimgray", "", 1.0)
wire(15, 22, 15, 40, "red", "charge", 1.2)
ax.text(80, 97, "CD 70 EV conversion: wiring diagram (generated, see wire_list.csv)", ha="center", fontsize=12, weight="bold")
ax.text(80, 1.5, "All high-voltage (72 V) wiring: silicone insulated, routed away from the swingarm pivot, grommets at frame edges. "
        "Motor cable loop allows full suspension travel.", ha="center", fontsize=8)
plt.savefig(os.path.join(OUT, "harness_diagram.png"), dpi=130, bbox_inches="tight")

# checks
for f_ in ("controller_case.step",):
    v = cq.importers.importStep(os.path.join(OUT, f_)).val()
    print(f"{f_}: valid={v.isValid()} bbox {v.BoundingBox().xlen:.0f} x {v.BoundingBox().ylen:.0f} x {v.BoundingBox().zlen:.0f}")
print(f"wire list rows: {len(W_)}; dropout spacing from motor CAD: {CAD['dropout_spacing_mm']:.0f} mm")
