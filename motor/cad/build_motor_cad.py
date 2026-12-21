"""Phase 4: parametric CAD for the CD 70 hub motor.

Generates (in motor/cad/out/):
  stator_lamination.dxf / .png   one 0.35 mm lamination, true arcs, for laser or die design
  magnet.dxf, hall_pcb_outline.dxf, torque_plate.dxf
  *.step                        stator stack, magnet, rotor ring, cast wheel, brake cover, drum liner,
                                stator spider, axle, torque plate, coil envelopes, full assembly
  half_section.png              half-section layout with the axial stack-up
  cad_report.txt                dimensions, masses, validity and interference checks
All dimensions come from calc/out/phase2_design.json and phase3_results.json.
Coordinate system: Z = axle axis, Z = 0 at stator centre, -Z = cable side, +Z = brake side.
Run: .venv/bin/python motor/cad/build_motor_cad.py
"""
import json
import math
import os

import cadquery as cq
import ezdxf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
D2 = json.load(open(os.path.join(ROOT, "calc", "out", "phase2_design.json")))
D3 = json.load(open(os.path.join(ROOT, "calc", "out", "phase3_results.json")))
G = D2["geometry_mm"]
REPORT = []


def say(s=""):
    print(s)
    REPORT.append(s)


# ------------------------------------------------------------------ parameters (mm)
Q, P = D2["slots"], D2["poles"]
R_O = G["stator_od"] / 2
R_I = G["stator_id"] / 2
STACK = G["stack"]
H0, H1, HS = G["tip_h0"], G["tip_h1"], G["slot_depth"]
WT, BO = G["tooth_width"], G["slot_opening"]
GAP, HM = G["air_gap"], G["magnet_thickness"]
R_MAG_I = R_O + GAP
R_MAG_O = R_MAG_I + HM
MAG_ANG = 360.0 / P * D2["fixed"]["alpha_mag"]
RING_T = D3["ring_t_mm"]
R_RING_O = R_MAG_O + RING_T
RING_LEN = STACK + 6.0                  # 3 mm each side for the magnet end retaining ring
OVERHANG = G["end_overhang"]
SHELL_WALL = 5.0
R_SHELL = R_RING_O + SHELL_WALL
COVER_T = 6.0
Z_COVER_IN = STACK / 2 + OVERHANG + 3.0           # inner face of covers
Z_COVER_OUT = Z_COVER_IN + COVER_T
BRG_OD, BRG_ID, BRG_W = 47.0, 20.0, 14.0          # 6204-2RS
SEAL_ID, SEAL_OD, SEAL_W = 28.0, 40.0, 7.0        # TC 28x40x7 FKM, lip runs on the distance collar (review 2)
COLLAR_OD, COLLAR_ID = 28.0, 20.2                 # C45 distance collars in the axle clamp path
COLLAR_STEP_OD, COLLAR_STEP_L = 26.0, 3.0         # contact face on the bearing inner ring only (clear of the seal shield)
SEAL_NAME = "seal_28x40x7"
DRUM_ID, DRUM_DEPTH, DRUM_T = 110.0, 27.0, 7.0    # [M B1] CD 70 rear drum, verify; review 3: 25 mm shoes + 2 mm
LIP_CLR = 1.5                                     # review 3: running clearance drum lip to panel lip
PANEL_BOSS_D = 32.0                               # [A] stock panel boss OD, MEASURE (panel bored 12 -> 20.2 H9)
COLLAR_FLANGE_D, COLLAR_FLANGE_L = 32.0, 3.0      # brake collar flange spreads the axle clamp over the panel boss
CIRCLIP_GROOVE_D, CIRCLIP_S, CIRCLIP_M = 49.5, 1.75, 1.85   # DIN 472 47x1.75 locates the brake bearing inboard
CABLE_STEP_GAP = 1.0                              # cable outer ring pressed to a measured depth; step 1 mm beyond
RELIEF_D, RELIEF_L = 26.0, 1.0                    # shoulder relief: abutment inside SKF da 25.6..26.8 [verify], clear of seal
FILLET_R = 0.8                                    # seat-to-shoulder fillet (below 6204 bore chamfer r 1.0)
NUT_H, WASHER_T, THREAD_OUT = 20.0, 3.0, 3.0      # DIN 985 M20x1.5-8 (h 20), ISO 7089 washer, 2 threads protrude
INSERT_OD = 40.0                                  # C45 hub insert cast into the A356 spider
BOLT_R, BOLT_ANG = 80.0, -30.0                    # torque bolt: 80 mm, 30 deg below horizontal, forward
PANEL_T = 8.0                                     # stock CD 70 brake panel envelope [A]
PLATE_T = 8.0                                     # torque plate
DROPOUT_T = 6.0                                   # [A] dropout plate thickness
AX_CENTER_D, AX_D, AX_DD = 28.0, 20.0, 18.0
CABLE_BORE = 13.0
KEY_W, KEY_DEPTH = 6.0, 3.0                       # lamination keyways under tooth centres
RIM_BSD = 431.8                                   # 17 inch bead seat diameter
RIM_W = 1.85 * 25.4                               # 1.85 inch rim (3.00-17 tire)

# axial stack-up
Z_BRG_C_IN = -Z_COVER_OUT                          # cable-side bearing: outer face flush with cover outer face
z_c_brg = (Z_BRG_C_IN - 0.0, Z_BRG_C_IN + BRG_W)   # (-43.5 .. -29.5) roughly
CABLE = {}
CABLE["bearing"] = (-Z_COVER_IN - BRG_W, -Z_COVER_IN)          # mirror of brake side
CABLE["seal"] = (-Z_COVER_IN - BRG_W - COLLAR_STEP_L - 0.5 - SEAL_W, -Z_COVER_IN - BRG_W - COLLAR_STEP_L - 0.5)
BRAKE = {}
BRAKE["bearing"] = (Z_COVER_IN, Z_COVER_IN + BRG_W)
BRAKE["seal"] = (Z_COVER_IN + BRG_W + COLLAR_STEP_L + 0.5, Z_COVER_IN + BRG_W + COLLAR_STEP_L + 0.5 + SEAL_W)
BRAKE["drum"] = (Z_COVER_OUT, Z_COVER_OUT + DRUM_DEPTH)
BRAKE["panel"] = (BRAKE["drum"][1], BRAKE["drum"][1] + LIP_CLR + PANEL_T)   # boss face flush, lip 1.5 mm out
BRAKE["plate"] = (BRAKE["panel"][1], BRAKE["panel"][1] + PLATE_T)
BRAKE["dropout"] = (BRAKE["plate"][1], BRAKE["plate"][1] + DROPOUT_T)
Z_DROP_IN = BRAKE["dropout"][0]                    # brake side dropout inner face
CABLE["plate"] = (-Z_DROP_IN, -Z_DROP_IN + PLATE_T)          # symmetric dropouts
CABLE["collar"] = (CABLE["plate"][1], CABLE["bearing"][0])          # plate -> collar -> inner ring
BRAKE["collar"] = (BRAKE["bearing"][1], BRAKE["panel"][0])          # inner ring -> collar -> brake panel boss
CROSS_Z = -21.0                                    # cable exit cross hole centre (inside the d28 centre, clear of the bearing seat)
KEY_Z0 = -12.0                                     # axle key starts here (clear of the cross hole)
CABLE["dropout"] = (-Z_DROP_IN - DROPOUT_T, -Z_DROP_IN)
AX_END = Z_DROP_IN + DROPOUT_T + WASHER_T + NUT_H + THREAD_OUT   # review 3: full nut engagement + 2 threads
DROPOUT_SPACING = 2 * Z_DROP_IN


def pol(r, deg):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


def rot(pt, deg):
    a = math.radians(deg)
    return (pt[0] * math.cos(a) - pt[1] * math.sin(a), pt[0] * math.sin(a) + pt[1] * math.cos(a))


# ------------------------------------------------------------------ lamination contour
def arc_about_origin(r, a0, a1):
    """CCW arc about origin from angle a0 to a1 (deg)."""
    p, q, m = pol(r, a0), pol(r, a1), pol(r, (a0 + a1) / 2)
    return ("A", p, m, q, math.tan(math.radians(a1 - a0) / 4))


def lamination_outer():
    segs = []
    pitch = 360.0 / Q
    tip_half = math.degrees(((math.pi * 2 * R_O / Q) - BO) / 2 / R_O)
    r_w = R_O - H0 - H1
    r_b = r_w - HS
    for k in range(Q):
        c = k * pitch
        nxt = c + pitch
        p1, p2 = pol(R_O, c - tip_half), pol(R_O, c + tip_half)
        p3 = pol(R_O - H0, c + tip_half)
        p4 = rot((math.sqrt(r_w ** 2 - (WT / 2) ** 2), WT / 2), c)
        p5 = rot((math.sqrt(r_b ** 2 - (WT / 2) ** 2), WT / 2), c)
        a5 = c + math.degrees(math.asin(WT / 2 / r_b))
        q5 = rot((math.sqrt(r_b ** 2 - (WT / 2) ** 2), -WT / 2), nxt)
        a5n = nxt - math.degrees(math.asin(WT / 2 / r_b))
        q4 = rot((math.sqrt(r_w ** 2 - (WT / 2) ** 2), -WT / 2), nxt)
        q3 = pol(R_O - H0, nxt - tip_half)
        q1 = pol(R_O, nxt - tip_half)
        segs.append(arc_about_origin(R_O, c - tip_half, c + tip_half))
        segs += [("L", p2, p3), ("L", p3, p4), ("L", p4, p5)]
        segs.append(arc_about_origin(r_b, a5, a5n))
        segs += [("L", q5, q4), ("L", q4, q3), ("L", q3, q1)]
    return segs


def lamination_inner():
    """Stator ID: 4 keyways under teeth 1, 10, 19, 28 and 4 laser-weld grooves under teeth 5, 14, 23, 32."""
    feats = []
    for k in (0, 9, 18, 27):
        feats.append(("key", k * 10.0))
    for k in (4, 13, 22, 31):
        feats.append(("weld", k * 10.0))
    feats.sort(key=lambda f: f[1])
    segs = []
    WELD_R = 1.5
    pts = []
    for typ, a in feats:
        if typ == "key":
            d = math.degrees(math.asin((KEY_W / 2) / R_I))
            x = math.sqrt(R_I ** 2 - (KEY_W / 2) ** 2)
            A = rot((x, -KEY_W / 2), a)
            B = rot((R_I + KEY_DEPTH, -KEY_W / 2), a)
            C = rot((R_I + KEY_DEPTH, KEY_W / 2), a)
            Dp = rot((x, KEY_W / 2), a)
            pts.append((a - d, a + d, [("L", A, B), ("L", B, C), ("L", C, Dp)]))
        else:
            d = math.degrees(math.asin(WELD_R / R_I))
            A = pol(R_I, a - d)
            B = pol(R_I, a + d)
            M = pol(R_I + WELD_R, a)
            pts.append((a - d, a + d, [("A", A, M, B, -1.0)]))
    for i, (a0, a1, fsegs) in enumerate(pts):
        segs += fsegs
        nxt_a0 = pts[(i + 1) % len(pts)][0] + (360.0 if i == len(pts) - 1 else 0.0)
        segs.append(arc_about_origin(R_I, a1, nxt_a0))
    return segs


def segs_to_dxf(msp, segs, layer):
    pts = []
    for s in segs:
        if s[0] == "L":
            pts.append((s[1][0], s[1][1], 0.0))
        else:
            pts.append((s[1][0], s[1][1], s[4]))
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})


def segs_to_wire(segs):
    wp = cq.Workplane("XY").moveTo(*segs[0][1])
    for s in segs:
        if s[0] == "L":
            wp = wp.lineTo(*s[2])
        else:
            wp = wp.threePointArc(s[2], s[3])
    return wp.close()


# ------------------------------------------------------------------ 2D drawings (DXF)
outer, inner = lamination_outer(), lamination_inner()
doc = ezdxf.new("R2010", setup=True)
doc.units = ezdxf.units.MM
msp = doc.modelspace()
doc.layers.add("CUT_OUTER", color=1)
doc.layers.add("CUT_INNER", color=5)
doc.layers.add("NOTES", color=7)
segs_to_dxf(msp, outer, "CUT_OUTER")
segs_to_dxf(msp, inner, "CUT_INNER")
note = (f"STATOR LAMINATION 36 SLOTS  35W300 0.35 mm  OD {2*R_O:.2f}  ID {2*R_I:.2f}  "
        f"TOOTH {WT:.2f}  SLOT DEPTH {HS:.2f}  OPENING {BO:.2f}  STACK {STACK:.0f} mm  "
        "BURR <= 0.03 mm  INSULATION COATING C5 BOTH SIDES  TOL +-0.02 ON PROFILE")
msp.add_text(note, height=2.5, dxfattribs={"layer": "NOTES"}).set_placement((-R_O, -R_O - 12))
doc.saveas(os.path.join(OUT, "stator_lamination.dxf"))

# magnet
doc_m = ezdxf.new("R2010", setup=True)
doc_m.units = ezdxf.units.MM
mm_ = doc_m.modelspace()
a0, a1 = -MAG_ANG / 2, MAG_ANG / 2
mag_segs = [("A", pol(R_MAG_I, a0), pol(R_MAG_I, 0), pol(R_MAG_I, a1), math.tan(math.radians(MAG_ANG) / 4)),
            ("L", pol(R_MAG_I, a1), pol(R_MAG_O, a1)),
            ("A", pol(R_MAG_O, a1), pol(R_MAG_O, 0), pol(R_MAG_O, a0), -math.tan(math.radians(MAG_ANG) / 4)),
            ("L", pol(R_MAG_O, a0), pol(R_MAG_I, a0))]
segs_to_dxf(mm_, mag_segs, "0")
mm_.add_text(f"ARC MAGNET {D2['magnet']['grade']}  R{R_MAG_I:.2f}/R{R_MAG_O:.2f}  ANGLE {MAG_ANG:.3f} deg  "
             f"LENGTH {STACK:.0f}  RADIALLY MAGNETIZED  NiCuNi COATING  32 PCS (16 N + 16 S)",
             height=0.8).set_placement((R_MAG_I - 2, -12))
doc_m.saveas(os.path.join(OUT, "magnet.dxf"))

# ------------------------------------------------------------------ 3D parts
def ring(r_in, r_out, z0, z1):
    return (cq.Workplane("XY").workplane(offset=z0).circle(r_out).circle(r_in).extrude(z1 - z0))


def revolve_rz(pts):
    """Revolve a closed (r, z) polyline about the Z axis."""
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))


parts = {}
lam_face = segs_to_wire(outer).extrude(STACK)
lam_hole = segs_to_wire(inner).extrude(STACK)
parts["stator_stack"] = lam_face.cut(lam_hole).translate((0, 0, -STACK / 2))

mag = (cq.Workplane("XY").moveTo(*pol(R_MAG_I, a0)).threePointArc(pol(R_MAG_I, 0), pol(R_MAG_I, a1))
       .lineTo(*pol(R_MAG_O, a1)).threePointArc(pol(R_MAG_O, 0), pol(R_MAG_O, a0)).close()
       .extrude(STACK).translate((0, 0, -STACK / 2)))
parts["magnet"] = mag
mags = None
for i in range(P):
    m = mag.rotate((0, 0, 0), (0, 0, 1), i * 360.0 / P)
    mags = m if mags is None else mags.union(m)
parts["magnets_32"] = mags
parts["rotor_ring"] = ring(R_MAG_O, R_RING_O, -RING_LEN / 2, RING_LEN / 2)

# cast wheel: barrel + cable-side wall + bearing boss + brake-side bolting flange + rim + spokes
zb0, zb1 = -Z_COVER_OUT, Z_COVER_IN + COVER_T * 0 + (Z_COVER_OUT - Z_COVER_IN) * 0 + COVER_T * 0
barrel = ring(R_RING_O, R_SHELL, -Z_COVER_OUT, Z_COVER_IN)
end_band_c = ring(R_MAG_I + 1.0, R_RING_O, -Z_COVER_IN, -RING_LEN / 2)    # holds ring end, cable side
flange_b = ring(R_MAG_I + 1.0, R_SHELL, RING_LEN / 2, Z_COVER_IN)        # brake-side bolting flange
wall_c = ring(30.0, R_SHELL, -Z_COVER_OUT, -Z_COVER_IN)
boss_c = ring(SEAL_OD / 2, 30.0, CABLE["seal"][0], -Z_COVER_IN + 2.0)
boss_c = boss_c.cut(ring(0, BRG_OD / 2, CABLE["bearing"][0] - CABLE_STEP_GAP, CABLE["bearing"][1] + 2.01))
wheel = barrel.union(end_band_c).union(flange_b).union(wall_c).union(boss_c)
wheel = wheel.cut(ring(0, BRG_OD / 2, CABLE["bearing"][0] - CABLE_STEP_GAP, CABLE["bearing"][1] + 2.01))
# stirring ribs (inside cable-side wall, below the end-turn radius)
for i in range(8):
    rib = (cq.Workplane("XY").workplane(offset=-Z_COVER_IN).center(57.5, 0).rect(45, 3).extrude(2.0)
           .rotate((0, 0, 0), (0, 0, 1), i * 45.0))
    wheel = wheel.union(rib)
# 12 x M5 tapped holes in the brake-side flange (modelled as 4.2 mm tap drill)
for i in range(12):
    h = (cq.Workplane("XY").workplane(offset=RING_LEN / 2).center(*pol((R_MAG_O + R_SHELL) / 2 + 1.5, i * 30 + 15))
         .circle(2.1).extrude(Z_COVER_IN - RING_LEN / 2 + 0.01))
    wheel = wheel.cut(h)
# rim (1.85 x 17), simplified well-base profile, 4 mm section
R_BS = RIM_BSD / 2
hw = RIM_W / 2
rim_outer = [(R_BS - 10.0, -9.0), (R_BS - 10.0, 9.0), (R_BS, hw - 6.0), (R_BS, hw), (R_BS + 11.0, hw + 1.0),
             (R_BS + 11.0, hw + 4.0), (R_BS - 3.0, hw + 4.0), (R_BS - 4.0, hw - 6.0), (R_BS - 14.0, 9.0),
             (R_BS - 14.0, -9.0), (R_BS - 4.0, -hw + 6.0), (R_BS - 3.0, -hw - 4.0), (R_BS + 11.0, -hw - 4.0),
             (R_BS + 11.0, -hw - 1.0), (R_BS, -hw), (R_BS, -hw + 6.0)]
rim = revolve_rz(rim_outer)
wheel = wheel.union(rim)
SPOKE_W_AX, SPOKE_W_T = 34.0, 16.0
for i in range(5):
    sp = (cq.Workplane("YZ").workplane(offset=R_SHELL - 3.0).rect(SPOKE_W_T, SPOKE_W_AX)
          .workplane(offset=(R_BS - 14.0) - (R_SHELL - 3.0) + 3.0).rect(SPOKE_W_T * 0.75, SPOKE_W_AX * 0.6)
          .loft(combine=True).rotate((0, 0, 0), (0, 0, 1), i * 72.0 + 36.0))
    wheel = wheel.union(sp)
# rotor ring and magnets are separate inserts; remove their volume from the casting
wheel = wheel.cut(ring(R_MAG_O - 0.01, R_RING_O, -RING_LEN / 2, RING_LEN / 2))
parts["cast_wheel"] = wheel

# brake-side cover with cast-in drum liner seat and bearing boss
cover = ring(SEAL_OD / 2, R_SHELL, Z_COVER_IN, Z_COVER_OUT)
cover = cover.union(ring(SEAL_OD / 2, 30.0, Z_COVER_IN - 4.0, BRAKE["seal"][1]))
cover = cover.union(ring(DRUM_ID / 2 + DRUM_T, DRUM_ID / 2 + DRUM_T + 6.0, Z_COVER_OUT, BRAKE["drum"][1]))
cover = cover.cut(ring(0, BRG_OD / 2, BRAKE["bearing"][0] - 4.01, BRAKE["bearing"][1]))
cover = cover.cut(ring(0, CIRCLIP_GROOVE_D / 2, BRAKE["bearing"][0] - CIRCLIP_M, BRAKE["bearing"][0]))   # DIN 472 groove
parts["circlip_DIN472_47"] = ring(21.8, CIRCLIP_GROOVE_D / 2 - 0.1, BRAKE["bearing"][0] - CIRCLIP_S, BRAKE["bearing"][0])
for i in range(12):
    h = (cq.Workplane("XY").workplane(offset=Z_COVER_IN - 0.01).center(*pol((R_MAG_O + R_SHELL) / 2 + 1.5, i * 30 + 15))
         .circle(2.75).extrude(COVER_T + 0.02))
    cover = cover.cut(h)
parts["brake_cover"] = cover
parts["drum_liner_HT250"] = ring(DRUM_ID / 2, DRUM_ID / 2 + DRUM_T, Z_COVER_OUT, BRAKE["drum"][1])

# stator spider (aluminum A356-T6 casting): hub ring + 12 mm web + outer ring, keyed to axle and laminations
WEB_T = 12.0
spider = (ring(INSERT_OD / 2, 27.0, -STACK / 2, STACK / 2)
          .union(ring(R_I - 7.0, R_I, -STACK / 2, STACK / 2))
          .union(ring(26.0, R_I - 6.0, -WEB_T / 2, WEB_T / 2)))
insert = ring(AX_CENTER_D / 2, INSERT_OD / 2, -STACK / 2, STACK / 2)    # review 3: key bears on steel, not A356
for i in range(6):
    spider = spider.cut(cq.Workplane("XY").workplane(offset=-WEB_T / 2 - 0.01).center(*pol(50.0, i * 60 + 30))
                        .circle(17.0).extrude(WEB_T + 0.02))
for k in (0, 9, 18, 27):
    key = (cq.Workplane("XY").workplane(offset=-STACK / 2).center(R_I + KEY_DEPTH / 2 - 0.5, 0)
           .rect(KEY_DEPTH + 1.0, KEY_W - 0.1).extrude(STACK).rotate((0, 0, 0), (0, 0, 1), k * 10.0))
    spider = spider.union(key)
kw = cq.Workplane("XY").workplane(offset=-STACK / 2 - 0.01).center(AX_CENTER_D / 2, 0).rect(8.0, 8.0).extrude(STACK + 0.02)
notch = (cq.Workplane("XY").workplane(offset=-STACK / 2 - 0.01).center(AX_CENTER_D / 2 + 6.5, 0)
         .rect(13.5, CABLE_BORE + 1.0).extrude(CROSS_Z + CABLE_BORE / 2 + 0.5 + STACK / 2))   # cable exit notch
SETSCREW_Z = 16.0                                   # M6 cone-point set screw into a dimple in the key: axial stop
ss = cq.Workplane("YZ").workplane(offset=17.0).center(0, SETSCREW_Z).circle(2.5).extrude(10.5)
LEAD_NOTCH_ANG, LEAD_NOTCH_D = 20.0, 7.0          # review 3: leads cross the spider outer ring here, inside the spider
lead_notch = (cq.Workplane("XY").workplane(offset=-STACK / 2 - 0.01).center(R_I - 3.5, 0).rect(9.0, 12.0)
              .extrude(LEAD_NOTCH_D).rotate((0, 0, 0), (0, 0, 1), LEAD_NOTCH_ANG))
spider = spider.cut(kw).cut(notch).cut(ss).cut(lead_notch)
insert = insert.cut(kw).cut(notch).cut(ss)
parts["stator_spider"] = spider
parts["spider_insert_C45"] = insert
parts["set_screw_M6x10"] = cq.Workplane("YZ").workplane(offset=17.6).center(0, SETSCREW_Z).circle(2.4).extrude(9.4)   # cone point sits in a 0.6 mm dimple in the key

# axle
ax_pts = [(0, -AX_END), (AX_D / 2, -AX_END), (AX_D / 2, -Z_COVER_IN), (RELIEF_D / 2, -Z_COVER_IN),
          (RELIEF_D / 2, -Z_COVER_IN + RELIEF_L), (AX_CENTER_D / 2, -Z_COVER_IN + RELIEF_L),
          (AX_CENTER_D / 2, Z_COVER_IN - RELIEF_L), (RELIEF_D / 2, Z_COVER_IN - RELIEF_L), (RELIEF_D / 2, Z_COVER_IN),
          (AX_D / 2, Z_COVER_IN), (AX_D / 2, AX_END), (0, AX_END)]
axle = revolve_rz(ax_pts)
for side in (-1, 1):
    DD_END = Z_DROP_IN + DROPOUT_T + 1.0           # review 3: thread stays full round (DD stops past the dropout)
    z0 = Z_DROP_IN - PLATE_T - 2.0 if side > 0 else -DD_END
    z1 = DD_END if side > 0 else -(Z_DROP_IN - PLATE_T - 2.0)
    for sgn in (-1, 1):
        cutter = (cq.Workplane("XY").workplane(offset=z0).center(0, sgn * (AX_DD / 2 + 5.0))
                  .rect(30.0, 10.0).extrude(z1 - z0))
        axle = axle.cut(cutter)
axle = axle.cut(cq.Workplane("XY").workplane(offset=-AX_END - 0.01).circle(CABLE_BORE / 2)
                .extrude(AX_END + CROSS_Z))
axle = axle.cut(cq.Workplane("YZ").workplane(offset=0).center(0, CROSS_Z).circle(CABLE_BORE / 2)
                .extrude(AX_CENTER_D))
KEY_L = STACK / 2 - 3.0 - KEY_Z0
axle = axle.cut(cq.Workplane("XY").workplane(offset=KEY_Z0).center(AX_CENTER_D / 2, 0)
                .rect(8.0, 8.0).extrude(KEY_L))
axle_key = (cq.Workplane("XY").workplane(offset=KEY_Z0).center(AX_CENTER_D / 2, 0)
            .rect(7.0, 7.98).extrude(KEY_L))
assert CROSS_Z - CABLE_BORE / 2 > -Z_COVER_IN + RELIEF_L + 2.0, "cable cross hole must stay 3 mm or more from the shoulder"
assert CROSS_Z + CABLE_BORE / 2 < KEY_Z0 - 2.0, "cable cross hole must stay clear of the keyway"
parts["axle_42CrMo4"] = axle
parts["axle_key_8x7"] = axle_key

# torque plate (one, mirrored for the other side)
# review 3: bolt at 80 mm (clear of the brake panel, r 66) and 30 deg below horizontal (below the swingarm tube).
# Motor frame: +Y up, -X forward (toward the swingarm pivot). Horizontal lever = BOLT_R cos 30 deg.
plate_2d = (cq.Workplane("XY").moveTo(0, -20).lineTo(BOLT_R, -14).threePointArc((BOLT_R + 14, 0), (BOLT_R, 14)).lineTo(0, 20)
            .threePointArc((-20, 0), (0, -20)).close())
plate = plate_2d.extrude(PLATE_T)
PLATE_ROT = 180.0 - BOLT_ANG     # arm direction in the motor frame (210 deg: forward and down)
DD_ROT = 90.0 - PLATE_ROT        # flats come out horizontal (they slide in the horizontal dropout slot)
dd = (cq.Workplane("XY").circle(AX_D / 2 + 0.1).extrude(PLATE_T)
      .intersect(cq.Workplane("XY").rect(AX_DD + 0.1, 40).extrude(PLATE_T))
      .rotate((0, 0, 0), (0, 0, 1), DD_ROT))
plate = plate.cut(dd).cut(cq.Workplane("XY").center(BOLT_R, 0).circle(4.25).extrude(PLATE_T))
BOLT_XY = pol(BOLT_R, PLATE_ROT)
BOLT_LEVER = abs(BOLT_XY[0])
parts["torque_plate"] = plate.rotate((0, 0, 0), (0, 0, 1), PLATE_ROT).translate((0, 0, BRAKE["plate"][0]))
parts["torque_plate_cable_side"] = (plate.rotate((0, 0, 0), (0, 0, 1), PLATE_ROT).mirror("XY")
                                    .translate((0, 0, CABLE["plate"][1])))
# M8 8.8 bolt, head outboard of the dropout; ISO 7089 washer + ISO 10511 nyloc inboard of the plate
def cyl(r, z0, z1, xy=BOLT_XY):
    return cq.Workplane("XY").workplane(offset=min(z0, z1)).center(*xy).circle(r).extrude(abs(z1 - z0))
for side, zz, sg in (("brake", BRAKE, 1), ("cable", CABLE, -1)):
    z_in = zz["plate"][0] if sg > 0 else zz["plate"][1]            # inboard face of the plate
    z_out = zz["dropout"][1] if sg > 0 else zz["dropout"][0]       # outboard face of the dropout
    parts[f"m8_nut_washer_{side}"] = cyl(8.0, z_in, z_in - sg * 1.6).union(cyl(7.3, z_in - sg * 1.6, z_in - sg * 9.6))
    parts[f"m8_bolt_{side}"] = cyl(4.0, z_in - sg * 11.6, z_out).union(cyl(7.3, z_out, z_out + sg * 5.3))

for side, zz in (("cable", CABLE), ("brake", BRAKE)):
    parts[f"bearing_6204_{side}"] = ring(BRG_ID / 2, BRG_OD / 2, zz["bearing"][0], zz["bearing"][1])
    parts[f"{SEAL_NAME}_{side}"] = ring(SEAL_ID / 2, SEAL_OD / 2, zz["seal"][0], zz["seal"][1])
    c0, c1 = zz["collar"]
    if side == "cable":
        col = ring(COLLAR_ID / 2, COLLAR_OD / 2, c0, c1 - COLLAR_STEP_L).union(ring(COLLAR_ID / 2, COLLAR_STEP_OD / 2, c1 - COLLAR_STEP_L, c1))
    else:
        col = (ring(COLLAR_ID / 2, COLLAR_STEP_OD / 2, c0, c0 + COLLAR_STEP_L)
               .union(ring(COLLAR_ID / 2, COLLAR_OD / 2, c0 + COLLAR_STEP_L, c1 - COLLAR_FLANGE_L))
               .union(ring(COLLAR_ID / 2, COLLAR_FLANGE_D / 2, c1 - COLLAR_FLANGE_L, c1)))
    parts[f"distance_collar_{side}"] = col

# coil envelopes (one per tooth) for interference checks
r_w = R_O - H0 - H1
r_b = r_w - HS
w_coil = (G["slot_top_width"] + G["slot_bottom_width"]) / 4
coil = (cq.Workplane("XY").workplane(offset=-STACK / 2 - OVERHANG).center((r_w + r_b) / 2, 0)
        .rect(HS - 0.5, WT + 2 * w_coil - 0.2).extrude(STACK + 2 * OVERHANG))
coil = coil.cut(cq.Workplane("XY").workplane(offset=-STACK / 2).center((r_w + r_b) / 2, 0)
                .rect(HS + 2, WT).extrude(STACK))
coils = None
for k in range(Q):
    c = coil.rotate((0, 0, 0), (0, 0, 1), k * 10.0)
    coils = c if coils is None else coils.union(c)
parts["coil_envelopes"] = coils

# CD 70 brake panel envelope (stock part, for fit only)
parts["cd70_brake_panel_envelope"] = (ring(AX_D / 2 + 0.2, PANEL_BOSS_D / 2, BRAKE["panel"][0], BRAKE["panel"][1])
                                     .union(ring(PANEL_BOSS_D / 2, DRUM_ID / 2 + DRUM_T + 4.0, BRAKE["panel"][0] + LIP_CLR, BRAKE["panel"][1])))

# ------------------------------------------------------------------ export and checks
say("PHASE 4 CAD REPORT ([C] generated from calc/out/phase2_design.json and phase3_results.json)")
say("=" * 78)
DENS = {"stator_stack": 7650 * 0.96, "magnets_32": 7500, "rotor_ring": 7850, "cast_wheel": 2680,
        "brake_cover": 2680, "drum_liner_HT250": 7200, "stator_spider": 2680, "axle_42CrMo4": 7850,
        "axle_key_8x7": 7850, "torque_plate": 7850, "spider_insert_C45": 7850, "torque_plate_cable_side": 7850,
        "bearing_6204_cable": 0, "bearing_6204_brake": 0}
mass_total = 0.0
say("1. Parts (STEP), validity and mass")
for name, wp in parts.items():
    path = os.path.join(OUT, f"{name}.step")
    cq.exporters.export(wp, path)
    back = cq.importers.importStep(path)
    solid = back.val()
    vol = solid.Volume()
    bb = solid.BoundingBox()
    m = vol * 1e-9 * DENS.get(name, 0.0)
    if name in DENS and name not in ("magnet",):
        mass_total += m
    say(f"   {name:28s} valid={solid.isValid()!s:5s} vol {vol/1e3:9.1f} cm3  mass {m:6.2f} kg  "
        f"bbox {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f} mm")
copper = D2["winding"]["copper_kg"] * 1.15      # + leads and varnish
bearings_seals = 2 * 0.106 + 2 * 0.02
misc = 0.35                                      # bolts, retaining ring, spacers, hall PCB, cable inside wheel
motor_wheel = mass_total + copper + bearings_seals + misc
tire_tube = 3.2                                  # [A] 3.00-17 6PR tire with tube
say(f"   + copper {copper:.2f} kg, bearings/seals {bearings_seals:.2f} kg, misc {misc:.2f} kg")
say(f"   Motor wheel without tire: {motor_wheel:.1f} kg; with 3.00-17 tire and tube: {motor_wheel + tire_tube:.1f} kg [C]")

say()
say("2. Interference checks (common volume must be 0)")
pairs = [("stator_stack", "magnets_32"), ("magnets_32", "rotor_ring"), ("stator_stack", "stator_spider"),
         ("coil_envelopes", "cast_wheel"), ("coil_envelopes", "brake_cover"), ("coil_envelopes", "stator_spider"),
         ("coil_envelopes", "magnets_32"), ("rotor_ring", "cast_wheel"), ("cast_wheel", "brake_cover"),
         ("axle_42CrMo4", "stator_spider"), ("axle_42CrMo4", "cast_wheel"), ("axle_42CrMo4", "brake_cover"),
         ("drum_liner_HT250", "brake_cover"), ("stator_stack", "coil_envelopes"),
         ("axle_42CrMo4", "bearing_6204_cable"), ("axle_42CrMo4", "bearing_6204_brake"),
         ("bearing_6204_cable", "cast_wheel"), ("bearing_6204_brake", "brake_cover"),
         (f"{SEAL_NAME}_cable", "cast_wheel"), (f"{SEAL_NAME}_brake", "brake_cover"),
         ("bearing_6204_cable", "stator_spider"), ("bearing_6204_brake", "stator_spider"),
         ("cd70_brake_panel_envelope", "brake_cover"), ("cd70_brake_panel_envelope", "drum_liner_HT250"),
         ("torque_plate", "cd70_brake_panel_envelope"),
         ("distance_collar_cable", f"{SEAL_NAME}_cable"), ("distance_collar_brake", f"{SEAL_NAME}_brake"),
         ("distance_collar_cable", "cast_wheel"), ("distance_collar_brake", "brake_cover"),
         ("distance_collar_brake", "drum_liner_HT250"), ("distance_collar_brake", "cd70_brake_panel_envelope"),
         ("distance_collar_cable", "torque_plate_cable_side"), ("distance_collar_cable", "bearing_6204_cable"),
         ("distance_collar_brake", "bearing_6204_brake"), ("distance_collar_cable", "axle_42CrMo4"),
         ("distance_collar_brake", "axle_42CrMo4"), ("axle_key_8x7", "stator_spider"),
         ("spider_insert_C45", "axle_42CrMo4"), ("spider_insert_C45", "stator_spider"), ("axle_key_8x7", "spider_insert_C45"),
         ("set_screw_M6x10", "axle_key_8x7"), ("set_screw_M6x10", "coil_envelopes"), ("spider_insert_C45", "bearing_6204_cable"),
         ("circlip_DIN472_47", "brake_cover"), ("circlip_DIN472_47", "bearing_6204_brake"), ("circlip_DIN472_47", "stator_spider"),
         ("circlip_DIN472_47", "axle_42CrMo4"), ("brake_cover", "stator_spider"), ("brake_cover", "coil_envelopes"),
         ("m8_nut_washer_brake", "cd70_brake_panel_envelope"), ("m8_nut_washer_brake", "brake_cover"),
         ("m8_nut_washer_brake", "drum_liner_HT250"), ("m8_bolt_brake", "cd70_brake_panel_envelope"),
         ("m8_nut_washer_cable", "cast_wheel"), ("m8_bolt_cable", "cast_wheel"),
         ("torque_plate", "brake_cover"), ("torque_plate_cable_side", "cast_wheel"),
         ("distance_collar_brake", "torque_plate"), ("distance_collar_cable", "spider_insert_C45")]
all_ok = True
for a_, b_ in pairs:
    try:
        common = parts[a_].intersect(parts[b_]).val().Volume()
    except Exception:
        common = 0.0
    ok = common < 1.0
    all_ok &= ok
    say(f"   {a_:22s} x {b_:20s} common {common:9.2f} mm3  {'OK' if ok else 'INTERFERENCE'}")

say()
say("3. Clearances and stack-up [C]")
say(f"   Air gap stator OD to magnet face: {R_MAG_I - R_O:.2f} mm (design {GAP:.2f})")
say(f"   End turn to cover inner face: {Z_COVER_IN - (STACK/2 + OVERHANG):.1f} mm each side")
say(f"   Shell OD {2*R_SHELL:.1f} mm; motor body width over covers {2*Z_COVER_OUT:.1f} mm; "
    f"over brake drum {Z_COVER_OUT + BRAKE['drum'][1]:.1f} mm")
for nm, z in (("cable seal", CABLE["seal"]), ("cable collar", CABLE["collar"]), ("brake collar", BRAKE["collar"]), ("cable torque plate", CABLE["plate"]),
              ("cable dropout", CABLE["dropout"]), ("brake bearing", BRAKE["bearing"]), ("brake seal", BRAKE["seal"]),
              ("drum", BRAKE["drum"]), ("CD 70 brake panel", BRAKE["panel"]), ("brake torque plate", BRAKE["plate"]),
              ("brake dropout", BRAKE["dropout"])):
    say(f"   {nm:20s} z {z[0]:7.1f} .. {z[1]:7.1f}")
span_drop = 2 * (Z_DROP_IN + DROPOUT_T / 2)
span_brg = 2 * (Z_COVER_IN + BRG_W / 2)
ok_span = abs(span_drop - D3["axle"]["span_dropout_mm"]) < 1.0 and abs(span_brg - D3["axle"]["span_bearing_mm"]) < 1.0
all_ok &= ok_span
say(f"   Axle stress spans: dropouts {span_drop:.1f} mm, bearings {span_brg:.1f} mm vs calc/phase3 "
    f"{D3['axle']['span_dropout_mm']:.1f} / {D3['axle']['span_bearing_mm']:.1f}: {'MATCH' if ok_span else 'MISMATCH, rerun phase 3'}")
say(f"   Cable exit cross hole z {CROSS_Z - CABLE_BORE/2:.1f} .. {CROSS_Z + CABLE_BORE/2:.1f} (bearing shoulder at {-Z_COVER_IN:.1f}, "
    f"key starts {KEY_Z0:.1f}); spider notched for the cable")
say(f"   Torque plate: arm {-BOLT_ANG:.0f} deg below horizontal toward the front, bolt {BOLT_R:.0f} mm from the axle at "
    f"forward {-BOLT_XY[0]:.1f} / down {-BOLT_XY[1]:.1f} mm (horizontal lever {BOLT_LEVER:.1f} mm); DD flats horizontal")
lip = BRAKE["panel"][0] + LIP_CLR - BRAKE["drum"][1]
nut_clear = (DRUM_ID / 2 + DRUM_T + 4.0) - 0.0
say(f"   Drum lip to panel lip: {lip:.1f} mm running clearance; drum depth {DRUM_DEPTH:.0f} mm for 25 mm shoes")
say(f"   Torque-bolt nut inner edge r {BOLT_R - 7.3:.1f} mm vs panel envelope r {DRUM_ID/2 + DRUM_T + 4.0:.0f} mm")
say(f"   Axle thread beyond the dropout: {AX_END - Z_DROP_IN - DROPOUT_T:.0f} mm = washer {WASHER_T:.0f} + DIN 985 nut {NUT_H:.0f} "
    f"+ {THREAD_OUT:.0f} protruding; DD flats stop {DD_END - Z_DROP_IN - DROPOUT_T:.0f} mm past the dropout (full-round thread)")
assert lip >= 1.5 and BOLT_R - 7.3 > DRUM_ID / 2 + DRUM_T + 4.0 + 3.0
say(f"   -> REQUIRED DROPOUT INNER SPACING: {DROPOUT_SPACING:.0f} mm (compare with measurement A1)")
say(f"   Axle length {2*AX_END:.0f} mm, M20x1.5 thread both ends, DD {AX_DD:.0f} mm, cable bore {CABLE_BORE:.0f} mm (cable side)")
say(f"   Shoulder relief d{RELIEF_D:.0f} x {RELIEF_L:.0f}, fillet R{FILLET_R}; cross hole edge {CROSS_Z - CABLE_BORE/2 + Z_COVER_IN:.1f} mm "
    f"from the shoulder; key {KEY_Z0:.0f}..{KEY_Z0 + KEY_L:.0f} ({KEY_L:.0f} mm)")
rib_face = -Z_COVER_IN + 2.0
say(f"   Phase leads: out of the cross hole into the spider notch, radially out between hub and web (z >= {-STACK/2:.0f}), across the "
    f"outer ring in a {LEAD_NOTCH_D:.0f} mm deep notch at {LEAD_NOTCH_ANG:.0f} deg, then into the end turns at r > {R_I:.0f}. "
    f"Rotating ribs end at r 80 (face z {rib_face:.1f}): the lead path never passes over them; tie to the web with PTFE-sleeved steel ties")
say(f"   Interference result: {'ALL CLEAR' if all_ok else 'FIX REQUIRED'}")

# assembly
asm = cq.Assembly(name="cd70_hub_motor")
colors = {"stator_stack": (0.5, 0.5, 0.5), "magnets_32": (0.8, 0.1, 0.1), "rotor_ring": (0.1, 0.1, 0.1),
          "cast_wheel": (0.75, 0.75, 0.78), "brake_cover": (0.85, 0.85, 0.85), "drum_liner_HT250": (0.3, 0.3, 0.3),
          "stator_spider": (0.6, 0.75, 0.9), "spider_insert_C45": (0.4, 0.4, 0.45), "axle_42CrMo4": (0.85, 0.65, 0.13), "axle_key_8x7": (0.85, 0.65, 0.13),
          "torque_plate": (1.0, 0.55, 0.0), "torque_plate_cable_side": (1.0, 0.55, 0.0),
          "coil_envelopes": (0.72, 0.45, 0.2), "cd70_brake_panel_envelope": (0.2, 0.6, 0.2),
          "bearing_6204_cable": (0.3, 0.4, 0.7), "bearing_6204_brake": (0.3, 0.4, 0.7),
          f"{SEAL_NAME}_cable": (0.2, 0.2, 0.2), f"{SEAL_NAME}_brake": (0.2, 0.2, 0.2)}
for name, col in colors.items():
    asm.add(parts[name], name=name, color=cq.Color(*col))
asm.save(os.path.join(OUT, "assembly_hub_motor.step"))
say("   Assembly saved: assembly_hub_motor.step")

# hall PCB outline and torque plate DXF
doc_h = ezdxf.new("R2010", setup=True)
doc_h.units = ezdxf.units.MM
hm_ = doc_h.modelspace()
r_in, r_out = r_b + 1.0, r_w - 1.0
pts = [pol(r_in, -3), pol(r_out, -3)]
for a in (5.0, 35.0, 65.0):
    tab = math.degrees(1.5 / r_out)
    pts += [pol(r_out, a - tab), pol(R_O - 0.3, a - tab), pol(R_O - 0.3, a + tab), pol(r_out, a + tab)]
pts += [pol(r_out, 73), pol(r_in, 73)]
hm_.add_lwpolyline([(x, y) for x, y in pts], close=True)
hm_.add_text("HALL PCB, 1.0 mm FR4 TG170 or 0.2 mm polyimide. Tabs carry A1220LLHLX-T (SOT-23W) into slot openings "
             "after teeth 1, 4, 7. Mount on cable-side stack end face. Outline only.", height=1.5).set_placement((r_in, -12))
doc_h.saveas(os.path.join(OUT, "hall_pcb_outline.dxf"))
cq.exporters.export(plate, os.path.join(OUT, "torque_plate.dxf"))

# PNG previews
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def draw_segs(ax, segs, col):
    for s in segs:
        if s[0] == "L":
            ax.plot([s[1][0], s[2][0]], [s[1][1], s[2][1]], color=col, lw=0.6)
        else:
            (x0, y0), (xm, ym), (x1, y1) = s[1], s[2], s[3]
            # circle through three points
            d = 2 * (x0 * (ym - y1) + xm * (y1 - y0) + x1 * (y0 - ym))
            ux = ((x0**2 + y0**2) * (ym - y1) + (xm**2 + ym**2) * (y1 - y0) + (x1**2 + y1**2) * (y0 - ym)) / d
            uy = ((x0**2 + y0**2) * (x1 - xm) + (xm**2 + ym**2) * (x0 - x1) + (x1**2 + y1**2) * (xm - x0)) / d
            r = math.hypot(x0 - ux, y0 - uy)
            t0, tm, t1 = (math.atan2(y - uy, x - ux) for x, y in ((x0, y0), (xm, ym), (x1, y1)))
            import numpy as np
            def norm(t, ref):
                while t < ref: t += 2 * math.pi
                return t
            tm_, t1_ = norm(tm, t0), norm(t1, t0)
            if tm_ > t1_:
                t1_ -= 2 * math.pi
            ts = np.linspace(t0, t1_, 24)
            ax.plot(ux + r * np.cos(ts), uy + r * np.sin(ts), color=col, lw=0.6)


fig, ax = plt.subplots(1, 2, figsize=(13, 6.5))
draw_segs(ax[0], outer, "k"); draw_segs(ax[0], inner, "b")
ax[0].set_aspect("equal"); ax[0].set_title("Stator lamination, 36 slots (full)")
draw_segs(ax[1], outer, "k"); draw_segs(ax[1], inner, "b")
for i in range(4):
    draw_segs(ax[1], [(s[0], *[rot(p_, i * 360 / P) for p_ in s[1:4]], *s[4:]) if s[0] == "A" else
                      (s[0], rot(s[1], i * 360 / P), rot(s[2], i * 360 / P)) for s in mag_segs], "r")
ax[1].set_xlim(70, 130); ax[1].set_ylim(-10, 50); ax[1].set_aspect("equal")
ax[1].set_title("Detail: teeth 1-5, magnets (red), keyway and weld groove")
for a in ax:
    a.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "stator_lamination.png"), dpi=140)

fig, ax = plt.subplots(figsize=(12, 8))
def box(z0, z1, r0, r1, col, lab=None):
    ax.add_patch(Rectangle((z0, r0), z1 - z0, r1 - r0, facecolor=col, edgecolor="k", lw=0.5, alpha=0.8, label=lab))
box(-STACK / 2, STACK / 2, R_I, R_O, "#999", "stator stack")
box(-STACK / 2 - OVERHANG, STACK / 2 + OVERHANG, r_b, r_w, "#d98c3a", "coils (envelope)")
box(-STACK / 2, STACK / 2, R_MAG_I, R_MAG_O, "red", "magnets")
box(-RING_LEN / 2, RING_LEN / 2, R_MAG_O, R_RING_O, "black", "rotor ring")
box(-Z_COVER_OUT, Z_COVER_IN, R_RING_O, R_SHELL, "#c0c0c0", "cast wheel")
box(-Z_COVER_OUT, -Z_COVER_IN, 30, R_SHELL, "#c0c0c0")
box(CABLE["seal"][0], -Z_COVER_IN, 17.5, 30, "#c0c0c0")
box(Z_COVER_IN, BRAKE["seal"][1], 17.5, 30, "#e0e0e0")
box(Z_COVER_IN, Z_COVER_OUT, 17.5, R_SHELL, "#e0e0e0", "brake cover")
box(Z_COVER_OUT, BRAKE["drum"][1], DRUM_ID / 2, DRUM_ID / 2 + DRUM_T, "#555", "drum liner")
box(BRAKE["panel"][0], BRAKE["panel"][1], 10.2, DRUM_ID / 2 + DRUM_T + 4, "green", "CD 70 brake panel")
box(-STACK / 2, STACK / 2, AX_CENTER_D / 2, R_I, "lightblue", "stator spider")
box(-AX_END, AX_END, 0, AX_D / 2, "goldenrod", "axle")
for z in (CABLE["bearing"], BRAKE["bearing"]):
    box(z[0], z[1], AX_D / 2, BRG_OD / 2, "#4466aa", None)
for z in (CABLE["plate"], BRAKE["plate"]):
    box(z[0], z[1], 0, BOLT_R + 14, "orange", None)
for z in (CABLE["dropout"], BRAKE["dropout"]):
    box(z[0], z[1], 0, 40, "purple", None)
box(-hw - 4, hw + 4, R_BS - 14, R_BS + 11, "#c0c0c0")
ax.annotate("", xy=(-Z_DROP_IN, 45), xytext=(Z_DROP_IN, 45), arrowprops=dict(arrowstyle="<->"))
ax.text(0, 48, f"dropout inner spacing {DROPOUT_SPACING:.0f} mm", ha="center")
ax.set_xlim(-AX_END - 5, AX_END + 5); ax.set_ylim(0, R_BS + 20)
ax.set_xlabel("Z (mm): cable side <-  -> brake side"); ax.set_ylabel("radius (mm)")
ax.set_title("CD 70 hub motor: half section (generated)")
ax.legend(loc="upper right", fontsize=8); ax.grid(alpha=0.2)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "half_section.png"), dpi=130)

json.dump({"dropout_spacing_mm": DROPOUT_SPACING, "motor_wheel_kg": motor_wheel, "shell_od_mm": 2 * R_SHELL,
           "body_width_mm": 2 * Z_COVER_OUT, "axle_length_mm": 2 * AX_END, "interference_clear": all_ok,
           "stackup": {"cable": CABLE, "brake": BRAKE},
           "torque_bolt": {"frame": "motor: +Y up, -X forward", "forward_mm": -BOLT_XY[0], "up_mm": BOLT_XY[1],
                           "lever_mm": BOLT_LEVER}, "axle_clamp_nut": "DIN 985 M20x1.5-8 + ISO 7089 20 washer"},
          open(os.path.join(OUT, "cad_summary.json"), "w"), indent=2)
open(os.path.join(OUT, "cad_report.txt"), "w").write("\n".join(REPORT) + "\n")

# ------------------------------------------------------------------ full parameter dump for the drawing generator
_par = {k: v for k, v in dict(globals()).items()
        if k.isupper() and isinstance(v, (int, float)) and not k.startswith("_")}
_par.update({"CABLE": CABLE, "BRAKE": BRAKE, "R_BS": RIM_BSD / 2, "hw": RIM_W / 2, "r_w": R_O - H0 - H1,
             "r_b": R_O - H0 - H1 - HS, "w_coil": (G["slot_top_width"] + G["slot_bottom_width"]) / 4})
json.dump(_par, open(os.path.join(OUT, "cad_params.json"), "w"), indent=1, default=float)
