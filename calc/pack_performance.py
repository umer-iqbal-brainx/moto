"""Performance on the two supported battery packs: 72 V (24S, default) and 60 V (20S).

Same motor, same controller, same current limits. Uses the phase 2 motor constants and loss model, and the voltage
the firmware really uses (VLIN 0.90 in firmware/src/ctrl.c, not the 0.95 of phases 1 and 2).
Inputs : calc/params.py, firmware/src/ctrl.c (voltage and field-weakening limits), calc/out/phase1_targets.json, phase2_design.json, phase3_results.json
Outputs: calc/out/pack_performance.json, calc/out/pack_performance.txt
Run after phase 3 and before phase 5.
"""
import json
import math
import os
import re

from params import (AUX_LOAD_W, CDA_TWO_UP, CELLS_SERIES, CELLS_SERIES_60V, CRR, ETA_CTRL, G, PACK_AH, PACK_USABLE,
                    PHASE_LIMIT_A, RHO_AIR, V_CELL_NOM, V_TOP_KMH, pack_limits, v)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CTRL_C = open(os.path.join(HERE, "..", "firmware", "src", "ctrl.c")).read()
T1 = json.load(open(os.path.join(OUT, "phase1_targets.json")))
D2 = json.load(open(os.path.join(OUT, "phase2_design.json")))
R3 = json.load(open(os.path.join(OUT, "phase3_results.json")))
OPS = {o["name"]: o for o in D2["operating_points"]}
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def fw_define(name):
    """Value of a numeric #define in firmware/src/ctrl.c, so these results cannot drift from the firmware."""
    m = re.search(rf"^#define\s+{name}\s+([0-9.]+)f\b", CTRL_C, re.M)
    if not m:
        raise SystemExit(f"{name} not found in firmware/src/ctrl.c")
    return float(m.group(1))


VLIN = fw_define("VLIN")
FW_START = math.sqrt(fw_define("FW_SAT"))     # field weakening starts at this share of the voltage limit
ID_FW_MAX = fw_define("FW_ID_MAX_A")
I_BATT = float(T1["i_batt_limit_A"])
I_PHASE = v(PHASE_LIMIT_A)
RW, M2, PP = T1["rolling_radius_m"], T1["gross_two_up_kg"], D2["pole_pairs"]
C2, W2, ST, FX, MK = D2["constants"], D2["winding"], D2["steel"], D2["fixed"], D2["masses_kg"]
KE80, KE20, LS = C2["Ke_80C"], C2["Ke_20C"], C2["Ls_uH"] * 1e-6
R20, R120 = W2["R20_mOhm"] * 1e-3, W2["R120_mOhm"] * 1e-3
CRUISE, NAMEPLATE = OPS["Cruise 60 km/h two up (2.5 kW)"], OPS["Nameplate 1500 W at 60 km/h"]


def core_w(rpm, ke):
    """Iron loss per kg and T^2, at the magnet strength that gives this ke."""
    f = PP * rpm / 60
    return ST["build_factor"] * (ST["kh"] * f + ST["ke"] * f * f) * (ke / KE20) ** 2


# Phase 2 stores the tooth flux density only with the armature part added, so take teeth + yoke from one iron-loss
# point. The other phase 2 points then check this copy of the model (asserts below).
CORE = CRUISE["p_fe_W"] / core_w(CRUISE["rpm"], KE80)


def road_torque(kmh, grade=0.0):
    th, u = math.atan(grade), kmh / 3.6
    return (M2 * G * (v(CRR) * math.cos(th) + math.sin(th)) + 0.5 * v(RHO_AIR) * v(CDA_TWO_UP) * u * u) * RW


def op(torque, kmh, vbus, ke=KE80, r=R120):
    """Motor operating point, with field weakening if the voltage limit needs it. Same equations as phase 2."""
    wm = kmh / 3.6 / RW
    we, iq, vph = PP * wm, torque / (1.5 * ke), VLIN * FW_START * vbus / math.sqrt(3)

    def volts(i_d):
        return math.hypot(r * iq + wm * ke + we * LS * i_d, r * i_d - we * LS * iq)

    i_d = 0.0
    if volts(0.0) > vph:
        lo, hi = -400.0, 0.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if volts(mid) > vph else (mid, hi)
        i_d = hi
    i, rpm = math.hypot(iq, i_d), wm * 60 / (2 * math.pi)
    k = rpm / 562.0
    p_cu = 1.5 * r * i * i
    p_loss = p_cu + CORE * core_w(rpm, ke) + 15.0 * k * k * (i / 50) ** 2 + 3.0 * k * k + 8.0 * k + 4.0 * k * k
    p_dc = (torque * wm + p_loss) / v(ETA_CTRL)
    return dict(torque_Nm=torque, kmh=kmh, vbus_V=vbus, iq_A=iq, id_A=i_d, i_A_peak=i, v_req_V=volts(i_d),
                v_no_fw_V=volts(0.0), v_avail_V=vph, p_out_W=torque * wm, p_cu_W=p_cu, p_loss_W=p_loss,
                p_dc_W=p_dc, i_batt_A=p_dc / vbus)


for _n in ("Nameplate 1500 W at 60 km/h", "Cruise 60 km/h two up (2.5 kW)", "Cruise 50 km/h two up", "10 % grade 30 km/h two up"):
    _o = OPS[_n]
    _m = op(_o["torque_Nm"], _o["rpm"] * 2 * math.pi / 60 * RW * 3.6, 80.0)
    assert abs(_m["v_req_V"] / _o["v_req_V"] - 1) < 0.005, (_n, _m["v_req_V"], _o["v_req_V"])
    assert abs(_m["p_loss_W"] / _o["p_loss_W"] - 1) < 0.01, (_n, _m["p_loss_W"], _o["p_loss_W"])


def winding_temp_60(p_cu):
    """Steady winding temperature at 60 km/h, linear in copper loss through the two phase 3 points at that speed."""
    ta, tb = (R3["steady"][k]["winding"] for k in ("Nameplate 1500 W, 60 km/h", "Cruise 2.5 kW, 60 km/h two up"))
    return ta + (tb - ta) * (p_cu - NAMEPLATE["p_cu_W"]) / (CRUISE["p_cu_W"] - NAMEPLATE["p_cu_W"])


def max_speed(vbus, grade=0.0, no_fw=False, ke=KE80, r=R120):
    """Highest steady two-up speed inside every firmware limit, ignoring the 60 km/h speed limiter."""
    best = 0.0
    for i in range(50, 1200):
        o = op(road_torque(i / 10, grade), i / 10, vbus, ke, r)
        if o["id_A"] < (0.0 if no_fw else -ID_FW_MAX) or o["i_batt_A"] > I_BATT or o["i_A_peak"] > I_PHASE:
            break
        best = i / 10
    return best


VT = v(V_TOP_KMH)
packs = {}
for name, n in (("72V", v(CELLS_SERIES)), ("60V", v(CELLS_SERIES_60V))):
    lim = pack_limits(n)
    r = {"limits": lim}
    for tag, vb in (("low", lim["low_loaded_V"]), ("nominal", lim["nominal_V"])):
        cr = op(road_torque(VT), VT, vb)
        r[tag] = {
            "vbus_V": vb, "cruise60": cr, "cruise60_winding_C": round(winding_temp_60(cr["p_cu_W"]), 1),
            "cruise60_cold": op(road_torque(VT), VT, vb, KE20, R20),
            "grade10_30": op(road_torque(30, 0.10), 30, vb),
            "max_speed_no_fw_kmh": max_speed(vb, no_fw=True), "max_speed_flat_kmh": max_speed(vb),
            "max_speed_10pct_kmh": max_speed(vb, 0.10), "max_dc_power_W": I_BATT * vb,
        }
    r["emf_equals_full_pack_kmh"] = {k: lim["full_V"] / math.sqrt(3) / ke * RW * 3.6 for k, ke in (("hot", KE80), ("cold", KE20))}
    r["energy_usable_Wh"] = n * v(V_CELL_NOM) * v(PACK_AH) * v(PACK_USABLE)
    r["range_60_two_up_km"] = r["energy_usable_Wh"] / ((r["nominal"]["cruise60"]["p_dc_W"] + v(AUX_LOAD_W)) / VT)
    r["bms_continuous_A"] = math.ceil(r["low"]["cruise60"]["i_batt_A"] * 1.4 / 10) * 10
    packs[name] = r
A, B = packs["72V"], packs["60V"]


def row(label, f, fmt="{:.1f}"):
    say(f"   {label:60s} {fmt.format(f(A)):>11s} {fmt.format(f(B)):>11s}")


say("BATTERY PACK COMPARISON ([C] unless labelled; two riders, hot motor, firmware voltage limit)")
say("=" * 88)
say(f"Same motor, controller and limits: {I_PHASE:.0f} A phase, {I_BATT:.0f} A battery. Usable phase voltage {VLIN} x Vbus / sqrt(3).")
say(f"   {'':60s} {'72 V (%dS)' % A['limits']['series']:>11s} {'60 V (%dS)' % B['limits']['series']:>11s}")
say("1. Pack voltages and firmware limits, V")
for key in ("nominal_V", "full_V", "low_loaded_V", "bus_undervoltage_fw_V", "undervoltage_derate_start_V",
            "regen_taper_start_V", "regen_zero_V", "bus_overvoltage_fw_V"):
    row(key, lambda p: p["limits"][key])
for tag, title in (("low", "2. Low pack under load (3.0 V per cell)"), ("nominal", "3. Nominal voltage (3.2 V per cell)")):
    say(title)
    row("Phase voltage before field weakening starts, V", lambda p: p[tag]["cruise60"]["v_avail_V"])
    row("Phase voltage needed at 60 km/h without field weakening, V", lambda p: p[tag]["cruise60"]["v_no_fw_V"])
    row("Highest flat speed without field weakening, km/h", lambda p: p[tag]["max_speed_no_fw_kmh"])
    row("Highest flat speed, speed limiter ignored, km/h", lambda p: p[tag]["max_speed_flat_kmh"])
    row("Cruise 60 km/h: field-weakening current, A", lambda p: p[tag]["cruise60"]["id_A"])
    row("Cruise 60 km/h, cold motor: field-weakening current, A", lambda p: p[tag]["cruise60_cold"]["id_A"])
    row("Cruise 60 km/h: phase current, A peak", lambda p: p[tag]["cruise60"]["i_A_peak"])
    row("Cruise 60 km/h: battery current, A", lambda p: p[tag]["cruise60"]["i_batt_A"])
    row("Cruise 60 km/h: battery power, W", lambda p: p[tag]["cruise60"]["p_dc_W"], "{:.0f}")
    row("Cruise 60 km/h: steady winding temperature in 50 C air, C", lambda p: p[tag]["cruise60_winding_C"])
    row("10 % grade at 30 km/h: battery current needed, A", lambda p: p[tag]["grade10_30"]["i_batt_A"])
    row("10 % grade: highest speed, km/h", lambda p: p[tag]["max_speed_10pct_kmh"])
    row("Most battery power at the current limit, W", lambda p: p[tag]["max_dc_power_W"], "{:.0f}")
say("4. Other")
row("Usable energy at 30 Ah, Wh", lambda p: p["energy_usable_Wh"], "{:.0f}")
row("Range at 60 km/h two up, km", lambda p: p["range_60_two_up_km"], "{:.0f}")
row("BMS continuous rating (1.4 x low-pack cruise, next 10 A), A", lambda p: p["bms_continuous_A"], "{:.0f}")
row("Speed where back-EMF equals the full pack, hot motor, km/h", lambda p: p["emf_equals_full_pack_kmh"]["hot"], "{:.0f}")
row("Speed where back-EMF equals the full pack, cold motor, km/h", lambda p: p["emf_equals_full_pack_kmh"]["cold"], "{:.0f}")
say("   Above that speed (downhill only) the FET diodes charge the pack and the firmware cannot stop it.")

json.dump(packs, open(os.path.join(OUT, "pack_performance.json"), "w"), indent=2)
open(os.path.join(OUT, "pack_performance.txt"), "w").write("\n".join(lines) + "\n")
