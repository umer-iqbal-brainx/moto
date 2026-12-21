"""Manufacturing drawing set (A3, multi-page PDF) for the CD 70 hub motor conversion.

Every dimension is read from the design data (motor/cad/out/cad_params.json, calc/out/phase2_design.json,
integration/out/swingarm_params.json), so drawings always match the CAD.
Output: production/drawings/CD70-EV_drawings.pdf
Run: .venv/bin/python production/drawings/make_drawings.py
"""
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Arc, Circle, Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
C = json.load(open(os.path.join(ROOT, "motor", "cad", "out", "cad_params.json")))
D2 = json.load(open(os.path.join(ROOT, "calc", "out", "phase2_design.json")))
SW = json.load(open(os.path.join(ROOT, "integration", "out", "swingarm_params.json")))
G = D2["geometry_mm"]
W = D2["winding"]
DATE = "2026-12-10"
REV = "B (internal draft, review 3)"
A3 = (16.54, 11.69)

GEN_NOTES = ("Units mm. Third-angle projection. General tolerances ISO 2768-mK unless stated. "
             "Break sharp edges 0.3 x 45. Remove burrs. Dimensions from design data rev A.")


# ---------------------------------------------------------------- sheet helpers
def sheet(title, partno, material, qty, scale="NTS", notes=""):
    fig = plt.figure(figsize=A3)
    fr = fig.add_axes([0, 0, 1, 1]); fr.set_xlim(0, 420); fr.set_ylim(0, 297); fr.axis("off")
    fr.add_patch(Rectangle((10, 10), 400, 277, fill=False, lw=1.2))
    # title block
    x0, y0 = 230, 10
    fr.add_patch(Rectangle((x0, y0), 180, 40, fill=False, lw=1.0))
    for yy in (20, 30, 40):
        fr.plot([x0, x0 + 180], [y0 + yy - 10 + 10 if False else yy, yy], lw=0.5, color="k") if False else None
    fr.plot([x0, 410], [y0 + 28, y0 + 28], lw=0.5, color="k")
    fr.plot([x0, 410], [y0 + 18, y0 + 18], lw=0.5, color="k")
    fr.plot([x0, 410], [y0 + 9, y0 + 9], lw=0.5, color="k")
    fr.plot([x0 + 90, x0 + 90], [y0, y0 + 28], lw=0.5, color="k")
    fr.text(x0 + 3, y0 + 33, title, fontsize=11, weight="bold", va="center")
    fr.text(x0 + 3, y0 + 23, f"Part no.: {partno}", fontsize=8, va="center")
    fr.text(x0 + 93, y0 + 23, f"Qty per vehicle: {qty}", fontsize=8, va="center")
    fr.text(x0 + 3, y0 + 13.5, f"Material: {material}", fontsize=7, va="center")
    fr.text(x0 + 93, y0 + 13.5, f"Scale: {scale}   Rev {REV}", fontsize=7, va="center")
    fr.text(x0 + 3, y0 + 4.5, f"CD 70 EV conversion | {DATE}", fontsize=7, va="center")
    fr.text(x0 + 93, y0 + 4.5, "Internal draft, engineering review required", fontsize=6.5, va="center", color="darkred")
    fr.text(14, 14, GEN_NOTES, fontsize=6.5)
    if notes:
        fr.text(14, 50, notes, fontsize=7.2, va="bottom", family="monospace", linespacing=1.35)
    return fig, fr


def view(fig, rect, xlim, ylim, title=None):
    ax = fig.add_axes(rect)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal"); ax.axis("off")
    if title:
        ax.set_title(title, fontsize=8.5, loc="left")
    return ax


def dim(ax, p1, p2, off, text=None, fs=7, color="k"):
    """Linear dimension between p1 and p2, offset perpendicular by off (data units)."""
    (x1, y1), (x2, y2) = p1, p2
    L = math.hypot(x2 - x1, y2 - y1)
    if L == 0:
        return
    nx, ny = -(y2 - y1) / L, (x2 - x1) / L
    a1 = (x1 + nx * off, y1 + ny * off); a2 = (x2 + nx * off, y2 + ny * off)
    ax.plot([x1, a1[0] + nx * 0.03 * abs(off) / max(abs(off), 1e-9)], [y1, a1[1]], lw=0.4, color=color)
    ax.plot([x2, a2[0]], [y2, a2[1]], lw=0.4, color=color)
    ax.annotate("", xy=a1, xytext=a2, arrowprops=dict(arrowstyle="<->", lw=0.6, color=color, shrinkA=0, shrinkB=0))
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    if ang > 90 or ang < -90:
        ang += 180
    t = text if text is not None else f"{L:.2f}".rstrip("0").rstrip(".")
    ax.text((a1[0] + a2[0]) / 2 + nx * 0.6, (a1[1] + a2[1]) / 2 + ny * 0.6, t, fontsize=fs, ha="center", va="center",
            rotation=ang, color=color, bbox=dict(fc="white", ec="none", pad=0.4))


def note(ax, xy, xytext, text, fs=6.8):
    ax.annotate(text, xy=xy, xytext=xytext, fontsize=fs, arrowprops=dict(arrowstyle="-", lw=0.5),
                bbox=dict(fc="white", ec="0.6", lw=0.4, pad=1.2))


def poly(ax, pts, fc="#d8d8d8", ec="k", lw=0.8, hatch=None):
    ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=ec, lw=lw, hatch=hatch))


def pol(r, a_deg):
    a = math.radians(a_deg)
    return (r * math.cos(a), r * math.sin(a))


pdf = PdfPages(os.path.join(HERE, "CD70-EV_drawings.pdf"))
pages = []

# ================================================================ 1. cover / index
fig, fr = sheet("Drawing set index", "CD70EV-000", "-", "-")
idx = [
    ("CD70EV-001", "Hub motor assembly, half section and stack-up"),
    ("CD70EV-101", "Stator lamination 35W300"),
    ("CD70EV-102", "Magnet N38UH and rotor ring"),
    ("CD70EV-103", "Axle 42CrMo4"),
    ("CD70EV-104", "Stator spider A356-T6"),
    ("CD70EV-105", "Cast wheel, brake cover, drum liner"),
    ("CD70EV-106", "Torque plate and dropout plate"),
    ("CD70EV-107", "Winding diagram and coil table"),
    ("CD70EV-108", "Distance collars C45 and shaft seals (axle clamp path)"),
    ("CD70EV-201", "Swingarm weldment (new rear section, stock pivot and shock brackets re-used)"),
    ("CD70EV-301", "Controller enclosure and connector pinout"),
    ("CD70EV-302", "Controller PCB placement (routing per layout rules)"),
    ("CD70EV-401", "Vehicle wiring diagram"),
]
y = 255
fr.text(20, 270, "CD 70 ELECTRIC CONVERSION: MANUFACTURING DRAWINGS", fontsize=16, weight="bold")
fr.text(20, 262, "72 V hub motor (2.5 kW continuous, 175 Nm design / 169 Nm FEA at 225 A) and FOC controller", fontsize=10)
for pn, t in idx:
    y -= 9
    fr.text(25, y, pn, fontsize=10, family="monospace"); fr.text(70, y, t, fontsize=10)
fr.text(25, 115, "Build order: 101 lamination -> 107 winding -> 104 spider + 103 axle -> 102 magnets in 105 wheel ->\n"
                 "assemble per 001 -> end-of-line test (production/test-procedures.md) -> 201 swingarm -> fit to bike.\n\n"
                 "Source data: calc/out/*.json, motor/cad/out/*.step|dxf, integration/out/*.step.\n"
                 "STEP and DXF files are the master geometry; these drawings give dimensions, tolerances and notes.\n"
                 "Castings: supplier adds draft (1-2 deg), fillets R2 minimum and machining stock 1.5 mm on machined faces.",
        fontsize=9, va="top")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 2. assembly half section
fig, fr = sheet("Hub motor assembly: half section", "CD70EV-001", "see item list", 1, "1:2 (approx)",
                notes="Axial stack-up (z = 0 at stator centre, - = cable side, + = brake side):\n" +
                "\n".join(f"  {k:9s} cable z {v[0]:7.1f} .. {v[1]:7.1f}" for k, v in C["CABLE"].items()) + "\n" +
                "\n".join(f"  {k:9s} brake z {v[0]:7.1f} .. {v[1]:7.1f}" for k, v in C["BRAKE"].items()))
ax = view(fig, [0.04, 0.33, 0.62, 0.62], (-112, 112), (0, 240), "Half section (upper half shown)")
def box(z0, z1, r0, r1, fc, lab=None):
    ax.add_patch(Rectangle((z0, r0), z1 - z0, r1 - r0, fc=fc, ec="k", lw=0.5))
    if lab:
        ax.text((z0 + z1) / 2, (r0 + r1) / 2, lab, fontsize=5.5, ha="center", va="center")
R_O, R_I, ST = C["R_O"], C["R_I"], C["STACK"]
box(-ST / 2, ST / 2, R_I, R_O, "#aaa")
ax.text(0, (R_I + C["r_b"]) / 2, "1 stator", fontsize=5.5, ha="center", va="center")
box(-ST / 2 - C["OVERHANG"], ST / 2 + C["OVERHANG"], C["r_b"], C["r_w"], "#e0a060", "2 coils")
box(-ST / 2, ST / 2, C["R_MAG_I"], C["R_MAG_O"], "#d33")
box(-C["RING_LEN"] / 2, C["RING_LEN"] / 2, C["R_MAG_O"], C["R_RING_O"], "#444")
box(-C["Z_COVER_OUT"], C["Z_COVER_IN"], C["R_RING_O"], C["R_SHELL"], "#cfd3d8")
box(-C["Z_COVER_OUT"], -C["Z_COVER_IN"], 30, C["R_SHELL"], "#cfd3d8", "5 wheel")
box(C["Z_COVER_IN"], C["Z_COVER_OUT"], C["SEAL_OD"] / 2, C["R_SHELL"], "#e8e8e8", "6 cover")
box(C["Z_COVER_OUT"], C["BRAKE"]["drum"][1], C["DRUM_ID"] / 2, C["DRUM_ID"] / 2 + C["DRUM_T"], "#666")
box(-ST / 2, ST / 2, C["AX_CENTER_D"] / 2, R_I, "#bcd")
box(-C["AX_END"], C["AX_END"], 0, C["AX_D"] / 2, "#d9b44a")
for zz in (C["CABLE"]["bearing"], C["BRAKE"]["bearing"]):
    box(zz[0], zz[1], C["AX_D"] / 2, C["BRG_OD"] / 2, "#6b8cc7")
for zz in (C["CABLE"]["plate"], C["BRAKE"]["plate"]):
    box(zz[0], zz[1], 0, C["BOLT_R"] + 14, "#f39c12")
R_BS, hw = C["R_BS"], C["hw"]
box(-hw - 4, hw + 4, R_BS - 14, R_BS + 11, "#cfd3d8", "rim 1.85x17")
box(-17, 17, C["R_SHELL"], R_BS - 14, "#e2e5e9", "cast spoke (5x)")
dim(ax, (-C["Z_DROP_IN"], 80), (C["Z_DROP_IN"], 80), 12, f"{2*C['Z_DROP_IN']:.0f} dropout inner spacing")
dim(ax, (-C["Z_COVER_OUT"], C["R_SHELL"]), (C["Z_COVER_OUT"], C["R_SHELL"]), 8, f"{2*C['Z_COVER_OUT']:.1f}")
dim(ax, (95, 0), (95, C["R_SHELL"]), -6, f"R{C['R_SHELL']:.1f} (OD {2*C['R_SHELL']:.1f})")
dim(ax, (-ST / 2, R_I - 5), (ST / 2, R_I - 5), -6, f"{ST:.0f} stack")
dim(ax, (-C["AX_END"], -2), (C["AX_END"], -2), -6, f"axle {2*C['AX_END']:.0f}")
items = ["1 Stator stack 35W300 (CD70EV-101)", "2 Winding 36 coils (CD70EV-107)", "3 Magnets N38UH x32 (CD70EV-102)",
         "4 Rotor ring Q235 (CD70EV-102)", "5 Cast wheel A356-T6 (CD70EV-105)", "6 Brake cover + HT250 liner (CD70EV-105)",
         "7 Stator spider A356-T6 (CD70EV-104)", "8 Axle 42CrMo4 (CD70EV-103)", "9 Bearing 6204-2RS C3 x2",
         "10 Seal TC 28x40x7 FKM x2 (on collars)", "11 Torque plates x2 (CD70EV-106)", "12 CD 70 stock panel + shoes: bore 12 -> 20.2 H9 true to the drum spigot",
         "13 Cover bolts M5x16 A2-70 x12, O-ring FKM", "14 Hall PCB + NTC, leads 3 x PTFE 10 AWG",
         "15 Distance collars C45 x2 (CD70EV-108)", "16 Spider insert C45, cast in (CD70EV-104)",
         "17 Circlip DIN 472 47x1.75 (brake bearing)", "18 Set screw ISO 4027 M6x10 (spider stop)",
         "19 M8x25 8.8 + ISO 10511 nyloc + washer x2", "20 Axle nuts DIN 985 M20x1.5-8 + ISO 7089 washers x2"]
fr.text(290, 280, "Item list", fontsize=9, weight="bold")
for i, t in enumerate(items):
    fr.text(290, 272 - i * 6.2, t, fontsize=7.5)
fr.text(290, 146, "Assembly torques\n  cover bolts M5: 6 Nm + threadlocker\n  axle nuts DIN 985 M20x1.5: 80 Nm (20 kN)\n  torque plate M8 8.8: 25 Nm\n\n"
                  "Bearings (press only through the ring being fitted):\n"
                  " a. Brake bearing into cover, tool on OUTER ring, P7 +\n    Loctite 641, to the step; fit circlip.\n"
                  " b. Cable bearing into wheel, tool on OUTER ring, P7 +\n    Loctite 641, to MEASURED depth (see 105).\n"
                  " c. Axle seats h6: inner rings slide on; the nuts clamp them.\n"
                  " d. End float 0.05-0.20 mm, dial gauge at the rim.\n\n"
                  "Close motor only in a guided press:\nmagnet pull exceeds 2 kN.", fontsize=7.2, va="top")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 3. lamination
Q = D2["slots"]
fig, fr = sheet("Stator lamination", "CD70EV-101", "35W300 0.35 mm, C5 insulation both sides (GB/T 2521)",
                f"{int(round(ST/0.35*0.96))} per stack", "1:1 detail / NTS full",
                notes=f"Profile tolerance +-0.02 (laser) / +-0.01 (die). Burr <= 0.03. Flatness 0.05.\n"
                      f"Stack {ST:.0f} +-0.2 mm at stacking factor >= 0.96; weld 4 ID grooves full length (laser).\n"
                      f"Keyways under teeth 1, 10, 19, 28. Weld grooves under teeth 5, 14, 23, 32. Tooth 1 at 0 deg.\n"
                      f"DXF master: motor/cad/out/stator_lamination.dxf")
ax = view(fig, [0.03, 0.32, 0.42, 0.62], (-130, 130), (-130, 130), "Full view (36 slots)")
ro, ri = R_O, R_I
rw, rb = C["r_w"], C["r_b"]
wt, bo = G["tooth_width"], G["slot_opening"]
h0 = G["tip_h0"]
tip_half = math.degrees(((2 * math.pi * ro / Q) - bo) / 2 / ro)
outline = []
for k in range(Q):
    c = k * 10.0; n = c + 10.0
    for t in [c - tip_half + i * (2 * tip_half) / 5 for i in range(6)]:
        outline.append(pol(ro, t))
    outline.append(pol(ro - h0, c + tip_half))
    a4 = math.degrees(math.asin(wt / 2 / rw)); a5 = math.degrees(math.asin(wt / 2 / rb))
    outline.append(pol(rw, c + a4))
    for t in [c + a5 + i * (10 - 2 * a5) / 5 for i in range(6)]:
        outline.append(pol(rb, t))
    outline.append(pol(rw, n - a4)); outline.append(pol(ro - h0, n - tip_half))
poly(ax, outline, fc="#e6e6e6")
ax.add_patch(Circle((0, 0), ri, fc="white", ec="k", lw=0.8))
dim(ax, (-ro, 0), (ro, 0), -110 + 0 * 0 if False else 0, f"OD {2*ro:.2f} h7")
dim(ax, (-ri, -20), (ri, -20), 0, f"ID {2*ri:.2f} H7")
ax2 = view(fig, [0.45, 0.30, 0.50, 0.66], (76, 132), (-10, 44), "Detail: teeth 1-4")
poly(ax2, outline, fc="#e6e6e6")
ax2.add_patch(Circle((0, 0), ri, fc="white", ec="k", lw=0.8))
# key dims on tooth 2 (centre 10 deg)
c = 10.0
p_tl = (math.sqrt(rw ** 2 - (wt / 2) ** 2), wt / 2)
def rot(p, a):
    a = math.radians(a); return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))
dim(ax2, rot((100, -wt / 2), c), rot((100, wt / 2), c), 3, f"tooth {wt:.2f} +-0.02")
dim(ax2, rot((rb, 0), 15), rot((rw, 0), 15), 2.5, f"slot depth {G['slot_depth']:.2f}")
dim(ax2, pol(ro, 5 - math.degrees(bo / 2 / ro)), pol(ro, 5 + math.degrees(bo / 2 / ro)), 2.2, f"opening {bo:.2f}")
note(ax2, pol(ro - h0 / 2, 10 + tip_half), (120, 28), f"tip lip {h0:.1f}, wedge {G['tip_h1']:.1f}")
note(ax2, (ri + 1.5, 0), (88, -9), f"keyway {C['KEY_W']:.1f} x {C['KEY_DEPTH']:.1f} deep (teeth 1,10,19,28)")
note(ax2, pol(rb, 15), (80, 26), f"slot bottom R{rb:.2f}; yoke {G['stator_yoke']:.2f}")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 4. magnet + ring
fig, fr = sheet("Magnet and rotor ring", "CD70EV-102", "Magnet N38UH NiCuNi; ring 10# / Q235 seamless tube", "32 magnets + 1 ring",
                notes=f"MAGNET: arc segment R{C['R_MAG_I']:.2f} (inner) / R{C['R_MAG_O']:.2f} (outer), {C['MAG_ANG']:.3f} deg, length {ST:.1f}.\n"
                      f"Thickness {G['magnet_thickness']:.2f} +-0.05, length +-0.1, chord width +-0.05. Radially magnetized.\n"
                      f"16 pcs N on outer face, 16 pcs S on outer face. Mark N face. Demag curves at 20/100/150 C required.\n"
                      f"RING: ID {2*C['R_MAG_O']:.2f} H7 (machined after casting into wheel), OD {2*C['R_RING_O']:.2f} knurled,\n"
                      f"length {C['RING_LEN']:.1f}. Runout of ring bore to bearing bores <= 0.10 TIR (air gap {G['air_gap']:.2f}).")
ax = view(fig, [0.05, 0.40, 0.40, 0.55], (-16, 16), (118, 130), "Magnet (end view)")
a = C["MAG_ANG"] / 2
mp = [pol(C["R_MAG_I"], 90 - a + i * 2 * a / 10) for i in range(11)] + [pol(C["R_MAG_O"], 90 + a - i * 2 * a / 10) for i in range(11)]
poly(ax, mp, fc="#d33")
dim(ax, pol(C["R_MAG_I"], 90 + a), pol(C["R_MAG_O"], 90 + a), -2.5, f"{G['magnet_thickness']:.2f}")
dim(ax, pol(C["R_MAG_O"], 90 - a), pol(C["R_MAG_O"], 90 + a), 1.6, f"chord {2*C['R_MAG_O']*math.sin(math.radians(a)):.2f}")
note(ax, (0, C["R_MAG_I"]), (6, 119), f"R{C['R_MAG_I']:.2f}")
ax = view(fig, [0.50, 0.40, 0.45, 0.55], (-140, 140), (-40, 40), "Rotor ring (section)")
for sgn in (1, -1):
    ax.add_patch(Rectangle((sgn * C["R_MAG_O"] if sgn > 0 else -C["R_RING_O"], -C["RING_LEN"] / 2),
                           C["RING_LEN"] * 0 + (C["R_RING_O"] - C["R_MAG_O"]), C["RING_LEN"], fc="#555", ec="k", hatch="////"))
dim(ax, (-C["R_MAG_O"], 30), (C["R_MAG_O"], 30), 0, f"ID {2*C['R_MAG_O']:.2f} H7")
dim(ax, (-C["R_RING_O"], -32), (C["R_RING_O"], -32), 0, f"OD {2*C['R_RING_O']:.2f}")
dim(ax, (C["R_RING_O"] + 3, -C["RING_LEN"] / 2), (C["R_RING_O"] + 3, C["RING_LEN"] / 2), -3, f"{C['RING_LEN']:.1f}")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 5. axle
AE, AD, AC, DD = C["AX_END"], C["AX_D"], C["AX_CENTER_D"], C["AX_DD"]
zc = C["Z_COVER_IN"]
fig, fr = sheet("Axle", "CD70EV-103", "42CrMo4 (42CrMo), Q+T 28-32 HRC, zinc-nickel plated ends", 1, "1:1 (approx)",
                notes=f"Diameters: centre {AC:.0f} k6 (spider insert, Loctite 648; key 8x7 DIN 6885 A, keyway 8 P9 x 4 deep, z = {C['KEY_Z0']:.0f} .. {ST/2-3:.0f});\n"
                      f"bearing seats {AD:.0f} h6 (6204-2RS slide fit, clamped by the nuts); shoulder RELIEF d{C['RELIEF_D']:.0f} x {C['RELIEF_L']:.0f} at z = +-{zc:.1f};\n"
                      f"seat fillet R{C['FILLET_R']} GROUND Ra 0.8 (no tool marks, roll if possible). Double-D {DD:.0f} -0.05 to z = +-{C['DD_END']:.1f} only;\n"
                      f"thread M20x1.5-6g {AE-C['DD_END']:.0f} mm each end, FULL ROUND. Cable side: bore {C['CABLE_BORE']:.0f} from end to z = {C['CROSS_Z']:.1f},\n"
                      f"radial exit hole {C['CABLE_BORE']:.0f} at z = {C['CROSS_Z']:.1f} (keyway side), bore/hole edges R2 polished. Length {2*AE:.1f} +-0.2.")
ax = view(fig, [0.04, 0.40, 0.92, 0.50], (-AE - 10, AE + 10), (-25, 25), "Axle (side view, cable side left)")
RD, RL = C["RELIEF_D"] / 2, C["RELIEF_L"]
half = [(-AE, AD / 2), (-zc, AD / 2), (-zc, RD), (-zc + RL, RD), (-zc + RL, AC / 2), (zc - RL, AC / 2), (zc - RL, RD),
        (zc, RD), (zc, AD / 2), (AE, AD / 2)]
prof = [(z, -r) for z, r in half] + [(z, r) for z, r in half[::-1]]
poly(ax, prof, fc="#e8d9a8")
ax.plot([-C["DD_END"], -(C["Z_DROP_IN"] - C["PLATE_T"] - 2)], [DD / 2, DD / 2], "k--", lw=0.6)
ax.plot([(C["Z_DROP_IN"] - C["PLATE_T"] - 2), C["DD_END"]], [DD / 2, DD / 2], "k--", lw=0.6)
ax.add_patch(Rectangle((-AE, -C["CABLE_BORE"] / 2), AE + C["CROSS_Z"], C["CABLE_BORE"], fc="white", ec="k", lw=0.5, ls="--"))
ax.add_patch(Rectangle((C["CROSS_Z"] - C["CABLE_BORE"] / 2, 0), C["CABLE_BORE"], AC / 2, fc="white", ec="k", lw=0.5, ls="--"))
ax.add_patch(Rectangle((C["KEY_Z0"], AC / 2 - 4), ST / 2 - 3 - C["KEY_Z0"], 4, fc="#c8b98a", ec="k", lw=0.5))
dim(ax, (C["CROSS_Z"], -AC / 2), (0, -AC / 2), -4, f"{-C['CROSS_Z']:.1f}")
dim(ax, (-AE, -AD / 2), (AE, -AD / 2), -10, f"{2*AE:.1f}")
dim(ax, (-zc, AC / 2), (zc, AC / 2), 5, f"{2*zc:.1f}  (dia {AC:.0f} k6)")
TL = AE - C["DD_END"]
dim(ax, (-AE, AD / 2), (-AE + TL, AD / 2), 6, f"M20x1.5 x {TL:.0f}")
dim(ax, (AE - TL, AD / 2), (AE, AD / 2), 6, f"M20x1.5 x {TL:.0f}")
dim(ax, (-(C["Z_DROP_IN"] - C["PLATE_T"] - 2), -AD / 2), (-C["DD_END"], -AD / 2), 4, f"DD {DD:.0f} flats")
note(ax, (zc, RD), (70, 22), f"relief d{C['RELIEF_D']:.0f} x {C['RELIEF_L']:.0f}, R{C['FILLET_R']} ground")
note(ax, (C["CROSS_Z"], AC / 2 - 2), (-60, 22), f"cable exit hole dia {C['CABLE_BORE']:.0f} (keyway side)")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 6. spider
fig, fr = sheet("Stator spider", "CD70EV-104", "A356-T6 casting (or 6061-T6 machined for prototypes)", 1, "1:2",
                notes=f"HUB: C45 insert OD {C['INSERT_OD']:.0f} x {ST:.0f}, knurled + 2 flats, CAST IN; finish bore {AC:.0f} H7 + keyway 8 JS9 in the insert after casting.\n"
                      f"Fit on the axle with Loctite 648. Axial stop: M6 tapped radially at z = +{C['SETSCREW_Z']:.0f} over the key, ISO 4027 M6x10 cone point\n"
                      f"into a 0.6 mm dimple in the key, Loctite 243. Outer rim {2*R_I:.2f} p6 (shrink fit in lamination: heat to 150 C).\n"
                      f"4 keys {C['KEY_W']-0.1:.1f} x {C['KEY_DEPTH']:.1f} under teeth 1, 10, 19, 28. Web 12 mm, 6 holes dia 34. Width {ST:.0f} -0.1.\n"
                      f"CABLE NOTCH {C['CABLE_BORE']+1:.0f} wide x {C['CROSS_Z']+C['CABLE_BORE']/2+0.5+ST/2:.1f} deep (cable-side face, keyway side). LEAD NOTCH 12 x {C['LEAD_NOTCH_D']:.0f} deep in the\n"
                      f"outer rim at {C['LEAD_NOTCH_ANG']:.0f} deg: phase leads stay inside the spider, clear of the rotating ribs.")
ax = view(fig, [0.05, 0.35, 0.45, 0.60], (-95, 95), (-95, 95), "Front view")
ax.add_patch(Circle((0, 0), R_I, fc="#bcd", ec="k")); ax.add_patch(Circle((0, 0), R_I - 7, fc="#dde8ef", ec="k", lw=0.5))
ax.add_patch(Circle((0, 0), 27, fc="#bcd", ec="k")); ax.add_patch(Circle((0, 0), C["INSERT_OD"] / 2, fc="#999", ec="k"))
ax.add_patch(Circle((0, 0), AC / 2, fc="white", ec="k"))
for i in range(6):
    ax.add_patch(Circle(pol(50, i * 60 + 30), 17, fc="white", ec="k"))
for k in (0, 90, 180, 270):
    x, y = pol(R_I + C["KEY_DEPTH"] / 2 - 0.5, k)
    ax.add_patch(Rectangle((x - 2, y - 2), 4, 4, fc="#bcd", ec="k"))
dim(ax, (-R_I, -88), (R_I, -88), 0, f"{2*R_I:.2f} p6")
dim(ax, (-AC / 2, 30), (AC / 2, 30), 0, f"{AC:.0f} H7")
dim(ax, (0, 0), pol(50, 30), 4, "R50 (holes dia 34)")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 7. cast wheel + cover + liner
fig, fr = sheet("Cast wheel, brake cover, drum liner", "CD70EV-105", "A356-T6 low-pressure casting; liner HT250 cast-in", "1 each",
                "1:3 (approx)",
                notes=f"WHEEL: rim 1.85 x 17 (bead seat dia {2*C['R_BS']:.1f}, ETRTO profile per tyre maker), 5 spokes.\n"
                      f"Bearing bore {C['BRG_OD']:.0f} P7 depth {C['BRG_W']+C['CABLE_STEP_GAP']:.0f} (step 1 mm beyond: PRESS TO MEASURED DEPTH, Loctite 641); seal bore {C['SEAL_OD']:.0f} H8.\n"
                      f"Ring bore {2*C['R_MAG_O']:.2f} H7 "
                      f"AFTER casting, concentric to bearing bore within 0.05. Brake-side flange: 12 x M5 tapped, PCD {(C['R_MAG_O']+C['R_SHELL'])+3:.1f}.\n"
                      f"COVER: bearing bore {C['BRG_OD']:.0f} P7 to the outboard step (Loctite 641) + DIN 472 groove d{C['CIRCLIP_GROOVE_D']} x {C['CIRCLIP_M']} inboard; seal {C['SEAL_OD']:.0f} H8.\n"
                      f"Bolt cover to wheel, then finish BOTH bearing bores in one setup (concentric 0.02). 12 x 5.5 holes, O-ring 2.5 cord.\n"
                      f"Cable-side press depth = measured axle shoulder spacing + bearing widths, so the inner rings sit with no axial load.\n"
                      f"LINER: HT250, cast in with anti-rotation keys; finish bore {C['DRUM_ID']:.1f} +0.1/0 after casting, Ra 1.6.\n"
                      f"TESTS: X-ray sample per batch; ISO 8644 radial fatigue, cornering fatigue and impact on first articles.")
ax = view(fig, [0.04, 0.33, 0.60, 0.62], (-90, 90), (0, 240), "Half section")
box_ax = ax
def bx(z0, z1, r0, r1, fc):
    box_ax.add_patch(Rectangle((z0, r0), z1 - z0, r1 - r0, fc=fc, ec="k", lw=0.5, hatch="//"))
bx(-C["Z_COVER_OUT"], C["Z_COVER_IN"], C["R_RING_O"], C["R_SHELL"], "#cfd3d8")
bx(-C["Z_COVER_OUT"], -C["Z_COVER_IN"], 30, C["R_SHELL"], "#cfd3d8")
bx(C["CABLE"]["seal"][0], -C["Z_COVER_IN"], C["SEAL_OD"] / 2, 30, "#cfd3d8")
bx(C["Z_COVER_IN"], C["Z_COVER_OUT"], C["SEAL_OD"] / 2, C["R_SHELL"], "#ececec")
bx(C["Z_COVER_IN"], C["BRAKE"]["seal"][1], C["SEAL_OD"] / 2, 30, "#ececec")
bx(C["Z_COVER_OUT"], C["BRAKE"]["drum"][1], C["DRUM_ID"] / 2, C["DRUM_ID"] / 2 + C["DRUM_T"], "#777")
bx(-hw - 4, hw + 4, C["R_BS"] - 14, C["R_BS"] + 11, "#cfd3d8")
bx(-17, 17, C["R_SHELL"] - 3, C["R_BS"] - 14, "#e2e5e9")
dim(ax, (-C["Z_COVER_OUT"], C["R_SHELL"] + 4), (C["Z_COVER_OUT"], C["R_SHELL"] + 4), 4, f"{2*C['Z_COVER_OUT']:.1f}")
dim(ax, (70, 0), (70, C["R_SHELL"]), -4, f"R{C['R_SHELL']:.1f}")
dim(ax, (70, 0), (70, C["R_BS"]), 6, f"bead seat R{C['R_BS']:.1f}")
dim(ax, (C["Z_COVER_OUT"], C["DRUM_ID"] / 2 - 3), (C["BRAKE"]["drum"][1], C["DRUM_ID"] / 2 - 3), -3, f"{C['DRUM_DEPTH']:.0f}")
dim(ax, (-hw - 4, C["R_BS"] + 14), (hw + 4, C["R_BS"] + 14), 3, "rim width per 1.85 x 17")
note(ax, (C["Z_COVER_OUT"] + 5, C["DRUM_ID"] / 2), (50, 80), f"drum dia {C['DRUM_ID']:.0f} x {C['DRUM_DEPTH']:.0f} deep (stock shoes 110 x 25); lip {C['LIP_CLR']} mm from panel")
note(ax, (-C["Z_COVER_OUT"] + 2, 25), (-85, 60), f"bearing 6204-2RS: bore {C['BRG_OD']:.0f} P7 + Loctite 641")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 8. torque plate + dropout plate
FLAT_ANG = abs(((C["DD_ROT"] + 180.0) % 180.0) - 90.0)   # angle between the flat lines and the arm
fig, fr = sheet("Torque plate and dropout plate", "CD70EV-106", "S355 8 mm (torque plate), S355 6 mm (dropout), zinc plated",
                "2 + 2 (mirror)", "1:1",
                notes=f"TORQUE PLATE: double-D hole {DD+0.1:.1f} x dia {AD+0.2:.1f}, flats at {FLAT_ANG:.0f} deg to the arm (flats horizontal when fitted),\n"
                      f"< 0.1 play. M8 hole dia 8.5 at {C['BOLT_R']:.0f} mm; fitted pointing {-C['BOLT_ANG']:.0f} deg DOWN and FORWARD (horizontal lever {SW['torque_lever_mm']:.1f}).\n"
                      f"M8x25 8.8 head outboard of the dropout, washer + ISO 10511 nyloc inboard of the plate, 25 Nm. Both plates MUST be fitted.\n"
                      f"DROPOUT PLATE: axle slot {SW['slot_w']:.1f} x {SW['slot_travel']:.0f} travel (open rear); bolt slot 8.5 x {SW['slot_travel']:.0f} at x = axle - {SW['bolt_x']:.1f},\n"
                      f"z = {SW['bolt_z']:.1f}; bottom edge z = {SW['dropout_bottom_mm']:.1f} (ligament {SW['ligament_mm']:.0f} mm). Tube overlap {SW['plate_back']-SW['tube_end_back']:.0f} mm, 4 mm fillet.\n"
                      f"Inner faces {SW['dropout_inner_spacing']:.0f} mm apart (jig, CD70EV-201). No adjuster (no chain): set in the jig, paint witness marks.")
BR = C["BOLT_R"]
ax = view(fig, [0.05, 0.40, 0.40, 0.55], (-30, BR + 25), (-30, 30), "Torque plate (8 mm), arm along +x")
tp = [(0, -20), (BR, -14)] + [(BR + 14 * math.cos(math.radians(a)), 14 * math.sin(math.radians(a))) for a in range(-90, 91, 15)] + \
     [(0, 20)] + [(20 * math.cos(math.radians(a)), 20 * math.sin(math.radians(a))) for a in range(90, 271, 15)]
poly(ax, tp, fc="#f5c26b")
rr = (AD + 0.2) / 2; hf = (DD + 0.1) / 2
ang0 = math.degrees(math.acos(hf / rr))
ddp = [(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))) for a in [(-ang0 + i * (2 * ang0) / 12) for i in range(13)]]
ddp += [(-x, -y) for x, y in ddp]
cr, sr = math.cos(math.radians(C["DD_ROT"])), math.sin(math.radians(C["DD_ROT"]))
ddp = [(x * cr - y * sr, x * sr + y * cr) for x, y in ddp]
ax.add_patch(Polygon(ddp, closed=True, fc="white", ec="k"))
ax.text(-24, 24, f"flats at {FLAT_ANG:.0f} deg to the arm", fontsize=6.5)
ax.add_patch(Circle((BR, 0), 4.25, fc="white", ec="k"))
dim(ax, (0, -24), (BR, -24), 0, f"{BR:.0f}")
dim(ax, (-rr, -13), (rr, -13), 0, f"dia {AD+0.2:.1f}")
ax = view(fig, [0.50, 0.36, 0.46, 0.60], (-140, 60), (-80, 40), "Dropout plate (6 mm), axle slot centre at 0,0")
PB, TB, BX, BZ = SW["plate_back"], SW["tube_end_back"], SW["bolt_x"], SW["bolt_z"]
DB = SW["dropout_bottom_mm"]
dp = [(-PB, -SW["tube_h"] / 2), (-BX - 40, DB), (30, DB), (45, -10), (45, 12), (35, 28), (-PB, 28)]
poly(ax, dp, fc="#c9c9c9")
ax.add_patch(Rectangle((-PB, -SW["tube_h"] / 2), PB - TB, SW["tube_h"], fill=False, ls="--", lw=0.7))
ax.text(-(PB + TB) / 2, 0, "tube 50x25 (outer face), weld all round", fontsize=6, ha="center")
sl2 = SW["slot_travel"] / 2
ax.add_patch(Rectangle((-BX - sl2, BZ - 4.25), 2 * sl2, 8.5, fc="white", ec="k"))
dim(ax, (0, DB - 4), (-BX, DB - 4), 0, f"{BX:.1f}")
dim(ax, (12, BZ), (12, DB), 4, f"{BZ - DB:.1f}")
dim(ax, (8, 0), (8, BZ), 6, f"{-BZ:.1f}")
dim(ax, (-PB, 32), (45, 32), 0, f"{PB+45:.0f}")
dim(ax, (-PB, DB - 8), (-TB, DB - 8), -2, f"overlap {PB-TB:.0f}")
sl = SW["slot_travel"] / 2
ax.add_patch(Rectangle((-sl, -SW["slot_w"] / 2), sl + 45, SW["slot_w"], fc="white", ec="k"))
ax.text(46, 0, "open", fontsize=6, va="center")
dim(ax, (-sl, -SW["slot_w"] / 2), (sl, -SW["slot_w"] / 2), -8, f"travel {SW['slot_travel']:.0f}")
dim(ax, (-50, -SW["slot_w"] / 2), (-50, SW["slot_w"] / 2), 4, f"{SW['slot_w']:.1f}")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 9. winding
fig, fr = sheet("Winding diagram and coil table", "CD70EV-107", f"Grade 2 class H enamelled Cu {W['strand_d_mm']} mm", "1 stator",
                notes=f"{W['turns_per_coil']} turns per coil, {W['strands']} strands in hand, {W['paths']} parallel paths, star.\n"
                      f"Phase resistance target {W['R20_mOhm']:.1f} mOhm at 20 C +-5 %; paths within 2 %.\n"
                      "Full procedure: motor/winding-procedure.md")
img = mpimg.imread(os.path.join(ROOT, "motor", "cad", "out", "winding_diagram.png"))
ax = fig.add_axes([0.05, 0.22, 0.55, 0.74]); ax.imshow(img); ax.axis("off")
import csv
rows = list(csv.DictReader(open(os.path.join(ROOT, "motor", "cad", "out", "winding_table.csv"))))
fr.text(265, 282, "Path  order  tooth  direction", fontsize=8, family="monospace", weight="bold")
for i, r in enumerate(rows):
    fr.text(265, 276 - i * 5.6, f"{r['phase']}{r['path']}    {r['order_in_path']:>2}     {r['tooth']:>2}    {r['direction']}",
            fontsize=7, family="monospace")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 9b. distance collars (review 2)
Lc = C["CABLE"]["collar"][1] - C["CABLE"]["collar"][0]
Lb = C["BRAKE"]["collar"][1] - C["BRAKE"]["collar"][0]
fig, fr = sheet("Distance collars and shaft seals", "CD70EV-108", "C45 normalised, seal track hardened", "1 + 1",
                "2:1 (approx)",
                notes=f"PURPOSE: the axle nuts (80 Nm, about 20 kN clamp) press dropout > torque plate > [brake panel boss] > COLLAR > bearing\n"
                      f"inner ring > axle shoulder relief. Brake collar has a d{C['COLLAR_FLANGE_D']:.0f} x {C['COLLAR_FLANGE_L']:.0f} flange on the panel boss (make = measured boss OD). Seals are NOT in the clamp path: lip seal TC {C['SEAL_ID']:.0f}x{C['SEAL_OD']:.0f}x{C['SEAL_W']:.0f} FKM sits in the hub\n"
                      f"bore {C['SEAL_OD']:.0f} H8 and runs on the collar OD {C['COLLAR_OD']:.0f} h9, Ra 0.4, 45-55 HRC (induction hardened) or hard-chromed track.\n"
                      f"Bore {C['COLLAR_ID']:.1f} H9 (slide on the {C['AX_D']:.0f} axle). Contact step d{C['COLLAR_STEP_OD']:.0f} x {C['COLLAR_STEP_L']:.0f} touches the bearing INNER ring only.\n"
                      f"End faces parallel within 0.02, square to bore within 0.02. Grease the lip before assembly.")
for k, (title, L, step_left) in enumerate((("Cable side (fit step toward the bearing)", Lc, False),
                                           ("Brake side (fit step toward the bearing)", Lb, True))):
    ax = view(fig, [0.05 + k * 0.47, 0.40, 0.42, 0.52], (-5, L + 10), (-24, 26), f"{title}: L = {L:.1f}")
    ro, rs, ri, sl = C["COLLAR_OD"] / 2, C["COLLAR_STEP_OD"] / 2, C["COLLAR_ID"] / 2, C["COLLAR_STEP_L"]
    for sg in (1, -1):
        if step_left:
            rf, fl = C["COLLAR_FLANGE_D"] / 2, C["COLLAR_FLANGE_L"]
            poly(ax, [(0, sg * ri), (0, sg * rs), (sl, sg * rs), (sl, sg * ro), (L - fl, sg * ro), (L - fl, sg * rf), (L, sg * rf),
                      (L, sg * ri)], fc="#b9c2cc", hatch="///")
        else:
            poly(ax, [(0, sg * ri), (0, sg * ro), (L - sl, sg * ro), (L - sl, sg * rs), (L, sg * rs), (L, sg * ri)], fc="#b9c2cc", hatch="///")
    dim(ax, (0, -ro), (L, -ro), -4, f"{L:.1f} +-0.05")
    dim(ax, (L + 3, -ro), (L + 3, ro), 0, f"d{C['COLLAR_OD']:.0f} h9")
    dim(ax, (-2, -ri), (-2, ri), 0, f"d{C['COLLAR_ID']:.1f} H9")
    xs = 0 if step_left else L - sl
    dim(ax, (xs, -ro), (xs + sl, -ro), -9, f"{sl:.0f} (d{C['COLLAR_STEP_OD']:.0f})")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 10. swingarm
L = SW["arm_len_nominal"]; hi = SW["dropout_inner_spacing"] / 2
fig, fr = sheet("Swingarm weldment (new rear, stock pivot and shock brackets)", "CD70EV-201",
                f"RHS {SW['tube_h']:.0f}x{SW['tube_w']:.0f}x{SW['tube_t']:.0f} S355; plates S355; brace tube {SW['brace_d']:.0f}x{SW['brace_t']}",
                1, "1:4 (approx)",
                notes="FABRICATION (no bike measurement needed):\n"
                      " 1. Remove stock swingarm. Cut off its pivot tube (keep 15 mm stubs) and both shock brackets.\n"
                      " 2. Before cutting, record on the stock arm: pivot-to-axle length L0 and each shock bracket's position (x, z) from the pivot.\n"
                      f" 3. Jig: pivot tube at x = 0; dropout slot centre at x = L0 (nominal {L:.0f}); inner dropout faces {2*hi:.0f} apart, symmetric.\n"
                      " 4. Weld arms (ending 50 mm before the axle) to pivot stubs and dropout plates (80 mm overlap, 4 mm fillet all round);\n"
                      "    weld shock brackets at the recorded positions; weld brace and brake-stay tab.\n"
                      " 5. MIG/TIG, full penetration on pivot and dropout joints. Stress relieve not required. Check alignment:\n"
                      "    dropouts parallel within 0.5 mm, square to pivot axis within 0.3 deg. Paint: epoxy primer + black PU.\n"
                      f" Checks: arm safety factor {SW['safety']:.1f} (3 g bump + peak torque); tyre clearance {SW['tyre_side_clearance']:.0f} mm/side;"
                      f" brace to tyre {SW['brace_to_tyre']:.0f} mm; dropout weld safety {SW['weld_safety']:.1f}; torque bolt safety {SW['bolt_safety']:.1f}.")
ax = view(fig, [0.04, 0.42, 0.62, 0.53], (-30, L + 70), (-130, 130), "Plan view (from above)")
po = SW["pivot_width_assumed"] / 2
for s in (1, -1):
    ax.add_patch(Polygon([(15, s * (po - SW["tube_w"])), (L - 45, s * (hi + SW["plate_t"])),
                          (L - 45, s * (hi + SW["plate_t"] + SW["tube_w"])), (15, s * po)], fc="#bbb", ec="k"))
    ax.add_patch(Rectangle((L - 55, s * hi if s > 0 else -hi - SW["plate_t"]), 100, SW["plate_t"], fc="#888", ec="k"))
ax.add_patch(Rectangle((-11, -po), 22, 2 * po, fc="#f2e3b3", ec="k"))
ax.text(0, 0, "STOCK\npivot tube", rotation=90, fontsize=6, ha="center", va="center")
bxp = L - SW["brace_from_axle"]
ax.add_patch(Rectangle((bxp - SW["brace_d"] / 2, -po + 8), SW["brace_d"], 2 * po - 16, fc="#ccc", ec="k"))
ax.add_patch(Circle((L, 0), 4, fc="k"))
ax.add_patch(Rectangle((L - SW["tyre_radius"], -38), SW["tyre_radius"], 76, fill=False, ls="--", lw=0.6))
ax.text(L - SW["tyre_radius"] / 2, 0, "tyre 3.00-17 (front half)", fontsize=6, ha="center", va="center")
dim(ax, (0, -po - 6), (L, -po - 6), -6, f"L0 = stock length (nominal {L:.0f})")
dim(ax, (L + 20, -hi), (L + 20, hi), -8, f"{2*hi:.0f} inner")
dim(ax, (bxp, po + 4), (L, po + 4), 6, f"{SW['brace_from_axle']:.0f}")
note(ax, (L - SW["bolt_x"], -hi - SW["plate_t"]), (L - 170, -122), "torque plates bolt through the dropout plates (M8 slot)")
note(ax, (L - SW["brake_stay_from_axle"], hi + 10), (L - 230, 118), "brake torque stay tab 120 from axle (brake side)")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 11. controller enclosure + pinout
fig, fr = sheet("Controller enclosure and connectors", "CD70EV-301", "6063-T5 extrusion, end caps 6061, black anodize", 1, "1:3",
                notes="Extrusion 260 x 225 x 72 outer, 11 fins 15 mm on the base. PCB 240 x 205 bolted to the base through a\n"
                      "1.5 W/mK insulating gap pad (3 kV). Power end cap: 5 x M16 IP68 glands (B+, B-, U, V, W). Signal end cap:\n"
                      "main 16-pin and 6-pin sensor connectors facing down. Seal end caps with silicone gasket. IP65 target.")
ax = view(fig, [0.05, 0.45, 0.45, 0.48], (-140, 140), (-20, 90), "Side view")
ax.add_patch(Rectangle((-130, 0), 260, 72, fc="#ccc", ec="k"))
for i in range(11):
    ax.add_patch(Rectangle((-130, -15), 260, 0.01, ec="k"))
ax.add_patch(Rectangle((-130, -15), 260, 15, fc="#ddd", ec="k", hatch="|||"))
dim(ax, (-130, 75), (130, 75), 5, "260")
dim(ax, (-135, -15), (-135, 72), 3, "87")
pin = ["J3 main harness (16): 1 KSI  2 GND  3 +5V sens  4 THR  5 BRK_L  6 BRK_H  7 SPD_L  8 SPD_H",
       "                      9 REV  10 PARK  11 CRUISE  12 STAND  13 THEFT  14 SPD_OUT  15 DISPLAY  16 GND",
       "J5 motor sensors (6): 1 +5V  2 GND  3 HALL_A  4 HALL_B  5 HALL_C  6 NTC",
       "J6 config (4): 1 3.3V  2 TX  3 RX  4 GND        J7 CAN (3): 1 CANH  2 CANL  3 GND",
       "J4 SWD (5): 1 3.3V  2 SWDIO  3 SWCLK  4 NRST  5 GND",
       "Power studs M6: B+ (red), B- (black), U (yellow), V (green), W (blue)"]
for i, t in enumerate(pin):
    fr.text(215, 270 - i * 7, t, fontsize=7.5, family="monospace")
pdf.savefig(fig); plt.close(fig)

# ================================================================ 12. PCB placement / 13. wiring
for pn, title, path, notes_ in (
        ("CD70EV-302", "Controller PCB placement", os.path.join(ROOT, "controller", "kicad", "board_preview.png"),
         "Board 240 x 205, 4 layers 2 oz. All parts placed; nets assigned; GND (In1) and VBAT (In2) planes poured.\n"
         "Routing: power paths as pours + soldered bus bars per controller/README.md section 5; signals by layout tech.\n"
         "Gate network per FET: 4.7 ohm on, 1 ohm + MBR0540 off, 10 nF G-S, dead time 1.0 us (SPICE-checked)."),
        ("CD70EV-401", "Vehicle wiring diagram", os.path.join(ROOT, "integration", "out", "harness_diagram.png"),
         "Wire list with gauges, colours and fuses: integration/out/wire_list.csv")):
    fig, fr = sheet(title, pn, "-", 1, "NTS", notes=notes_)
    if os.path.exists(path):
        ax = fig.add_axes([0.04, 0.22, 0.92, 0.74]); ax.imshow(mpimg.imread(path)); ax.axis("off")
    pdf.savefig(fig); plt.close(fig)

pdf.close()
print("wrote", os.path.join(HERE, "CD70-EV_drawings.pdf"))
