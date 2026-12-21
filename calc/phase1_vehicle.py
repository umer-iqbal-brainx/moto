"""Phase 1: vehicle dynamics for the CD 70 electric conversion.

Outputs:
  calc/out/phase1_targets.json   frozen targets used by later phases
  calc/out/phase1_report.txt     human-readable results
  calc/out/phase1_power_speed.png
Run:  .venv/bin/python calc/phase1_vehicle.py
"""
import json
import math
import os

from params import *  # noqa: F401,F403
from params import v

OUT = os.path.join(os.path.dirname(__file__), "out")
os.makedirs(OUT, exist_ok=True)
lines = []


def say(s=""):
    print(s)
    lines.append(s)


# ---------------------------------------------------------------- mass
bike_mass = sum(val for val, _ in MASS.values())
m_solo = bike_mass + v(RIDER_SOLO)
m_two = bike_mass + v(RIDERS_TWO_UP)
say("PHASE 1 VEHICLE DYNAMICS  (labels: [C] calculated by this script)")
say("=" * 70)
say("1. Mass budget")
for k, (val, lab) in MASS.items():
    say(f"   {k:38s} {val:+7.1f} kg  {lab}")
say(f"   EV curb mass                           {bike_mass:7.1f} kg  [C]")
say(f"   Gross, solo                            {m_solo:7.1f} kg  [C]")
say(f"   Gross, two up                          {m_two:7.1f} kg  [C]")

# ---------------------------------------------------------------- tire load
half_pax = v(RIDERS_TWO_UP) / 2.0
rear_static = (bike_mass * v(REAR_SHARE["bike"]) + half_pax * v(REAR_SHARE["rider"])
               + half_pax * v(REAR_SHARE["passenger"]))
front_static = m_two - rear_static
say()
say("2. Static axle loads, two up")
say(f"   Rear  {rear_static:6.1f} kg   Front {front_static:6.1f} kg   [C]")

tire_rows = []
say("   Tire candidates (rear):")
for name, (w, ar, rim_in, li, lab) in TIRES.items():
    r_free = (rim_in * 25.4 / 2 + w * ar) / 1000.0
    r_roll = r_free * v(ROLLING_RADIUS_FACTOR)
    cap = LOAD_INDEX_KG[li]
    ok = cap >= rear_static * (1 + v(TIRE_LOAD_MARGIN))
    tire_rows.append((name, r_roll, cap, ok))
    say(f"   {name:30s} r_roll {r_roll*1000:5.1f} mm  LI {li} = {cap} kg  "
        f"{'OK' if ok else ('OVERLOADED' if cap < rear_static else 'NO MARGIN')} ({100*rear_static/cap:4.0f} % of rating)  {lab}")

# choose the smallest tire that passes
chosen = next(t for t in tire_rows if t[3])
TIRE_NAME, R = chosen[0], chosen[1]
say(f"   -> Selected rear tire: {TIRE_NAME}, rolling radius {R*1000:.1f} mm [C]")


# ---------------------------------------------------------------- road load
def road_force(m, cda, vel, grade=0.0, crr=None, accel=0.0):
    crr = v(CRR) if crr is None else crr
    th = math.atan(grade)
    return (m * G * (crr * math.cos(th) + math.sin(th))
            + 0.5 * v(RHO_AIR) * cda * vel ** 2
            + m * v(ROT_INERTIA_FACTOR) * accel)


def kmh(x):
    return x / 3.6


say()
say("3. Steady-speed road load on flat ground")
say("   speed   | solo: F N  T Nm  P kW | two up: F N  T Nm  P kW | two up rough road P kW")
curve = []
for spd in range(10, 75, 5):
    vel = kmh(spd)
    fs = road_force(m_solo, v(CDA_SOLO), vel)
    ft = road_force(m_two, v(CDA_TWO_UP), vel)
    fr = road_force(m_two, v(CDA_TWO_UP), vel, crr=v(CRR_ROUGH))
    curve.append((spd, fs * vel / 1000, ft * vel / 1000, fr * vel / 1000))
    say(f"   {spd:3d} km/h | {fs:6.0f} {fs*R:5.1f} {fs*vel/1000:5.2f}       | "
        f"{ft:6.0f} {ft*R:5.1f} {ft*vel/1000:5.2f}        | {fr*vel/1000:5.2f}")

vt = kmh(v(V_TOP_KMH))
f_cruise_two = road_force(m_two, v(CDA_TWO_UP), vt)
f_cruise_solo = road_force(m_solo, v(CDA_SOLO), vt)
t_cruise_two = f_cruise_two * R
p_cruise_two = f_cruise_two * vt
p_cruise_solo = f_cruise_solo * vt
rpm_top = vt / (2 * math.pi * R) * 60

# speed where two-up road load equals nameplate power
def speed_at_power(m, cda, p):
    lo, hi = 1.0, 40.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if road_force(m, cda, mid) * mid > p:
            hi = mid
        else:
            lo = mid
    return lo * 3.6

v_name_two = speed_at_power(m_two, v(CDA_TWO_UP), v(RATED_NAMEPLATE_W))
v_name_solo = speed_at_power(m_solo, v(CDA_SOLO), v(RATED_NAMEPLATE_W))

say()
say("4. Key operating points")
say(f"   Wheel speed at {v(V_TOP_KMH):.0f} km/h: {rpm_top:.0f} rpm [C]")
say(f"   Cruise 60 km/h two up: force {f_cruise_two:.0f} N, torque {t_cruise_two:.1f} Nm, "
    f"wheel power {p_cruise_two/1000:.2f} kW [C]")
say(f"   Cruise 60 km/h solo:   wheel power {p_cruise_solo/1000:.2f} kW [C]")
say(f"   Sustained speed at 1500 W nameplate: two up {v_name_two:.0f} km/h, solo {v_name_solo:.0f} km/h [C]")

# grade
f_hold = road_force(m_two, v(CDA_TWO_UP), kmh(5), grade=v(GRADE_HOLD))
f_start = road_force(m_two, v(CDA_TWO_UP), kmh(5), grade=v(GRADE_START), accel=v(ACCEL_ON_GRADE))
t_hold = f_hold * R
t_start = f_start * R
T_PEAK = math.ceil(max(t_hold, t_start) * 1.10 / 5) * 5  # 10 percent margin, round up to 5 Nm
say(f"   Hold {100*v(GRADE_HOLD):.0f} % grade two up: {t_hold:.0f} Nm [C]")
say(f"   Start {100*v(GRADE_START):.0f} % grade two up at {v(ACCEL_ON_GRADE)} m/s2: {t_start:.0f} Nm [C]")
say(f"   -> Peak torque target (max of above + 10 %): {T_PEAK} Nm [C]")

# corner speed and acceleration
P_PEAK = v(PEAK_OUTPUT_W)
w_corner = P_PEAK / T_PEAK
v_corner = w_corner * R * 3.6


def accel_time(m, cda, v_end_kmh, dt=0.01):
    t, vel = 0.0, 0.0
    while vel < kmh(v_end_kmh):
        w = vel / R
        torque = T_PEAK if w * T_PEAK <= P_PEAK else P_PEAK / max(w, 1e-6)
        f_net = torque / R - road_force(m, cda, vel)
        if f_net <= 0:
            return float("inf")
        vel += f_net / (m * v(ROT_INERTIA_FACTOR)) * dt
        t += dt
    return t

say(f"   Constant-torque region up to {v_corner:.0f} km/h ({w_corner*60/(2*math.pi):.0f} rpm) at {P_PEAK/1000:.1f} kW [C]")
say(f"   0-40 km/h: solo {accel_time(m_solo, v(CDA_SOLO), 40):.1f} s, two up {accel_time(m_two, v(CDA_TWO_UP), 40):.1f} s [C]")
say(f"   0-60 km/h: solo {accel_time(m_solo, v(CDA_SOLO), 60):.1f} s, two up {accel_time(m_two, v(CDA_TWO_UP), 60):.1f} s [C]")

# grade-climbing at sustained power
def climb_speed(grade, p):
    lo, hi = 0.5, 30.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if road_force(m_two, v(CDA_TWO_UP), mid, grade=grade) * mid > p:
            hi = mid
        else:
            lo = mid
    return lo * 3.6

say("   Two-up climbing speed at continuous 2.5 kW / peak 3.0 kW:")
for g in (0.04, 0.06, 0.08, 0.10, 0.15):
    say(f"     {100*g:4.0f} % grade: {climb_speed(g, 2500):4.0f} km/h / {climb_speed(g, 3000):4.0f} km/h")

# ---------------------------------------------------------------- battery and currents
n = v(CELLS_SERIES)
V_NOM = n * v(V_CELL_NOM)
V_FULL = n * v(V_CELL_FULL)
V_LOW = n * v(V_CELL_LOW_LOADED)
V_CUT = n * v(V_CELL_CUTOFF)
E_PACK = V_NOM * v(PACK_AH)
E_USE = E_PACK * v(PACK_USABLE)

p_elec_cruise = p_cruise_two / (v(ETA_MOTOR_CRUISE) * v(ETA_CTRL))
p_elec_peak = P_PEAK / (v(ETA_MOTOR_PEAK) * v(ETA_CTRL))
i_cruise = p_elec_cruise / V_LOW
i_peak = p_elec_peak / V_LOW
I_BATT_LIMIT = math.ceil(i_peak / 5) * 5
say()
say("5. Battery and DC currents")
say(f"   Pack: {n}S LFP, {V_NOM:.1f} V nominal, {V_FULL:.1f} V full, {V_LOW:.1f} V loaded low, "
    f"{V_CUT:.1f} V cutoff [C]")
say(f"   Energy {E_PACK:.0f} Wh rated, {E_USE:.0f} Wh usable [C]")
say(f"   Cruise 60 km/h two up: {p_elec_cruise/1000:.2f} kW electrical, {i_cruise:.0f} A at low SoC [C]")
say(f"   Peak 3 kW output: {p_elec_peak/1000:.2f} kW electrical, {i_peak:.0f} A at low SoC [C]")
say(f"   -> Controller battery current limit: {I_BATT_LIMIT} A [C]")
say(f"   -> BMS: continuous rating >= {math.ceil(i_cruise*1.4/10)*10} A, peak >= {math.ceil(I_BATT_LIMIT*1.5/10)*10} A for 10 s [C]")
say(f"   Pack C-rate at cruise {i_cruise/v(PACK_AH):.2f} C, at peak {I_BATT_LIMIT/v(PACK_AH):.2f} C [C]")
sag = I_BATT_LIMIT * v(PACK_R_OHM)
say(f"   Voltage sag at peak current: {sag:.1f} V [C]")

# ---------------------------------------------------------------- range
def wh_per_km_steady(m, cda, spd):
    vel = kmh(spd)
    p = road_force(m, cda, vel) * vel / (v(ETA_MOTOR_CRUISE) * v(ETA_CTRL)) + v(AUX_LOAD_W)
    return p / spd


def wh_per_km_city(m, cda, regen_frac):
    """Synthetic Pakistani city cycle: 0-40 km/h at 1.0 m/s2, cruise 300 m, brake at 1.2 m/s2, idle 15 s."""
    dt = 0.05
    e_in, e_regen, dist, t = 0.0, 0.0, 0.0, 0.0
    vel = 0.0
    # accelerate
    while vel < kmh(40):
        f = road_force(m, cda, vel, accel=1.0)
        e_in += f * vel / (v(ETA_MOTOR_PEAK) * v(ETA_CTRL)) * dt
        vel += 1.0 * dt
        dist += vel * dt
        t += dt
    # cruise 300 m
    f = road_force(m, cda, vel)
    tc = 300 / vel
    e_in += f * vel / (v(ETA_MOTOR_CRUISE) * v(ETA_CTRL)) * tc
    dist += 300
    t += tc
    # brake
    while vel > 0:
        f_road = road_force(m, cda, vel)
        f_brake_needed = m * v(ROT_INERTIA_FACTOR) * 1.2 - f_road
        if f_brake_needed > 0:
            e_regen += f_brake_needed * vel * regen_frac * v(ETA_MOTOR_PEAK) * v(ETA_CTRL) * dt
        vel -= 1.2 * dt
        dist += max(vel, 0) * dt
        t += dt
    t += 15
    e_aux = v(AUX_LOAD_W) * t
    e_net = (e_in - e_regen + e_aux) / 3600.0
    return e_net / (dist / 1000.0), dist / t * 3.6

say()
say("6. Energy use and range (usable energy, new pack)")
rng = {}
for label, m, cda in (("solo", m_solo, v(CDA_SOLO)), ("two up", m_two, v(CDA_TWO_UP))):
    for spd in (40, 50, 60):
        whk = wh_per_km_steady(m, cda, spd)
        rng[f"{label}_steady_{spd}"] = E_USE / whk
        say(f"   {label:6s} steady {spd} km/h: {whk:5.1f} Wh/km -> {E_USE/whk:5.0f} km [C]")
    for regen in (0.0, 0.3):
        whk, vavg = wh_per_km_city(m, cda, regen)
        rng[f"{label}_city_regen{int(regen*100)}"] = E_USE / whk
        say(f"   {label:6s} city cycle (avg {vavg:.0f} km/h, regen {int(regen*100)} %): {whk:5.1f} Wh/km -> {E_USE/whk:5.0f} km [C]")

# ---------------------------------------------------------------- motor voltage constant
# Back-EMF at 60 km/h is set so the controller can still drive cruise current at loaded low pack voltage.
V_PHASE_MAX = v(SVPWM_MOD_MAX) * V_LOW / math.sqrt(3)
E_FRACTION = 0.84  # back-EMF share of available phase voltage at 60 km/h; rest covers IR and wL*I drops
w_top = vt / R
KE_PH = E_FRACTION * V_PHASE_MAX / w_top          # phase peak V per mech rad/s
KT = 1.5 * KE_PH                                 # Nm per A (phase peak, amplitude-invariant)
w_nl_nom = (V_NOM / math.sqrt(3)) / KE_PH
w_nl_full = (V_FULL / math.sqrt(3)) / KE_PH
v_uncontrolled = (V_FULL / (math.sqrt(3) * KE_PH)) * R * 3.6  # line-line peak EMF = Vfull
I_CRUISE_PH = t_cruise_two / KT
I_PEAK_PH = T_PEAK / KT
say()
say("7. Motor constant targets (refined in Phase 2)")
say(f"   Available phase voltage (peak) at loaded low pack: {V_PHASE_MAX:.1f} V [C]")
say(f"   Ke target: {KE_PH:.3f} V/(rad/s) phase peak, i.e. {KE_PH*math.sqrt(3)*2*math.pi/60*1000:.1f} V line-line peak per 1000 rpm [C]")
say(f"   Kt target: {KT:.3f} Nm/A (phase peak current) [C]")
say(f"   No-load speed: {w_nl_nom*60/(2*math.pi):.0f} rpm at nominal ({w_nl_nom*R*3.6:.0f} km/h), "
    f"{w_nl_full*60/(2*math.pi):.0f} rpm at full charge [C]")
say(f"   Back-EMF exceeds full pack voltage above {v_uncontrolled:.0f} km/h (uncontrolled regen limit) [C]")
say(f"   Phase current: cruise {I_CRUISE_PH:.0f} A peak ({I_CRUISE_PH/math.sqrt(2):.0f} A rms), "
    f"peak torque {I_PEAK_PH:.0f} A peak ({I_PEAK_PH/math.sqrt(2):.0f} A rms), before saturation [C]")
say("   Top speed is a firmware limit (60 km/h in mode 3), not the motor's natural no-load speed.")

# ---------------------------------------------------------------- freeze
targets = {
    "date": "2026-11-15",
    "ev_curb_mass_kg": round(bike_mass, 1),
    "gross_two_up_kg": round(m_two, 1),
    "gross_solo_kg": round(m_solo, 1),
    "rear_axle_static_two_up_kg": round(rear_static, 1),
    "rear_tire": TIRE_NAME,
    "rolling_radius_m": round(R, 4),
    "v_top_kmh": v(V_TOP_KMH),
    "rpm_at_top_speed": round(rpm_top, 1),
    "cruise_torque_two_up_Nm": round(t_cruise_two, 1),
    "cruise_power_two_up_W": round(p_cruise_two),
    "cruise_power_solo_W": round(p_cruise_solo),
    "continuous_thermal_target_W": 2500,
    "continuous_thermal_target_rpm": round(rpm_top),
    "peak_torque_Nm": T_PEAK,
    "peak_output_W": P_PEAK,
    "nameplate_W": v(RATED_NAMEPLATE_W),
    "v_pack_nom": V_NOM, "v_pack_full": V_FULL, "v_pack_low_loaded": V_LOW, "v_pack_cutoff": V_CUT,
    "pack_wh_usable": round(E_USE),
    "i_batt_cruise_A": round(i_cruise, 1),
    "i_batt_limit_A": I_BATT_LIMIT,
    "ke_phase_peak_V_per_rad_s": round(KE_PH, 4),
    "kt_Nm_per_A_peak": round(KT, 4),
    "i_phase_cruise_A_peak": round(I_CRUISE_PH, 1),
    "i_phase_peak_A_peak": round(I_PEAK_PH, 1),
    "v_uncontrolled_regen_kmh": round(v_uncontrolled),
    "range_km": {k: round(x) for k, x in rng.items()},
}
with open(os.path.join(OUT, "phase1_targets.json"), "w") as f:
    json.dump(targets, f, indent=2)
with open(os.path.join(OUT, "phase1_report.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s = [c[0] for c in curve]
    plt.figure(figsize=(7, 4.5))
    plt.plot(s, [c[1] for c in curve], label="Solo, flat")
    plt.plot(s, [c[2] for c in curve], label="Two up, flat")
    plt.plot(s, [c[3] for c in curve], "--", label="Two up, rough road (Crr 0.020)")
    plt.axhline(1.5, color="gray", ls=":", label="1500 W nameplate")
    plt.axhline(2.5, color="tab:red", ls=":", label="2500 W thermal target")
    plt.axhline(3.0, color="black", ls=":", label="3000 W peak")
    plt.xlabel("Speed (km/h)")
    plt.ylabel("Wheel power (kW)")
    plt.title("CD 70 EV road-load power (calculated)")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "phase1_power_speed.png"), dpi=130)
except ImportError:
    pass
