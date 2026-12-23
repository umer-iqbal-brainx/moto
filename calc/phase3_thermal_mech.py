"""Phase 3: lumped-parameter thermal model and mechanical checks of the hub motor.

Thermal network nodes:
  0 winding   1 stator iron   2 stator spider (aluminum)   3 internal air
  4 rotor (steel ring + magnets)   5 shell (cast aluminum wheel, side covers)   ambient = boundary
Values marked [A] are engineering estimates; the sealed-hub internal convection coefficient
is the most uncertain input, so a sensitivity table is printed.

Inputs : calc/out/phase1_targets.json, calc/out/phase2_design.json, calc/params.py,
         firmware/src/params_default.h (derate limits and thermal model constants)
Outputs: calc/out/phase3_results.json, calc/out/phase3_report.txt, calc/out/phase3_transient.png
"""
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from params import CDA_SOLO, CDA_TWO_UP, CRR, RHO_AIR, ROT_INERTIA_FACTOR
OUT = os.path.join(HERE, "out")
T1 = json.load(open(os.path.join(OUT, "phase1_targets.json")))
D2 = json.load(open(os.path.join(OUT, "phase2_design.json")))
G = D2["geometry_mm"]
W = D2["winding"]
lines = []


def say(s=""):
    print(s)
    lines.append(s)


mm = 1e-3
Ds, Dsi, L = G["stator_od"] * mm, G["stator_id"] * mm, G["stack"] * mm
hs, wt, bo = G["slot_depth"] * mm, G["tooth_width"] * mm, G["slot_opening"] * mm
gap = G["air_gap"] * mm
Q = D2["slots"]
over = G["end_overhang"] * mm

# ------------------------------------------------------------------ geometry for heat transfer
RING_T = 6.0 * mm             # [A] mechanical thickness of steel rotor ring (magnetic minimum in phase 2)
SHELL_WALL = 5.0 * mm         # [A] minimum cast aluminum wall over the ring
D_ring_o = G["rotor_ring_id"] * mm + 2 * RING_T
D_shell = D_ring_o + 2 * SHELL_WALL
W_shell = L + 2 * (over + 3 * mm) + 2 * 6 * mm   # stack + end turns + clearance + covers
A_side = 2 * math.pi / 4 * (D_shell ** 2 - 0.05 ** 2)
A_rim = math.pi * D_shell * W_shell
A_spokes = 5 * 2 * 0.10 * 0.045 * 0.8           # [A] 5 cast spokes, both faces, 80 % fin efficiency
A_ext = A_side + A_rim + A_spokes
A_int_shell = math.pi * D_ring_o * (W_shell - L) + 2 * math.pi / 4 * (D_shell ** 2 - 0.06 ** 2) * 0.9
A_stator_faces = 2 * math.pi / 4 * (Ds ** 2 - Dsi ** 2) * 0.35        # exposed lamination end faces
A_endturn = 2 * Q * (2 * (wt + 2 * over) + 2 * over) * over * 1.5      # rough end-turn surface
slot_perim = 2 * hs + G["slot_top_width"] * mm + G["slot_bottom_width"] * mm
A_slot_contact = Q * slot_perim * L

# ------------------------------------------------------------------ materials
K_AIR = 0.03
K_LINER = 0.13           # Nomex 410
T_LINER = 0.25 * mm
K_VARN = 0.25            # impregnation resin
T_VARN = 0.10 * mm       # [A] equivalent resin gap
K_WIND_EQ = 1.2          # [A] equivalent conductivity of impregnated strand bundle
C = {  # heat capacities J/K
    0: W["copper_kg"] * 385 * 1.1,
    1: (D2["masses_kg"]["teeth"] + D2["masses_kg"]["stator_yoke"]) * 460,
    2: 1.4 * 900,                                                   # [A] stator spider mass
    3: 50.0,
    4: (D2["masses_kg"]["magnets"] * 440 + math.pi * ((D_ring_o / 2) ** 2 - (G["rotor_ring_id"] * mm / 2) ** 2) * L * 7850 * 460),
    5: 5.5 * 900,                                                   # [A] cast wheel shell mass
}


def conductances(v_kmh, h_int=30.0, shield=0.6, eps=0.85):
    """Return conductance matrix entries (i, j, G) and ambient conductances G_amb[i]."""
    v = max(v_kmh / 3.6, 1.0)
    h_conv = 7.4 * v ** 0.78 * shield        # [A] turbulent flat-plate fit, shielded by swingarm and mudguard
    h_rad = eps * 5.67e-8 * 4 * (273 + 70) ** 3
    w_coil = (G["slot_top_width"] + G["slot_bottom_width"]) / 4 * mm
    R_ws = (T_LINER / K_LINER + T_VARN / K_VARN + (w_coil / 2) / K_WIND_EQ) / A_slot_contact
    G_gap = K_AIR * math.pi * Ds * L / gap * 1.3            # [A] 1.3 for rotating-gap convection
    G_spider = 150 * (2 * math.pi * 0.06 * L * 0.4) / ((Dsi / 2) - 0.02)
    G_axle_out = 2.0                                        # [A] spider -> axle -> bearings -> covers, dropouts
    links = [
        (0, 1, 1 / R_ws),
        (0, 3, h_int * A_endturn),
        (1, 3, h_int * A_stator_faces),
        (1, 4, G_gap),
        (1, 2, 40.0),                                       # [A] lamination ID to spider press fit
        (2, 3, h_int * 0.03),
        (2, 5, G_axle_out),
        (3, 5, h_int * A_int_shell),
        (3, 4, h_int * math.pi * G["rotor_ring_id"] * mm * (W_shell - L) * 0.5),
        (4, 5, 120.0),                                      # [A] ring cast into aluminum shell
    ]
    g_amb = {5: (h_conv + h_rad) * A_ext}
    return links, g_amb, dict(h_conv=h_conv, h_rad=h_rad, R_ws=R_ws, G_gap=G_gap)


def losses(op, T_w, T_m):
    """Scale phase-2 losses to node temperatures. op is a phase-2 operating point dict."""
    R_ratio = (1 + 0.00393 * (T_w - 20)) / (1 + 0.00393 * (120 - 20))
    Br_ratio = (1 - 0.0012 * (T_m - 20)) / (1 - 0.0012 * (80 - 20))
    # lower Br -> more current for the same torque
    p_cu = op["p_cu_W"] * R_ratio / Br_ratio ** 2
    p_fe = op["p_fe_W"] * Br_ratio ** 2
    return {0: p_cu, 1: p_fe, 4: op["p_rotor_W"], 5: op["p_mech_W"] * 0.7, 2: op["p_mech_W"] * 0.3}


def solve_steady(op, v_kmh, T_amb=50.0, solar=40.0, **kw):
    T = np.full(6, T_amb + 40.0)
    for _ in range(30):
        links, g_amb, info = conductances(v_kmh, **kw)
        n = 6
        A = np.zeros((n, n))
        b = np.zeros(n)
        for i, j, g in links:
            A[i, i] += g; A[j, j] += g; A[i, j] -= g; A[j, i] -= g
        for i, g in g_amb.items():
            A[i, i] += g
            b[i] += g * T_amb
        for i, p in losses(op, T[0], T[4]).items():
            b[i] += p
        b[5] += solar                                       # [A] solar load on black wheel, W
        T_new = np.linalg.solve(A, b)
        if T_new[0] > 400 or not np.all(np.isfinite(T_new)):
            return np.full(6, np.inf), info          # thermal runaway: no steady state
        if np.max(abs(T_new - T)) < 0.05:
            T = T_new
            break
        T = T_new
    return T, info


def transient(op, v_kmh, T0, seconds, T_amb=50.0, solar=40.0, limit=160.0, dt=0.5, **kw):
    T = np.array(T0, dtype=float)
    links, g_amb, _ = conductances(v_kmh, **kw)
    hist = []
    t = 0.0
    t_lim = None
    while t < seconds:
        q = np.zeros(6)
        for i, j, g in links:
            q[i] -= g * (T[i] - T[j]); q[j] += g * (T[i] - T[j])
        for i, g in g_amb.items():
            q[i] -= g * (T[i] - T_amb)
        for i, p in losses(op, T[0], T[4]).items():
            q[i] += p
        q[5] += solar
        T = T + dt * q / np.array([C[i] for i in range(6)])
        t += dt
        hist.append((t, *T))
        if t_lim is None and T[0] >= limit:
            t_lim = t
    return np.array(hist), t_lim


OPS = {o["name"]: o for o in D2["operating_points"]}
NODES = ["winding", "stator", "spider", "air", "rotor/magnets", "shell"]
T_WIND_LIMIT = 160.0   # class H (180 C) minus 20 K hot-spot allowance
T_MAG_LIMIT = 120.0    # phase 2 demag check temperature

say("PHASE 3 THERMAL AND MECHANICAL CHECKS ([C] unless labelled; ambient 50 C, solar 40 W)")
say("=" * 78)
say(f"Shell OD {D_shell*1e3:.0f} mm, shell width {W_shell*1e3:.0f} mm, external area {A_ext:.3f} m2 [C]")

say()
say("1. Steady state")
res = {}
for nm, opname, v in [("Nameplate 1500 W, 60 km/h", "Nameplate 1500 W at 60 km/h", 60),
                      ("Cruise 2.5 kW, 60 km/h two up", "Cruise 60 km/h two up (2.5 kW)", 60),
                      ("Cruise 50 km/h two up", "Cruise 50 km/h two up", 50),
                      ("10 % grade at 30 km/h (if held forever)", "10 % grade 30 km/h two up", 30)]:
    T, info = solve_steady(OPS[opname], v)
    if not np.all(np.isfinite(T)):
        res[nm] = "no steady state (runaway)"
        say(f"   {nm:42s} no steady state below 400 C -> not continuous; time limit in section 3")
        continue
    ok = T[0] <= T_WIND_LIMIT and T[4] <= T_MAG_LIMIT
    res[nm] = {k: round(float(x), 1) for k, x in zip(NODES, T)}
    say(f"   {nm:42s} winding {T[0]:5.1f} C  stator {T[1]:5.1f}  rotor {T[4]:5.1f}  shell {T[5]:5.1f}  "
        f"-> {'PASS' if ok else 'FAIL'}")
say(f"   (h_conv at 60 km/h {conductances(60)[2]['h_conv']:.0f} W/m2K, winding-to-stator {1/conductances(60)[2]['R_ws']:.1f} W/K, "
    f"gap {conductances(60)[2]['G_gap']:.1f} W/K)")

say()
say("2. Sensitivity of cruise (2.5 kW, 60 km/h) to the uncertain inputs")
for lab, kw in [("internal h 15 W/m2K (poor stirring)", dict(h_int=15)),
                ("internal h 30 W/m2K (baseline)", dict(h_int=30)),
                ("internal h 50 W/m2K (with stirring fins on covers)", dict(h_int=50)),
                ("external shielding 0.4 (heavy mudguard / panniers)", dict(shield=0.4)),
                ("external shielding 0.8 (open wheel)", dict(shield=0.8))]:
    T, _ = solve_steady(OPS["Cruise 60 km/h two up (2.5 kW)"], 60, **kw)
    say(f"   {lab:52s} winding {T[0]:5.1f} C  rotor {T[4]:5.1f} C  {'PASS' if T[0] <= T_WIND_LIMIT and T[4] <= T_MAG_LIMIT else 'FAIL'}")

say()
say("3. Transient duty (start from steady cruise at 50 km/h two up)")
T0, _ = solve_steady(OPS["Cruise 50 km/h two up"], 50)
hist_g, t_g = transient(OPS["10 % grade 30 km/h two up"], 30, T0, 3600)
say(f"   10 % grade at 30 km/h two up: winding reaches {T_WIND_LIMIT:.0f} C after "
    f"{(t_g/60 if t_g else float('inf')):.1f} min [C]")
_, t_g125 = transient(OPS["10 % grade 30 km/h two up"], 30, T0, 3600, limit=125.0)
say(f"   Review 3 firmware limits (hall ICs 150 C): derate starts at 125 C after {t_g125/60:.1f} min of the 10 % grade; "
    "full derate 140 C, hard stop 150 C")
hist_p, t_p = transient(OPS["Peak torque at corner speed"], 22, T0, 600, dt=0.1)
say(f"   Peak torque {T1['peak_torque_Nm']:.0f} Nm (launch / steep ramp): winding reaches {T_WIND_LIMIT:.0f} C after {t_p:.0f} s [C]")
T0h, _ = solve_steady(OPS["Cruise 60 km/h two up (2.5 kW)"], 60)
_, t_ph = transient(OPS["Peak torque at corner speed"], 22, T0h, 600, dt=0.1)
say(f"   Peak torque starting from hot cruise: {t_ph:.0f} s [C]")
say("   -> Controller must derate on the winding NTC and model I2t (Phase 6). Review 3: limits set so the hall ICs")
say("      (A1220, 150 C max) are never exceeded: linear derate 125 to 140 C winding, hard stop 150 C.")
say(f"      Steady cruise stays at or below {max(x['winding'] for x in res.values() if isinstance(x, dict)):.0f} C, so the limits cost nothing on the flat. Long climbs do reach the derate (3b).")

# ------------------------------------------------------------------ long climbs with the firmware derate
FW = dict(re.findall(r"#define (MOTOR_T_\w+|MTH_\w+|MOTOR_RS_OHM|PHASE_I_MAX_A)\s+([-\d.]+)f",
                     open(os.path.join(HERE, "..", "firmware", "src", "params_default.h")).read()))
FW = {k: float(x) for k, x in FW.items()}
KT = OPS["10 % grade 30 km/h two up"]["torque_Nm"] / OPS["10 % grade 30 km/h two up"]["iq_A"]
I_NAMEPLATE = 31.4            # firmware/src/vehicle.c nameplate_iq
P_PACK_LOW = T1["i_batt_limit_A"] * 74.0 * 0.97   # [A] 72 V pack under load, controller 97 %
P_CU_120 = OPS["10 % grade 30 km/h two up"]["p_cu_W"] / OPS["10 % grade 30 km/h two up"]["iq_A"] ** 2
_c, _g = OPS["Cruise 60 km/h two up (2.5 kW)"], OPS["10 % grade 30 km/h two up"]
FE_B = (_g["p_fe_W"] / 0.5 - _c["p_fe_W"]) / (0.5 - 1.0)      # iron loss = a k + b k^2, k = speed / 60 km/h
FE_A = _c["p_fe_W"] - FE_B


def climb_op(torque, vel):
    """Loss dict like a phase-2 operating point, for any torque (Nm) and speed (m/s)."""
    k, i = vel * 3.6 / 60.0, torque / KT
    return dict(p_cu_W=P_CU_120 * i * i, p_fe_W=FE_A * k + FE_B * k * k,
                p_rotor_W=15 * k * k * (i / 50) ** 2 + 3 * k * k, p_mech_W=8 * k + 4 * k * k)   # [A] fitted to phase 2


def fw_loss(i, vel):
    """Loss estimate used by the firmware thermal models (update_thermal_model in vehicle.c)."""
    x = vel * 3.6 / 60.0
    return 1.5 * FW["MOTOR_RS_OHM"] * 1.4 * i * i + 40 * x + 41 * x * x


def fw_rth(vel):
    """Speed-dependent thermal resistance in the firmware models."""
    return FW["MTH_RTH_INT_K_PER_W"] + 1.0 / (FW["MTH_G_SHELL_W_PER_K"] + FW["MTH_G_SHELL_PER_KMH"] * vel * 3.6)


def climb(grade, T_amb, sensor=0, solo=False, open_at=None, use_guard=True, seconds=5400, dt=0.5):
    """Hold up to 30 km/h on a grade from a 50 km/h cruise, with the thermal logic of firmware/src/vehicle.c.
    sensor = node the NTC reads (0 winding, 3 inside air = loose). open_at = seconds until the NTC wire breaks."""
    m = T1["gross_solo_kg"] if solo else T1["gross_two_up_kg"]
    cda = CDA_SOLO[0] if solo else CDA_TWO_UP[0]
    r_w, th = T1["rolling_radius_m"], math.atan(grade)

    def tq(vel, a=th):
        return (m * 9.81 * (CRR[0] * math.cos(a) + math.sin(a)) + 0.5 * RHO_AIR[0] * cda * vel * vel) * r_w
    v_set = 30 / 3.6
    while tq(v_set) * v_set / r_w + sum(climb_op(tq(v_set), v_set).values()) > P_PACK_LOW:
        v_set -= 0.02                                       # battery limit
    v50 = 50 / 3.6
    T, _ = solve_steady(climb_op(tq(v50, 0), v50), 50, T_amb=T_amb)
    t_air = min(T_amb, FW["MTH_AMBIENT_C"])                 # taken from the sensor at key-on
    guard = t_air + fw_rth(v50) * fw_loss(tq(v50, 0) / KT, v50)
    model, margin = T[sensor], FW["MTH_GUARD_MARGIN_K"]
    vel, t, t_max = v_set, 0.0, T[0]
    t_cut = t_slow = t_stop = None
    cap = np.array([C[i] for i in range(6)])
    while t < seconds:
        is_open = open_at is not None and t >= open_at
        est = model if is_open else T[sensor]
        if guard <= est: margin = FW["MTH_GUARD_MARGIN_K"]
        if use_guard and guard - margin > est:
            est = guard - margin
            if est > FW["MOTOR_T_DERATE_C"]: margin = max(0.0, margin - FW["MTH_GUARD_SHRINK_K_PER_S"] * dt)
        if t_cut is None and est >= FW["MOTOR_T_DERATE_C"]: t_cut = t / 60
        d = min(1.0, (FW["MOTOR_T_CUT_C"] - est) / (FW["MOTOR_T_CUT_C"] - FW["MOTOR_T_DERATE_C"]))
        d = 0.0 if est > FW["MOTOR_T_CUT_C"] + 10 else max(d, I_NAMEPLATE / FW["PHASE_I_MAX_A"]) * (0.8 if is_open else 1.0)
        i = max(0.0, min(FW["PHASE_I_MAX_A"] * d, tq(vel) / KT + (v_set - vel) * m * 0.5 * r_w / KT))
        vel = max(0.0, vel + dt * (i * KT - tq(vel)) / (r_w * m * ROT_INERTIA_FACTOR[0]))
        if t_slow is None and vel < 0.9 * v_set: t_slow = t / 60
        if vel < 0.5: t_stop = t / 60; break
        q = np.zeros(6)
        links, g_amb, _ = conductances(vel * 3.6)
        for a, b, g in links:
            f = g * (T[a] - T[b]); q[a] -= f; q[b] += f
        for a, g in g_amb.items(): q[a] -= g * (T[a] - T_amb)
        for a, p_ in losses(climb_op(i * KT, vel), T[0], T[4]).items(): q[a] += p_
        q[5] += 40.0
        T = T + dt * q / cap
        guard += dt * (fw_loss(i, vel) - (guard - t_air) / fw_rth(vel)) / FW["MTH_CAP_J_PER_K"]
        model = model + dt * (fw_loss(i, vel) - (model - t_air) / fw_rth(vel)) / FW["MTH_CAP_J_PER_K"] if is_open else T[sensor]
        t += dt; t_max = max(t_max, T[0])
    return dict(v_kmh=v_set * 3.6, torque_Nm=tq(v_set), derate_min=t_cut, slow_min=t_slow, stop_min=t_stop, winding_max_C=float(t_max))


say()
say("3b. Long climbs with the firmware derate and guard model (from 50 km/h cruise, full throttle available, 90 min) [C]")
say("   load    grade  air   speed torque | derate (without guard)  <90 %  almost stopped (min) | winding max C: sensor OK / loose, reading inside air / wire open after 5 min")
climbs = {}
for solo, grade, amb in [(False, .05, 50), (False, .08, 50), (False, .10, 50), (False, .12, 50), (False, .15, 50),
                         (False, .08, 40), (False, .10, 40), (False, .08, 25), (False, .10, 25), (False, .12, 25), (False, .15, 25),
                         (False, .10, 5), (False, .12, 5), (False, .15, 5), (True, .12, 50)]:
    ok_, bad_, open_ = climb(grade, amb, solo=solo), climb(grade, amb, sensor=3, solo=solo), climb(grade, amb, solo=solo, open_at=300)
    alone = climb(grade, amb, solo=solo, use_guard=False)['derate_min']
    f_ = lambda x: "   -  " if x is None else f"{x:6.1f}"
    say(f"   {'solo  ' if solo else 'two up'} {grade*100:4.0f} %  {amb:2d} C  {ok_['v_kmh']:4.0f}  {ok_['torque_Nm']:4.0f}   | {f_(ok_['derate_min'])} ({f_(alone)})       {f_(ok_['slow_min'])} {f_(ok_['stop_min'])}"
        f"                | {ok_['winding_max_C']:4.0f} / {bad_['winding_max_C']:4.0f} / {open_['winding_max_C']:4.0f}")
    climbs[f"{'solo' if solo else 'two_up'}_{grade*100:.0f}pct_{amb}C"] = dict(ok=ok_, derate_min_without_guard=alone, sensor_loose=bad_, sensor_open=open_)
say("   Estimates only: fit both firmware models to the first motor's thermal run (OI-40). Class H winding limit is 180 C.")

# ------------------------------------------------------------------ mechanical
say()
say("4. Mechanical checks")
r = T1["rolling_radius_m"]
rear_kg = T1["rear_axle_static_two_up_kg"]
F_static = rear_kg * 9.81
K_DYN = 3.0           # [A] pothole / kerb dynamic factor for axle and bearings strength
# review 2: spans from the CAD stack-up (motor/cad/build_motor_cad.py asserts these within 1 mm)
SPAN_DROP = 0.1692    # dropout plate mid-planes: 2 x (81.6 + 3.0) mm (review 3: deeper drum, lip clearance)
SPAN_BRG = 0.0762     # bearing centres: 2 x 38.1 mm
# axle: simply supported at dropouts, loaded at two bearing points
F_brg = F_static * K_DYN / 2
M_bend = F_brg * (SPAN_DROP - SPAN_BRG) / 2
T_axle = T1["peak_torque_Nm"] * 1.5       # [A] 1.5 for regen / brake reversal shock
AXLE_D = 20e-3                            # bearing seats (6204-2RS)
DD_W = 18e-3                              # outboard double-D across flats (torque plate and dropout), M20x1.5 thread
CABLE_BORE = 13e-3                        # cable-side bore: 3 x 6 mm2 phase + hall/NTC cable


def stress_solid(d, M, T):
    sb = 32 * M / (math.pi * d ** 3)
    tau = 16 * T / (math.pi * d ** 3)
    return math.hypot(sb, math.sqrt(3) * tau)


def stress_hollow(d, di, M, T):
    Z = math.pi * (d ** 4 - di ** 4) / (32 * d)
    return math.hypot(M / Z, math.sqrt(3) * T / (2 * Z))


AXLE_YIELD = 785e6    # 42CrMo4 (42CrMo / 40Cr in China), quenched and tempered, [S] typical minimum
T_pk = T1["peak_torque_Nm"]
checks = [
    ("Bearing seat d20, solid (brake side)", stress_solid(AXLE_D, M_bend, T_axle)),
    ("Bearing seat d20, 13 mm cable bore", stress_hollow(AXLE_D, CABLE_BORE, M_bend, T_axle)),
    ("DD18 hollow, both plates sharing shock torque", stress_hollow(DD_W, CABLE_BORE, F_brg * 0.010, T_axle / 2)),
    ("DD18 hollow, ONE plate carrying peak torque", stress_hollow(DD_W, CABLE_BORE, F_brg * 0.010, T_pk)),
    ("DD18 hollow, ONE plate carrying shock torque", stress_hollow(DD_W, CABLE_BORE, F_brg * 0.010, T_axle)),
]
say(f"   Axle 42CrMo4 Q+T, yield {AXLE_YIELD/1e6:.0f} MPa [S typical]. Rear {rear_kg:.0f} kg x {K_DYN} dynamic; "
    f"peak torque {T_pk:.0f} Nm, shock {T_axle:.0f} Nm. Double-D section approximated as a round of the flat width.")
for nm, st in checks:
    say(f"     {nm:48s} von Mises {st/1e6:5.0f} MPa, safety {AXLE_YIELD/st:4.1f}")
# centre section (spider fit) with the 13 mm transverse cable exit hole: net section + Kt 2.0 (conservative)
D_C = 28e-3
Zp_net = math.pi * D_C ** 3 / 16 * (1 - 0.95 * CABLE_BORE / D_C)
tau_c = T_axle / Zp_net * 2.0
say(f"     Centre d28 with 13 mm cable cross hole, shock torque: tau {tau_c/1e6:5.0f} MPa, safety {0.577*AXLE_YIELD/tau_c:4.1f} "
    "(d25 gave 1.3, rejected)")
# review 2: the centre section also carries the full bending moment (four-point bending: constant between bearings)
Z_c = math.pi * (D_C ** 4 - CABLE_BORE ** 4) / (32 * D_C) * (1 - 0.95 * CABLE_BORE / D_C)
sig_c = math.hypot(M_bend / Z_c, math.sqrt(3) * T_axle / (2 * Z_c)) * 2.0
say(f"     Centre d28 / 13 bore / 13 cross hole, bending + shock torque, Kt 2.0: von Mises {sig_c/1e6:5.0f} MPa, "
    f"safety {AXLE_YIELD/sig_c:4.1f}")
CROSS_Z_MM = -21.0      # review 3: cross-hole spans -27.5 .. -14.5, 3.6 mm from the shoulder (was 1.1)
# review 3: fatigue at the d20 seat / d26 relief shoulder, fillet R0.8. Kt 1.6 at R1 from the reviewer's 3D FEA [E];
# use 1.75 for R0.8 (Kts 1.4 in torsion). Two Goodman cases, both plates fitted (each carries half the torque):
#  (a) 10^7 cycles: 1 g road bending alternating about 1 g static, plus fully reversed 90 Nm (above the 10 % grade torque);
#  (b) 10^5 cycles: peak-torque launches reversed by regen (about 2 a day for 100 years), against the finite-life strength.
# Rare events (3 g, shock torque, one plate) are a static check on the nominal stress (ductile Q+T steel).
KT_FIL, KTS_FIL = 1.75, 1.4
UTS = 980e6                         # 42CrMo4 Q+T [S typical]
SE = 0.5 * UTS * 0.89 * 0.85 * 0.9  # fillet ground Ra 0.8 (0.89), size 0.85, reliability 90 % 0.9
SF5 = SE * (0.9 * UTS / SE) ** (1 / 3)   # Basquin line 0.9 UTS at 10^3 to Se at 10^6
Zs = math.pi * (AXLE_D ** 4 - CABLE_BORE ** 4) / (32 * AXLE_D)
M_static = F_static / 2 * (SPAN_DROP - SPAN_BRG) / 2
sig_m = KT_FIL * M_static / Zs
def amp(T):
    return math.hypot(KT_FIL * M_static / Zs, math.sqrt(3) * KTS_FIL * (T / 2) / (2 * Zs))
n7 = 1 / (amp(90.0) / SE + sig_m / UTS)
n5 = 1 / (amp(T_pk) / SF5 + sig_m / UTS)
n_good = min(n7, n5)
sig_nom = stress_hollow(AXLE_D, CABLE_BORE, M_bend, T_axle)
say(f"     Seat fillet R0.8 ground (Kt {KT_FIL}/{KTS_FIL}), hollow d20, mean {sig_m/1e6:.0f} MPa:")
say(f"       10^7 road + 90 Nm reversed: alternating {amp(90.0)/1e6:.0f} MPa vs Se {SE/1e6:.0f} -> Goodman safety {n7:.2f}")
say(f"       10^5 peak launches 175 Nm reversed: alternating {amp(T_pk)/1e6:.0f} MPa vs {SF5/1e6:.0f} -> Goodman safety {n5:.2f}")
say(f"     Rare overload 3 g + shock torque: nominal {sig_nom/1e6:.0f} MPa (safety {AXLE_YIELD/sig_nom:.2f}), local at the fillet "
    f"{KT_FIL*sig_nom/1e6:.0f} MPa (local yield only, ductile). Fillet rolling, if the shop has the tool, adds margin.")
assert n_good > 1.5 and AXLE_YIELD / sig_nom > 1.5, "axle fillet fatigue"
# axle clamp: review 3: 20 kN (80 Nm) so the cast stock brake-panel boss is not over-stressed
NUT_TORQUE = 80.0
F_clamp = NUT_TORQUE / (0.2 * 0.020)
A_thr = 272e-6 - math.pi / 4 * CABLE_BORE ** 2          # M20x1.5 stress area minus the cable bore
COLLAR_OD_CONTACT, COLLAR_ID = 26e-3, 20.2e-3
A_col = math.pi / 4 * (COLLAR_OD_CONTACT ** 2 - COLLAR_ID ** 2)
COLLAR_YIELD = 355e6    # C45 normalised (minimum)
say(f"     Axle nut DIN 985 M20x1.5-8, {NUT_TORQUE:.0f} Nm -> clamp {F_clamp/1e3:.0f} kN. Hollow M20x1.5 thread (13 bore): {F_clamp/A_thr/1e6:.0f} MPa, "
    f"safety {AXLE_YIELD/(F_clamp/A_thr):.1f}")
say(f"     Distance collar C45, contact face d26/d20.2 on the 6204 inner ring: {F_clamp/A_col/1e6:.0f} MPa, "
    f"safety {COLLAR_YIELD/(F_clamp/A_col):.1f} (inner ring face hardened, no issue)")
say("     Clamp path: nut > washer > dropout > torque plate > [brake panel boss] > collar > bearing inner ring > d26 shoulder relief.")
PANEL_BOSS_D = 32e-3                     # [A] measure the stock panel; collar flange made to the same OD
A_boss = math.pi / 4 * (PANEL_BOSS_D ** 2 - 20.2e-3 ** 2)
say(f"     Stock brake-panel boss (cast Al, d{PANEL_BOSS_D*1e3:.0f} assumed, bored 12 -> 20.2): {F_clamp/A_boss/1e6:.0f} MPa vs about 150 MPa "
    f"(ADC12) -> safety {150e6/(F_clamp/A_boss):.1f}. If the measured boss is under d28, fit a steel sleeve instead.")
mu = 0.15
slip = 2 * 2 * mu * F_clamp
F_brake_rear = 0.8 * 9.81 * rear_kg
say(f"     Axle slip in the open slot: 2 sides x 2 faces x mu {mu} x {F_clamp/1e3:.0f} kN = {slip/1e3:.1f} kN vs rear braking "
    f"{F_brake_rear/1e3:.1f} kN -> safety {slip/F_brake_rear:.1f}. No chain, so no adjuster; paint witness marks at the slot.")
A_shear = 0.71 * math.pi * 18.4e-3 * 20e-3 * 0.75
say(f"     Nut thread engagement: 20 mm full-round thread (DD stops past the dropout): stripping {F_clamp/A_shear/1e6:.0f} MPa "
    "(0.71 kept as margin) vs 0.6 x 640 MPa")
say("     Seals run on the collars (TC 28x40x7), never in the clamp path.")
say("     Rule: both torque plates must be fitted and torqued. One loose plate still keeps safety >= 2 at peak torque.")
say("     (Rejected earlier: torque through 14 mm flats alone, safety 1.1; M16 end too thin for a 10 mm cable bore.)")
say("     -> Dropout and torque-plate slots: 18 mm. Dropouts are part of the new swingarm (integration/build_swingarm.py).")

# review 2: cable bore fill. 4 round cables of diameter <= d fit a circle of (1 + sqrt 2) d (square packing)
LEAD_OD, SENSOR_OD = 4.1e-3, 5.0e-3       # M22759/12-10 PTFE 10 AWG (5.3 mm2, 260 C) [S verify OD]; 6-core shielded hall/NTC max
need = (1 + math.sqrt(2)) * max(LEAD_OD, SENSOR_OD)
fill = (3 * LEAD_OD ** 2 + SENSOR_OD ** 2) / CABLE_BORE ** 2
say(f"   Cable bore {CABLE_BORE*1e3:.0f} mm: 3 x PTFE 10 AWG (OD {LEAD_OD*1e3:.1f}) + sensor cable (OD {SENSOR_OD*1e3:.1f}): "
    f"needs {need*1e3:.1f} mm, area fill {fill*100:.0f} % -> {'FITS' if need < CABLE_BORE - 0.5e-3 else 'DOES NOT FIT'}")
say("     (3 x 6 mm2 silicone, OD 6.0, would need 14.5 mm: does NOT fit. Rejected.)")
I_lead = 83.0                                       # 10 % grade case, A rms, 13.5 min
R_lead = 3.4e-3 * 1.5                              # ohm/m at about 150 C
q_lead = I_lead ** 2 * R_lead
say(f"     Lead heating at {I_lead:.0f} A rms: {q_lead:.0f} W/m; PTFE 0.25 mm wall on the axle bore, about 1 K.m/W "
    f"-> about {q_lead:.0f} K above the axle [E]. Rated 260 C: OK. Verify on the first motor (thermocouple on a lead).")
say("     Threading (review 3): the bore/cross-hole edge is radiused R2 and polished. Pull one cable at a time with a steel pull")
say("     wire: sensor cable first, then the three PTFE leads with silicone grease. Trial-pull on the first axle before the stator")
say("     is fitted (acceptance step). Sensor cable: 6-core shielded, PTFE-insulated, rated 200 C, OD 5.0 max.")
say("     Leads are PTFE from the winding to a crimped, adhesive-lined splice 250 mm outside the axle, then 10 mm2 harness.")

# torque arms. review 3: bolt at 80 mm, 30 deg below horizontal; it sits in a horizontal slot, so it reacts only
# vertically and the effective lever is the horizontal distance.
T_arm = T_axle / 2
ARM_R = 0.080
ARM_LEVER = ARM_R * math.cos(math.radians(30))
F_arm = T_axle / ARM_LEVER
M_pl = F_arm * (ARM_R - 0.020)
sig_pl = M_pl / (8e-3 * 34e-3 ** 2 / 6)
say(f"   Torque plates: bolt r {ARM_R*1e3:.0f} mm, horizontal lever {ARM_LEVER*1e3:.1f} mm; worst case one plate {F_arm/1e3:.1f} kN. "
    f"Plate 8 mm S355 root section 34 mm: {sig_pl/1e6:.0f} MPa, safety {355e6/sig_pl:.1f}")
# review 3: spider. C45 insert cast into the A356 spider; 8x7 key 32 mm (effective 24 mm) bears on steel
p_key = 2 * T_axle / (0.028 * 0.003 * 0.024)
say(f"   Spider key 8x7x32 in a C45 insert: hub-side pressure {p_key/1e6:.0f} MPa at shock torque vs 0.9 x 430 = 387 MPa (static); "
    "Loctite 648 on the insert bore carries torque in parallel. Axial stop: M6 cone-point set screw into a dimple in the key.")
# bearing life
P_brg = F_static / 2 * 1.3   # equivalent dynamic load with 1.3 road factor
for name, Cdyn in (("6204-2RS (20x47x14)", 13.5e3), ("6205-2RS (25x52x15)", 14.8e3)):
    L10 = (Cdyn / P_brg) ** 3 * 1e6
    km = L10 / (1000 / (2 * math.pi * r))
    say(f"   Bearing {name}: C {Cdyn/1e3:.1f} kN [S SKF catalogue], P {P_brg:.0f} N, L10 {km/1e3:,.0f} thousand km")
# magnets
m_one = D2["masses_kg"]["magnets"] / D2["poles"]
w_max = T1["v_uncontrolled_regen_kmh"] / 3.6 / r
r_mag = (G["magnet_inner_d"] + G["magnet_thickness"]) / 2 * mm
F_cent = m_one * w_max ** 2 * r_mag
F_tan = T1["peak_torque_Nm"] * 1.5 / r_mag / D2["poles"]
A_bond = G["magnet_width"] * G["magnet_length"] * 1e-6
say(f"   Magnets: centrifugal {F_cent:.0f} N per magnet at {T1['v_uncontrolled_regen_kmh']} km/h pushes INTO the ring "
    "(outer rotor), so retention is inherent")
say(f"   Magnet tangential load {F_tan:.0f} N -> adhesive shear {F_tan/A_bond/1e6:.3f} MPa vs about 10 MPa for "
    "structural acrylic/epoxy: safety > 100. Backup: glass-epoxy spacers between magnets + end retaining ring")
# rotor ring hoop/radial stiffness (unbalanced magnetic pull with 0.15 mm eccentricity)
ecc = 0.15e-3
Bg = 0.85
F_ump = (Bg ** 2 / (2 * 4e-7 * math.pi)) * math.pi * Ds * L * (ecc / (gap + G['magnet_thickness'] * mm / 1.05)) * 0.5
say(f"   Unbalanced magnetic pull at 0.15 mm eccentricity: about {F_ump:.0f} N (bearings and axle sized above cover it)")
# brake
m_two = T1["gross_two_up_kg"]
E_stop = 0.5 * m_two * (60 / 3.6) ** 2
E_rear = 0.4 * E_stop
say(f"   Brake: one stop from 60 km/h two up = {E_stop/1e3:.0f} kJ, about {E_rear/1e3:.0f} kJ at the rear drum without regen.")
say(f"     Shell (5.5 kg Al) temperature rise per stop: {E_rear/(5.5*900):.1f} K. Drum liner: grey cast iron HT250, 110 mm ID [M B1].")
T_brake = 0.6 * 9.81 * rear_kg * r
say(f"     Max rear brake torque about {T_brake:.0f} Nm (mu 0.6 x rear load): liner-to-casting key and cover bolts sized for 2x this")

out = {"steady": res, "t_grade10_min": (t_g / 60 if t_g else None), "t_grade10_to_derate_min": t_g125 / 60, "climbs": climbs, "t_peak_s": t_p, "t_peak_hot_s": t_ph,
       "shell_od_mm": D_shell * 1e3, "shell_width_mm": W_shell * 1e3, "ring_t_mm": RING_T * 1e3,
       "axle": {"bearing_seat_d_mm": 20, "outboard_d_mm": 20, "dd_flats_mm": 18, "thread": "M20x1.5", "cable_bore_mm": 13, "span_dropout_mm": SPAN_DROP * 1e3, "span_bearing_mm": SPAN_BRG * 1e3,
                "cross_hole_z_mm": CROSS_Z_MM, "centre_section_safety": AXLE_YIELD / sig_c, "fillet_goodman_safety": n_good, "nut_torque_Nm": NUT_TORQUE, "lead": "3 x M22759/12-10 PTFE 10 AWG", "bore_fill_pct": fill * 100, "nut_clamp_kN": F_clamp / 1e3,
                "center_d_mm": 28, "material": "42CrMo4 Q+T"},
       "bearings": "6204-2RS both sides (6205-2RS option on brake side)"}
json.dump(out, open(os.path.join(OUT, "phase3_results.json"), "w"), indent=2)
open(os.path.join(OUT, "phase3_report.txt"), "w").write("\n".join(lines) + "\n")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
for idx, lab in ((1, "winding"), (2, "stator"), (5, "rotor"), (6, "shell")):
    ax[0].plot(hist_g[:, 0] / 60, hist_g[:, idx], label=lab)
    ax[1].plot(hist_p[:, 0], hist_p[:, idx], label=lab)
for a, title, xl in ((ax[0], "10 % grade, 30 km/h, two up", "minutes"), (ax[1], "Peak torque 140 Nm", "seconds")):
    a.axhline(T_WIND_LIMIT, color="r", ls=":", label="winding limit")
    a.axhline(T_MAG_LIMIT, color="k", ls=":", label="magnet limit")
    a.set_title(title); a.set_xlabel(xl); a.set_ylabel("C"); a.grid(alpha=0.3); a.legend(fontsize=8)
ax[1].set_xlim(0, 120)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "phase3_transient.png"), dpi=120)
