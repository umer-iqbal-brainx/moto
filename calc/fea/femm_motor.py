"""FEMM 2D magnetostatic check of the hub motor (run on Windows with FEMM 4.2 + pyfemm).

NOT RUN in this project environment (FEMM is Windows-only). Written so the reviewing engineer
can run the mandatory FEA step directly from the design data.

What it does:
  1. Builds the full 360-degree cross-section from calc/out/phase2_design.json.
  2. Rotor sweep over one electrical period at the given current angle:
       - flux linkage of each phase  -> back-EMF constant and waveform
       - torque (weighted stress tensor, block integral 22) at 0 A (cogging) and at 52 A / 178 A (q-axis)
  3. Prints Ke, Kt, torque ripple, cogging peak, tooth flux density at peak current.

Usage (Windows):  pip install pyfemm numpy ; python calc/fea/femm_motor.py
Compare with docs/phase2-motor-em.md: Ke 0.542 V/(rad/s) at 80 C, Kt 0.813 Nm/A (peak), 145 Nm at 178 A.
"""
import json
import math
import os

import numpy as np

try:
    import femm
except ImportError:  # allows syntax checking on non-Windows machines
    femm = None

HERE = os.path.dirname(os.path.abspath(__file__))
D2 = json.load(open(os.path.join(HERE, "..", "out", "phase2_design.json")))
G = D2["geometry_mm"]
Q, P, p = D2["slots"], D2["poles"], D2["pole_pairs"]
PH = D2["phase_by_tooth"]
NC = D2["winding"]["turns_per_coil"]
PATHS = D2["winding"]["paths"]
MAG_T_C = 80.0
BR = D2["magnet"]["Br20"] * (1 + D2["magnet"]["aBr"] * (MAG_T_C - 20))
HC = BR / (4e-7 * math.pi * D2["magnet"]["mu_r"])   # A/m


def pol(r, a_deg):
    a = math.radians(a_deg)
    return r * math.cos(a), r * math.sin(a)


def build(rotor_deg):
    femm.newdocument(0)
    femm.mi_probdef(0, "millimeters", "planar", 1e-8, G["stack"], 25)
    femm.mi_getmaterial("Air")
    femm.mi_addmaterial("M-19 Steel", 1, 1, 0, 0, 0, 0.35, 0, 0.96, 0, 0, 0)  # replace B-H with 35W300 mill data
    bh = [(0, 0), (0.5, 60), (1.0, 120), (1.3, 230), (1.5, 680), (1.6, 1500), (1.7, 3600), (1.8, 9000), (2.0, 40000)]
    for b, h in bh:  # typical 35W300 shape [A]: replace with certified curve
        femm.mi_addbhpoint("M-19 Steel", b, h)
    femm.mi_addmaterial("Rotor steel", 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0)
    for b, h in [(0, 0), (0.8, 300), (1.2, 700), (1.5, 1800), (1.7, 5000), (1.9, 15000), (2.1, 60000)]:
        femm.mi_addbhpoint("Rotor steel", b, h)
    femm.mi_addmaterial("NdFeB", D2["magnet"]["mu_r"], D2["magnet"]["mu_r"], HC, 0, 0, 0.667, 0, 1, 0, 0, 0)
    femm.mi_getmaterial("Copper")
    for ph in "ABC":
        femm.mi_addcircprop(ph, 0, 1)

    ro, ri = G["stator_od"] / 2, G["stator_id"] / 2
    rw = ro - G["tip_h0"] - G["tip_h1"]
    rb = rw - G["slot_depth"]
    wt, bo = G["tooth_width"], G["slot_opening"]
    tip_half = math.degrees(((2 * math.pi * ro / Q) - bo) / 2 / ro)
    # stator outline as polyline with arcs
    pts = []
    for k in range(Q):
        c = k * 360.0 / Q
        n = c + 360.0 / Q
        pts += [pol(ro, c - tip_half), pol(ro, c + tip_half), pol(ro - G["tip_h0"], c + tip_half)]
        a4 = math.degrees(math.asin(wt / 2 / rw)); a5 = math.degrees(math.asin(wt / 2 / rb))
        pts += [pol(rw, c + a4), pol(rb, c + a5), pol(rb, n - a5), pol(rw, n - a4), pol(ro - G["tip_h0"], n - tip_half)]
    for i in range(len(pts)):
        femm.mi_addnode(*pts[i])
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        if i % 8 == 0 or i % 8 == 5:     # tip arc and slot-bottom arc
            ang = (2 * tip_half) if i % 8 == 0 else (360.0 / Q - 2 * math.degrees(math.asin(wt / 2 / rb)))
            femm.mi_addarc(a[0], a[1], b[0], b[1], ang, 1)
        else:
            femm.mi_addsegment(a[0], a[1], b[0], b[1])
    femm.mi_addnode(ri, 0); femm.mi_addnode(-ri, 0)
    femm.mi_addarc(ri, 0, -ri, 0, 180, 2); femm.mi_addarc(-ri, 0, ri, 0, 180, 2)
    lab = pol((ri + rb) / 2, 0)
    femm.mi_addblocklabel(*lab); femm.mi_selectlabel(*lab)
    femm.mi_setblockprop("M-19 Steel", 0, 1, "<None>", 0, 1, 0); femm.mi_clearselected()
    # coils: two coil sides per slot, each in half of the slot
    for k in range(Q):
        ph = PH[k]
        sign = 1 if ph[0] == "+" else -1
        c = k * 360.0 / Q
        for side, off in ((-1, -0.25), (1, 0.25)):
            ang = c + side * 0.5 * 360.0 / Q * 0.55
            xy = pol((rw + rb) / 2, ang)
            femm.mi_addblocklabel(*xy); femm.mi_selectlabel(*xy)
            turns = NC * sign * (1 if side < 0 else -1) / PATHS   # coil goes out one side, back the other
            femm.mi_setblockprop("Copper", 1, 0, ph[1], 0, 3, int(round(turns * PATHS)))
            femm.mi_clearselected()
    # rotor: magnets + ring
    rmi = G["magnet_inner_d"] / 2
    rmo = rmi + G["magnet_thickness"]
    rro = G["rotor_ring_id"] / 2 + 6.0
    femm.mi_addnode(rro, 0); femm.mi_addnode(-rro, 0)
    femm.mi_addarc(rro, 0, -rro, 0, 180, 2); femm.mi_addarc(-rro, 0, rro, 0, 180, 2)
    femm.mi_addnode(rmo, 0); femm.mi_addnode(-rmo, 0)
    femm.mi_addarc(rmo, 0, -rmo, 0, 180, 1); femm.mi_addarc(-rmo, 0, rmo, 0, 180, 1)
    span = 360.0 / P * D2["fixed"]["alpha_mag"]
    for m in range(P):
        c = rotor_deg + m * 360.0 / P
        a0, a1 = c - span / 2, c + span / 2
        for a in (a0, a1):
            femm.mi_addnode(*pol(rmi, a)); femm.mi_addnode(*pol(rmo, a))
            x0, y0 = pol(rmi, a); x1, y1 = pol(rmo, a)
            femm.mi_addsegment(x0, y0, x1, y1)
        femm.mi_addarc(*pol(rmi, a0), *pol(rmi, a1), span, 1)
        xy = pol((rmi + rmo) / 2, c)
        femm.mi_addblocklabel(*xy); femm.mi_selectlabel(*xy)
        mdir = c if m % 2 == 0 else c + 180.0            # radial, alternating N/S
        femm.mi_setblockprop("NdFeB", 0, 0.5, "<None>", mdir, 4, 0); femm.mi_clearselected()
    xy = pol((rmo + rro) / 2, rotor_deg + 360.0 / P / 2)
    femm.mi_addblocklabel(*xy); femm.mi_selectlabel(*xy)
    femm.mi_setblockprop("Rotor steel", 0, 0.8, "<None>", 0, 5, 0); femm.mi_clearselected()
    # air gap and outer air
    for xy, grp in ((pol((ro + rmi) / 2, rotor_deg + 360.0 / P / 2 + 0.3), 6), (pol(ri / 2, 0), 7), (pol(rro + 10, 0), 7)):
        femm.mi_addblocklabel(*xy); femm.mi_selectlabel(*xy)
        femm.mi_setblockprop("Air", 0, 0.25 if grp == 6 else 3, "<None>", 0, grp, 0); femm.mi_clearselected()
    femm.mi_makeABC(7, rro + 40, 0, 0, 0)
    femm.mi_zoomnatural()


def solve(rotor_deg, i_peak, gamma_deg=90.0):
    build(rotor_deg)
    th_e = math.radians(p * rotor_deg + gamma_deg)
    for ph, shift in (("A", 0), ("B", -120), ("C", 120)):
        femm.mi_setcurrent(ph, i_peak * math.cos(th_e + math.radians(shift)) / PATHS)
    femm.mi_saveas(os.path.join(HERE, "tmp.fem"))
    femm.mi_analyze(1)
    femm.mi_loadsolution()
    flux = {ph: femm.mo_getcircuitproperties(ph)[2] * PATHS for ph in "ABC"}
    femm.mo_groupselectblock(4); femm.mo_groupselectblock(5)
    torque = femm.mo_blockintegral(22)
    femm.mo_clearblock()
    return flux, torque


def main():
    femm.openfemm(1)
    elec_period = 360.0 / p
    angles = np.linspace(0, elec_period, 25)[:-1]
    res = {}
    for i_pk in (0.0, 52.0, 178.0):
        rows = [solve(a, i_pk) for a in angles]
        res[i_pk] = rows
        t = np.array([r[1] for r in rows])
        print(f"I = {i_pk:5.0f} A: torque mean {t.mean():7.2f} Nm, ripple pk-pk {t.max()-t.min():6.2f} Nm")
    fa = np.array([r[0]["A"] for r in res[0.0]])
    dpsi = np.gradient(fa, np.radians(angles))            # Wb per mechanical rad
    print(f"Ke (phase peak, V per mech rad/s) = {np.max(np.abs(dpsi)):.4f}  (analytical 0.542)")
    print(f"Kt at 52 A = {np.mean([r[1] for r in res[52.0]])/52:.4f} Nm/A  (analytical 0.813)")
    print(f"Torque at 178 A = {np.mean([r[1] for r in res[178.0]]):.1f} Nm  (target 145)")
    cog = np.array([r[1] for r in res[0.0]])
    print(f"Cogging pk-pk = {cog.max()-cog.min():.2f} Nm  (target < 1 Nm); use a finer sweep over 1.25 deg for accuracy")
    femm.closefemm()


if __name__ == "__main__":
    if femm is None:
        raise SystemExit("pyfemm not available: run on Windows with FEMM 4.2 installed")
    main()
