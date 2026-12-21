"""2D nonlinear magnetostatic FEA of the hub motor (Gmsh mesh + scikit-fem solver).

Formulation: vector potential Az, P1 triangles.
  integral( nu(|B|) grad(A).grad(v) ) = integral( J v ) + integral( nu_m (Brx dv/dy - Bry dv/dx) )
  steel: nonlinear nu(|B|) from B-H curve (Picard iteration with relaxation)
  magnets: linear, mu_r 1.05, remanence Br at the chosen temperature, radial, alternating
Outputs per rotor position: flux linkage of phases A/B/C, Arkkio torque, tooth/yoke flux density.
Derived: Ke (back-EMF constant), Kt, torque ripple, cogging, saturation, Ld/Lq.

Run: .venv/bin/python calc/fea/fea_motor.py [--quick]
"""
import json
import math
import os
import sys
import time

import gmsh
import numpy as np
from scipy.sparse.linalg import spsolve
import skfem
from skfem import Basis, ElementTriP1, MeshTri, BilinearForm, LinearForm, asm
from skfem.helpers import dot, grad

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")
D2 = json.load(open(os.path.join(OUT, "phase2_design.json")))
G = D2["geometry_mm"]
W = D2["winding"]
Q, P, p = D2["slots"], D2["poles"], D2["pole_pairs"]
PH = D2["phase_by_tooth"]
MU0 = 4e-7 * math.pi
QUICK = "--quick" in sys.argv

# ------------------------------------------------------------------ materials
MAG = D2["magnet"]
T_MAG = 80.0
BR = MAG["Br20"] * (1 + MAG["aBr"] * (T_MAG - 20))
MUR_MAG = MAG["mu_r"]
# 35W300 typical DC magnetisation curve (B in T, H in A/m) [A: replace with mill certificate]
BH_STEEL = np.array([[0, 0], [0.2, 40], [0.5, 70], [0.8, 100], [1.0, 130], [1.2, 190], [1.3, 260], [1.4, 420],
                     [1.5, 900], [1.6, 2100], [1.7, 5000], [1.8, 11000], [1.9, 22000], [2.0, 45000], [2.1, 90000],
                     [2.3, 250000]])
# low-carbon steel ring (10# / Q235) typical
BH_RING = np.array([[0, 0], [0.4, 200], [0.8, 400], [1.0, 600], [1.2, 900], [1.4, 1700], [1.5, 2800], [1.6, 4800],
                    [1.7, 8500], [1.8, 15000], [1.9, 28000], [2.0, 55000], [2.2, 180000]])


def nu_of_b(bh, b):
    """Secant reluctivity H/B for |B| array; above the table use mu0 slope."""
    b = np.maximum(b, 1e-4)
    h = np.interp(b, bh[:, 0], bh[:, 1], right=np.nan)
    over = np.isnan(h)
    h[over] = bh[-1, 1] + (b[over] - bh[-1, 0]) / MU0
    nu = h / b
    nu0 = bh[1, 1] / bh[1, 0]
    return np.where(b < bh[1, 0], nu0, nu)


# ------------------------------------------------------------------ geometry
def pol(r, a):
    return r * math.cos(a), r * math.sin(a)


def build_mesh(rot_deg, h_gap=0.35, h_core=2.5):
    """Full 360-degree model. Returns skfem mesh and subdomain dict (element index arrays)."""
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("m")
    occ = gmsh.model.occ
    ro, ri = G["stator_od"] / 2, G["stator_id"] / 2
    h0, h1, hs = G["tip_h0"], G["tip_h1"], G["slot_depth"]
    wt, bo = G["tooth_width"], G["slot_opening"]
    rw = ro - h0 - h1
    rb = rw - hs
    rmi = G["magnet_inner_d"] / 2
    rmo = rmi + G["magnet_thickness"]
    rring = G["rotor_ring_id"] / 2 + 6.0
    gap_mid = (ro + rmi) / 2
    pitch = 2 * math.pi / Q
    tip_half = ((2 * math.pi * ro / Q) - bo) / 2 / ro

    # stator outline polygon (arcs discretised)
    pts = []
    for k in range(Q):
        c = k * pitch
        n = c + pitch
        for t in np.linspace(c - tip_half, c + tip_half, 6):
            pts.append(pol(ro, t))
        pts.append(pol(ro - h0, c + tip_half))
        a4 = math.asin(wt / 2 / rw); a5 = math.asin(wt / 2 / rb)
        pts.append(pol(rw, c + a4))
        for t in np.linspace(c + a5, n - a5, 6):
            pts.append(pol(rb, t))
        pts.append(pol(rw, n - a4))
        pts.append(pol(ro - h0, n - tip_half))
    pt_tags = [occ.addPoint(x, y, 0) for x, y in pts]
    lines = [occ.addLine(pt_tags[i], pt_tags[(i + 1) % len(pt_tags)]) for i in range(len(pt_tags))]
    stator_outer = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    bore = occ.addDisk(0, 0, 0, ri, ri)
    stator, _ = occ.cut([(2, stator_outer)], [(2, bore)])
    # coil regions: each slot split in two halves (left half belongs to the coil of the tooth on its left)
    coils = []
    for k in range(Q):
        c = k * pitch
        n = c + pitch
        mid = c + pitch / 2
        a4 = math.asin(wt / 2 / rw); a5 = math.asin(wt / 2 / rb)
        # half towards tooth k (right side of tooth k): between tooth k edge and slot centre line
        poly_a = [pol(rw - 0.3, c + a4 + 0.004), pol(rw - 0.3, mid - 0.004), pol(rb + 0.3, mid - 0.004), pol(rb + 0.3, c + a5 + 0.004)]
        poly_b = [pol(rw - 0.3, mid + 0.004), pol(rw - 0.3, n - a4 - 0.004), pol(rb + 0.3, n - a5 - 0.004), pol(rb + 0.3, mid + 0.004)]
        for poly, tooth, side in ((poly_a, k, +1), (poly_b, (k + 1) % Q, -1)):
            tg = [occ.addPoint(x, y, 0) for x, y in poly]
            ln = [occ.addLine(tg[i], tg[(i + 1) % 4]) for i in range(4)]
            s = occ.addPlaneSurface([occ.addCurveLoop(ln)])
            coils.append((s, tooth, side))
    # magnets
    span = 2 * math.pi / P * D2["fixed"]["alpha_mag"]
    rot = math.radians(rot_deg)
    mags = []
    for m in range(P):
        c = rot + m * 2 * math.pi / P
        pts_m = [pol(rmi, t) for t in np.linspace(c - span / 2, c + span / 2, 8)] + \
                [pol(rmo, t) for t in np.linspace(c + span / 2, c - span / 2, 8)]
        tg = [occ.addPoint(x, y, 0) for x, y in pts_m]
        ln = [occ.addLine(tg[i], tg[(i + 1) % len(tg)]) for i in range(len(tg))]
        mags.append((occ.addPlaneSurface([occ.addCurveLoop(ln)]), m, c))
    ring = occ.addDisk(0, 0, 0, rring, rring)
    ring_in = occ.addDisk(0, 0, 0, rmo, rmo)
    ring_s, _ = occ.cut([(2, ring)], [(2, ring_in)])
    air_all = occ.addDisk(0, 0, 0, rring, rring)
    gap_line = occ.addCircle(0, 0, 0, gap_mid)
    occ.synchronize()
    # fragment everything together
    objs = [(2, air_all)]
    tools = stator + [(2, s) for s, _, _ in coils] + [(2, s) for s, _, _ in mags] + ring_s + [(1, gap_line)]
    out, outmap = occ.fragment(objs, tools)
    occ.synchronize()
    # classify surfaces by centroid
    surf = [e for e in out if e[0] == 2]
    info = {}
    for dim, tag in surf:
        x, y, _ = occ.getCenterOfMass(dim, tag)
        r = math.hypot(x, y)
        info[tag] = (x, y, r)
    # mesh size fields
    gmsh.option.setNumber("Mesh.MeshSizeMax", h_core)
    f = gmsh.model.mesh.field
    dist = f.add("Distance"); f.setNumbers(dist, "CurvesList", [gap_line]); f.setNumber(dist, "Sampling", 400)
    th = f.add("Threshold"); f.setNumber(th, "InField", dist); f.setNumber(th, "SizeMin", h_gap)
    f.setNumber(th, "SizeMax", h_core); f.setNumber(th, "DistMin", 1.0); f.setNumber(th, "DistMax", 8.0)
    f.setAsBackgroundMesh(th)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.model.mesh.generate(2)
    # extract triangles per surface
    nodes_tag, coords, _ = gmsh.model.mesh.getNodes()
    idx = {t: i for i, t in enumerate(nodes_tag)}
    X = coords.reshape(-1, 3)[:, :2].T * 1e-3          # metres
    tris, tri_surf = [], []
    for dim, tag in surf:
        et, etags, enodes = gmsh.model.mesh.getElements(2, tag)
        for t_, en in zip(et, enodes):
            if t_ != 2:
                continue
            tri = np.array([idx[n] for n in en]).reshape(-1, 3)
            tris.append(tri); tri_surf += [tag] * len(tri)
    gmsh.finalize()
    T = np.vstack(tris).T
    tri_surf = np.array(tri_surf)
    mesh = MeshTri(X, T)
    # region labels for each element
    cent = X[:, T].mean(axis=1) * 1e3
    rc = np.hypot(cent[0], cent[1]); ac = np.arctan2(cent[1], cent[0])
    region = np.full(T.shape[1], "air", dtype=object)
    region[(rc > ri) & (rc < ro + 0.01)] = "air"           # refined below
    # stator steel vs slot air by point-in-surface using fragment map: use radius/angle test
    in_stator_band = (rc >= ri - 1e-6) & (rc <= ro + 1e-6)
    # coils
    coil_id = np.full(T.shape[1], -1)
    coil_meta = []
    for ci, (s, tooth, side) in enumerate(coils):
        coil_meta.append((tooth, side))
    # identify coil elements by geometry: inside slot radial band and within the half-slot angular window
    for ci, (s, tooth, side) in enumerate(coils):
        k = tooth if side == +1 else (tooth - 1) % Q
        c = k * pitch
        mid = c + pitch / 2
        a5 = math.asin(wt / 2 / rb)
        lo, hi = (c + a5, mid) if side == +1 else (mid, c + pitch - a5)
        ang = np.mod(ac - lo, 2 * math.pi)
        sel = (rc > rb + 0.29) & (rc < rw - 0.29) & (ang < (hi - lo)) & (ang > 0)
        coil_id[sel] = ci
    region[coil_id >= 0] = "coil"
    # stator steel: inside band, not coil, not slot air: test against tooth/yoke geometry
    def is_steel(r, a):
        if r < ri or r > ro:
            return False
        if r <= rb:
            return True                                     # yoke
        k = np.floor(np.mod(a, 2 * math.pi) / pitch + 0.5) % Q
        da = np.abs((np.mod(a - k * pitch + math.pi, 2 * math.pi)) - math.pi)
        if r <= rw:
            return r * math.sin(da) <= wt / 2
        if r <= ro - h0:                                    # wedge: linear from wt/2 at rw to tip at ro-h0
            half = wt / 2 + (r - rw) / h1 * (r * tip_half - wt / 2)
            return r * math.sin(da) <= half
        return da <= tip_half
    steel = np.array([is_steel(r, a) for r, a in zip(rc, ac)])
    region[steel & (coil_id < 0)] = "steel"
    mag_id = np.full(T.shape[1], -1)
    for s, m, c in mags:
        da = np.abs(np.mod(ac - c + math.pi, 2 * math.pi) - math.pi)
        sel = (rc > rmi) & (rc < rmo) & (da < span / 2)
        mag_id[sel] = m
    region[mag_id >= 0] = "magnet"
    region[(rc > rmo) & (rc < rring)] = "ring"
    return mesh, region, coil_id, coil_meta, mag_id, [c for _, _, c in mags], gap_mid, ro, rmi


def solve(rot_deg, i_peak=0.0, gamma_deg=90.0, mesh_args=None, iph_override=None):
    mesh, region, coil_id, coil_meta, mag_id, mag_c, gap_mid, ro, rmi = build_mesh(rot_deg, **(mesh_args or {}))
    basis = Basis(mesh, ElementTriP1())
    nel = mesh.t.shape[1]
    # current density per element
    th_e = math.radians(p * rot_deg + gamma_deg)
    iph = {"A": i_peak * math.cos(th_e), "B": i_peak * math.cos(th_e - 2 * math.pi / 3), "C": i_peak * math.cos(th_e + 2 * math.pi / 3)}
    if iph_override is not None:
        iph = iph_override
    P_, T_ = mesh.p, mesh.t
    areas = 0.5 * np.abs((P_[0, T_[1]] - P_[0, T_[0]]) * (P_[1, T_[2]] - P_[1, T_[0]])
                         - (P_[0, T_[2]] - P_[0, T_[0]]) * (P_[1, T_[1]] - P_[1, T_[0]]))
    coil_area = np.zeros(len(coil_meta))
    for ci in range(len(coil_meta)):
        coil_area[ci] = areas[coil_id == ci].sum()
    # conductor direction: coil around tooth t, side +1 is the side clockwise-after the tooth centre
    J = np.zeros(nel)
    turns_sign = np.zeros(nel)
    for ci, (tooth, side) in enumerate(coil_meta):
        ph = PH[tooth]
        sgn = (1 if ph[0] == "+" else -1) * side
        sel = coil_id == ci
        i_path = iph[ph[1]] / W["paths"]
        J[sel] = sgn * W["turns_per_coil"] * i_path / max(coil_area[ci], 1e-12)
        turns_sign[sel] = sgn * W["turns_per_coil"] / max(coil_area[ci], 1e-12)
    # magnet remanence vectors (radial, alternating)
    brx = np.zeros(nel); bry = np.zeros(nel)
    for m, c in enumerate(mag_c):
        sel = mag_id == m
        s = 1.0 if m % 2 == 0 else -1.0
        brx[sel] = s * BR * math.cos(c); bry[sel] = s * BR * math.sin(c)
    nu_air = 1 / MU0
    nu_mag = 1 / (MU0 * MUR_MAG)
    is_steel = region == "steel"; is_ring = region == "ring"; is_mag = region == "magnet"
    nu = np.full(nel, nu_air)
    nu[is_mag] = nu_mag
    nu[is_steel] = 1 / (MU0 * 3000); nu[is_ring] = 1 / (MU0 * 800)
    # boundary: A = 0 on outer circle (ring outside, flux contained)
    r_nodes = np.hypot(mesh.p[0], mesh.p[1])
    D = np.where(r_nodes > r_nodes.max() - 1e-7)[0]

    @LinearForm
    def rhs_mag(v, w):
        return w["nu_m"] * (w["brx"] * v.grad[1] - w["bry"] * v.grad[0])

    @LinearForm
    def rhs_J(v, w):
        return w["J"] * v

    @BilinearForm
    def lap(u, v, w):
        return w["nu"] * dot(grad(u), grad(v))

    nq = len(basis.quadrature[1])
    rep = lambda a: np.repeat(a[:, None], nq, axis=1)
    b = asm(rhs_J, basis, J=rep(J)) + asm(rhs_mag, basis, nu_m=rep(np.where(is_mag, nu_mag, 0.0)), brx=rep(brx), bry=rep(bry))
    A = np.zeros(basis.N)
    for it in range(40):
        K = asm(lap, basis, nu=rep(nu))
        A_new = skfem.solve(*skfem.condense(K, b, D=D))
        A = A_new if it == 0 else 0.5 * A + 0.5 * A_new
        # B per element (P1: constant gradient)
        gx, gy = elem_grad(mesh, A)
        Bmag = np.hypot(gx, gy)
        nu_new = nu.copy()
        nu_new[is_steel] = nu_of_b(BH_STEEL, Bmag[is_steel])
        nu_new[is_ring] = nu_of_b(BH_RING, Bmag[is_ring])
        change = np.max(np.abs(nu_new - nu) / nu)
        nu = 0.6 * nu + 0.4 * nu_new
        if change < 5e-3 and it > 3:
            break
    gx, gy = elem_grad(mesh, A)
    Bx, By = gy, -gx
    Bmag = np.hypot(Bx, By)
    # flux linkage per phase (per path, times paths in parallel -> phase)
    L = G["stack"] * 1e-3
    Aelem = A[mesh.t].mean(axis=0)
    psi = {}
    for ph in "ABC":
        tot = 0.0
        for ci, (tooth, side) in enumerate(coil_meta):
            if PH[tooth][1] != ph:
                continue
            sel = coil_id == ci
            sgn = (1 if PH[tooth][0] == "+" else -1) * side
            tot += sgn * W["turns_per_coil"] * (Aelem[sel] * areas[sel]).sum() / max(coil_area[ci], 1e-12)
        psi[ph] = tot * L / W["paths"]          # series turns per path; the paths are in parallel
    # Arkkio torque over the air-gap elements between stator OD and magnet face
    cent = mesh.p[:, mesh.t].mean(axis=1)
    rc = np.hypot(cent[0], cent[1])
    sel = (region == "air") & (rc > ro * 1e-3 + 1e-6) & (rc < rmi * 1e-3 - 1e-6)
    ux, uy = cent[0, sel] / rc[sel], cent[1, sel] / rc[sel]
    Br_ = Bx[sel] * ux + By[sel] * uy
    Bt_ = -Bx[sel] * uy + By[sel] * ux
    torque = L / (MU0 * (rmi - ro) * 1e-3) * np.sum(rc[sel] * Br_ * Bt_ * areas[sel])
    # flux density statistics
    stats = {"B_steel_max": float(np.percentile(Bmag[is_steel], 99.5)),
             "B_tooth_mean": float(np.mean(Bmag[is_steel & (np.hypot(cent[0], cent[1]) * 1e3 > (G['stator_od'] / 2 - G['tip_h0'] - G['tip_h1'] - G['slot_depth'] / 2))])),
             "B_ring_max": float(np.percentile(Bmag[is_ring], 99.5)),
             "B_gap_peak": float(np.percentile(np.abs(Br_), 98)),
             "n_elem": int(nel)}
    return psi, -torque, stats


def elem_grad(mesh, A):
    p, t = mesh.p, mesh.t
    x1, y1 = p[0, t[0]], p[1, t[0]]
    x2, y2 = p[0, t[1]], p[1, t[1]]
    x3, y3 = p[0, t[2]], p[1, t[2]]
    det = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
    a1, a2, a3 = A[t[0]], A[t[1]], A[t[2]]
    gx = ((y2 - y3) * a1 + (y3 - y1) * a2 + (y1 - y2) * a3) / det
    gy = ((x3 - x2) * a1 + (x1 - x3) * a2 + (x2 - x1) * a3) / det
    return gx, gy


def _task(args):
    a, iph = args
    return solve(a, iph_override=iph)


def phase_currents(a, i_pk, phi):
    """Currents in phase with each phase's back-EMF (q-axis, max torque per amp)."""
    th = math.radians(a) * p
    return {ph: -i_pk * math.sin(th - phi[ph]) for ph in "ABC"}


def main():
    from multiprocessing import Pool
    t0 = time.time()
    elec_deg = 360.0 / p
    n = 7 if QUICK else 19
    angles = list(np.linspace(0, elec_deg, n)[:-1])
    currents = [float(x) for x in (sys.argv[sys.argv.index("--currents") + 1].split(",") if "--currents" in sys.argv else ["52", "178", "215"])]
    with Pool(min(8, os.cpu_count() or 4)) as pool:
        nl = pool.map(_task, [(a, {"A": 0.0, "B": 0.0, "C": 0.0}) for a in angles])
        th = np.radians(angles) * p
        phi, lam_ph = {}, {}
        for ph in "ABC":
            y = np.array([r[0][ph] for r in nl])
            c1 = 2 / len(th) * np.sum(y * np.cos(th)); s1 = 2 / len(th) * np.sum(y * np.sin(th))
            phi[ph] = math.atan2(s1, c1); lam_ph[ph] = math.hypot(c1, s1)
        print(f"No-load: flux linkage A/B/C {lam_ph['A']*1e3:.2f}/{lam_ph['B']*1e3:.2f}/{lam_ph['C']*1e3:.2f} mWb, "
              f"phase angles {[round(math.degrees(phi[x]),1) for x in 'ABC']} deg  [{time.time()-t0:.0f} s]")
        cog = np.array([r[1] for r in nl])
        res = {}
        for i_pk in currents:
            rows = pool.map(_task, [(a, phase_currents(a, i_pk, phi)) for a in angles])
            tq = np.array([r[1] for r in rows])
            sign = 1.0 if tq.mean() >= 0 else -1.0
            res[i_pk] = (sign * tq, rows)
            print(f"I {i_pk:5.0f} A: torque mean {abs(tq.mean()):7.2f} Nm  ripple pk-pk {np.ptp(tq):6.2f} Nm  "
                  f"Kt {abs(tq.mean())/i_pk:.4f} Nm/A  B_steel99.5% {max(r[2]['B_steel_max'] for r in rows):.2f} T  "
                  f"B_ring {max(r[2]['B_ring_max'] for r in rows):.2f} T  [{time.time()-t0:.0f} s]")
    lam = float(np.mean(list(lam_ph.values())))
    an = D2["constants"]
    out = {"lambda_Wb": lam, "Ke_V_per_rad_s": lam * p, "cogging_pkpk": float(np.ptp(cog)),
           "B_gap_peak": max(r[2]["B_gap_peak"] for r in nl), "magnet_temp_C": T_MAG, "n_elem": nl[0][2]["n_elem"],
           "air_gap_mm": G["air_gap"], "points_per_elec_period": n - 1}
    for i_pk, (tq, rows) in res.items():
        out[f"T_{int(i_pk)}A"] = float(tq.mean()); out[f"Kt_{int(i_pk)}A"] = float(tq.mean() / i_pk)
        out[f"ripple_{int(i_pk)}A_pct"] = float(100 * np.ptp(tq) / tq.mean())
        out[f"B_steel_995_{int(i_pk)}A"] = max(r[2]["B_steel_max"] for r in rows)
    print(f"Flux linkage {lam*1e3:.2f} mWb (analytical {an['flux_linkage_Wb']*1e3:.2f}); Ke {lam*p:.4f} (analytical {an['Ke_80C']:.4f})")
    print(f"Cogging pk-pk {np.ptp(cog):.2f} Nm (sampled at {n-1} points per electrical period)")
    json.dump(out, open(os.path.join(OUT, "fea_results.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
