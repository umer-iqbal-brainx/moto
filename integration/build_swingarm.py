"""New rear swingarm for the hub motor (fabricated). Re-uses the STOCK CD 70 pivot tube and shock
brackets, so no frame dimension has to be known in advance: the fabricator cuts them off the stock
swingarm and places them in the jig at their original positions (see drawing notes).

Outputs: integration/out/swingarm.step, integration/out/swingarm_params.json, stress check printout.
Run: .venv/bin/python integration/build_swingarm.py
"""
import json
import math
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
CAD = json.load(open(os.path.join(ROOT, "motor", "cad", "out", "cad_summary.json")))
T1 = json.load(open(os.path.join(ROOT, "calc", "out", "phase1_targets.json")))

S = {
    "dropout_inner_spacing": round(CAD["dropout_spacing_mm"]),   # from motor stack-up
    "plate_t": 6.0,                       # dropout plate S355
    "slot_w": 18.2,                       # 18 mm double-D axle + 0.2
    "slot_travel": 40.0,                  # absorbs +-20 mm difference to stock swingarm length
    "arm_len_nominal": 460.0,             # pivot centre to axle (slot centre); fabricator copies stock length
    "tube_h": 50.0, "tube_w": 25.0, "tube_t": 2.0,   # rectangular hollow section 50x25x2, S355 (or ST52)
    "pivot_width_assumed": 170.0,         # stock pivot tube length: TAKEN FROM THE STOCK PART
    "brace_d": 25.0, "brace_t": 2.5, "brace_from_axle": 330.0,
    "tyre_radius": 292.0,                 # 3.00-17 unloaded
    "brake_stay_from_axle": 120.0,
}
half_in = S["dropout_inner_spacing"] / 2
arm_in = half_in + S["plate_t"]                 # arm inner face at the rear
arm_out = arm_in + S["tube_w"]
L = S["arm_len_nominal"]
xr = L                                          # axle at x = L (pivot at x = 0)
piv_half = S["pivot_width_assumed"] / 2


TUBE_END_BACK = 50.0     # tube ends this far before the axle (clears the M20 nut and washer at the front of the slot)
PLATE_BACK = 130.0       # dropout plate starts this far before the axle: 80 mm overlap with the tube, welded all round
# review 3: torque bolt position read from the motor CAD (motor frame +Y up, -X forward), so the two models cannot disagree
TB = CAD["torque_bolt"]
assert TB["frame"] == "motor: +Y up, -X forward"
BOLT_X, BOLT_Z = TB["forward_mm"], TB["up_mm"]     # forward of the axle / height (negative = below)
LEVER = TB["lever_mm"] / 1000                      # the bolt slot is horizontal, so only the horizontal distance counts
LIG = 26.0                                          # review 3: ligament below the bolt slot (was 11.3 mm)
DROP_BOTTOM = BOLT_Z - 4.25 - LIG
assert BOLT_Z + 7.3 < -S["tube_h"] / 2 - 2.0, "bolt head must clear the arm tube"


def arm(side):
    """One arm from the pivot-tube end to the dropout plate, straight in plan view."""
    y0 = side * (piv_half - S["tube_w"] / 2)
    y1 = side * (arm_in + S["tube_w"] / 2)
    x_end = xr - TUBE_END_BACK
    length = math.hypot(x_end - 15, y1 - y0)
    ang = math.degrees(math.atan2(y1 - y0, x_end - 15))
    prof = (cq.Workplane("YZ").rect(S["tube_w"], S["tube_h"]).rect(S["tube_w"] - 2 * S["tube_t"], S["tube_h"] - 2 * S["tube_t"]))
    return prof.extrude(length).rotate((0, 0, 0), (0, 0, 1), ang).translate((15, y0, 0))


def dropout(side):
    """6 mm dropout plate: axle slot, torque-plate bolt slot below, inner face on the 154 mm spacing line."""
    pts = [(xr - PLATE_BACK, -S["tube_h"] / 2), (xr - BOLT_X - 40, DROP_BOTTOM), (xr + 30, DROP_BOTTOM), (xr + 45, -10), (xr + 45, 12),
           (xr + 35, 28), (xr - PLATE_BACK, 28)]
    p = cq.Workplane("XZ").polyline(pts).close().extrude(S["plate_t"])
    slot = cq.Workplane("XZ").center(xr, 0).slot2D(S["slot_travel"] + S["slot_w"], S["slot_w"], 0).extrude(S["plate_t"])
    bolt = cq.Workplane("XZ").center(xr - BOLT_X, BOLT_Z).slot2D(S["slot_travel"] + 8.5, 8.5, 0).extrude(S["plate_t"])
    p = p.cut(slot).cut(bolt).cut(cq.Workplane("XZ").center(xr + 35, 0).rect(25, S["slot_w"]).extrude(S["plate_t"]))
    return p.translate((0, half_in + S["plate_t"], 0)) if side > 0 else p.translate((0, -half_in, 0))


parts = {}
sa = arm(+1).union(arm(-1))
for side in (+1, -1):
    sa = sa.union(dropout(side))
# pivot tube placeholder (stock part, re-used)
piv = cq.Workplane("YZ").circle(11).circle(7).extrude(S["pivot_width_assumed"]).translate((0, -piv_half, 0))
parts["pivot_tube_STOCK_reused"] = piv
# cross brace
bx = L - S["brace_from_axle"]
yb = piv_half + (arm_in - piv_half) * (bx / L)
brace = (cq.Workplane("XZ").circle(S["brace_d"] / 2).circle(S["brace_d"] / 2 - S["brace_t"]).extrude(2 * yb)
         .translate((bx, yb, 0)))
sa = sa.union(brace)
# brake stay tab (brake side = +Y); torque plates bolt directly to the dropout plates
bs = (cq.Workplane("XZ").center(L - S["brake_stay_from_axle"], S["tube_h"] / 2 + 12).rect(30, 24).extrude(6)
      .translate((0, arm_in + S["tube_w"] / 2 + 3, 0)))
sa = sa.union(bs)
parts["swingarm_weldment"] = sa
for n, w in parts.items():
    cq.exporters.export(w, os.path.join(OUT, f"{n}.step"))
v = cq.importers.importStep(os.path.join(OUT, "swingarm_weldment.step")).val()
bb = v.BoundingBox()

# ---- clearance checks
clear_tyre = arm_in - 76.2 / 2
brace_clear = S["brace_from_axle"] - S["tyre_radius"]
# ---- stress check: each arm as a cantilever from the pivot carrying half the rear load x 3 at the axle,
#      reacted by the shock at about 0.85 L (conservative: full bending at the shock mount)
F = T1["rear_axle_static_two_up_kg"] * 9.81 * 3.0 / 2
M = F * 0.15 * L / 1000           # bending between shock mount and axle region (lever 0.15 L) [A]
bo, ho, t = S["tube_w"] / 1000, S["tube_h"] / 1000, S["tube_t"] / 1000
I = (bo * ho ** 3 - (bo - 2 * t) * (ho - 2 * t) ** 3) / 12
sig = M * (ho / 2) / I
# torsion from braking / drive torque reacted at the torque tab (half of 2 x peak torque per arm, conservative full)
Tq = T1["peak_torque_Nm"] * 1.5
Am = (bo - t) * (ho - t)
tau = Tq / (2 * Am * t)
vm = math.hypot(sig, math.sqrt(3) * tau)
# ---- dropout-to-tube weld group: 4 mm fillets all round the 80 mm overlap (2 x 80 + 2 x 50), throat 2.8 mm
F_ax = T1["rear_axle_static_two_up_kg"] * 9.81 * 3.0 / 2 + T1["peak_torque_Nm"] * 1.5 / 2 / LEVER
lw = 2 * (PLATE_BACK - TUBE_END_BACK) + 2 * S["tube_h"]
a_w = 2.8
tau_w = F_ax / (lw * a_w * 1e-6)
d_ = S["tube_h"]; b_ = PLATE_BACK - TUBE_END_BACK
Sw = (b_ * d_ + d_ ** 2 / 3) * a_w * 1e-9                     # weld-group section modulus, m3
M_w = F_ax * (TUBE_END_BACK + (PLATE_BACK - TUBE_END_BACK) / 2) / 1000
sig_w = M_w / Sw
weld_vm = math.hypot(sig_w, math.sqrt(3) * tau_w)
# ---- torque-plate bolt: M8 8.8 single shear, shock torque on one plate
F_b = T1["peak_torque_Nm"] * 1.5 / LEVER
bolt_shear_cap = 0.6 * 800e6 * 36.6e-6
edge = (BOLT_Z - DROP_BOTTOM) - 4.25
span = S["slot_travel"] + 8.5
M_lig = F_b * span / 1000 / 4                       # simply supported over the slot length, load at mid-span
sig_lig = M_lig / (S["plate_t"] / 1000 * (edge / 1000) ** 2 / 6)
print(f"Dropout weld (4 mm fillet, {lw:.0f} mm): {weld_vm/1e6:.0f} MPa vs 160 MPa allowable (S355 weld) -> safety {160e6/weld_vm:.1f}")
print(f"Torque-plate bolt M8 8.8 single shear: {F_b/1e3:.1f} kN vs {bolt_shear_cap/1e3:.1f} kN -> safety {bolt_shear_cap/F_b:.1f}; "
      f"slot edge distance {edge:.1f} mm ({edge/8.5:.2f} d0, min 1.2)")
print(f"Ligament below the bolt slot {edge:.1f} x {S['plate_t']:.0f} mm over {span:.1f} mm: {sig_lig/1e6:.0f} MPa at shock torque "
      f"on one plate -> safety {355e6/sig_lig:.1f} (S355)")
print(f"Torque bolt at {BOLT_X:.1f} mm forward, {-BOLT_Z:.1f} mm below the axle (from the motor CAD), lever {LEVER*1e3:.1f} mm; "
      f"head clears the tube bottom by {-S['tube_h']/2 - (BOLT_Z + 7.3):.1f} mm")
print(f"Axle DIN 985 M20x1.5 nut + ISO 7089 washer (dia 37) vs tube end: clearance {TUBE_END_BACK - S['slot_travel']/2 - 18.5:.0f} mm at the front of the slot")
assert sig_lig < 355e6 / 2
S.update({"tube_end_back": TUBE_END_BACK, "plate_back": PLATE_BACK, "bolt_x": BOLT_X, "bolt_z": BOLT_Z,
          "weld_safety": 160e6 / weld_vm, "bolt_safety": bolt_shear_cap / F_b, "ligament_mm": edge,
          "ligament_safety": 355e6 / sig_lig, "dropout_bottom_mm": DROP_BOTTOM, "torque_lever_mm": LEVER * 1e3})
print(f"Swingarm bounding box {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, valid {v.isValid()}")
print(f"Rear inner spacing {S['dropout_inner_spacing']} mm, tyre side clearance {clear_tyre:.1f} mm each side, "
      f"brace to tyre {brace_clear:.0f} mm")
print(f"Arm 50x25x2 S355: bending {sig/1e6:.0f} MPa + torsion {tau/1e6:.0f} MPa -> von Mises {vm/1e6:.0f} MPa, "
      f"safety {355e6/vm:.1f} on yield")
S.update({"tyre_side_clearance": clear_tyre, "brace_to_tyre": brace_clear, "vm_MPa": vm / 1e6, "safety": 355e6 / vm,
          "overall_rear_width": 2 * arm_out})
json.dump(S, open(os.path.join(OUT, "swingarm_params.json"), "w"), indent=2)
