"""Phase 5: controller power-stage calculations.

MOSFET conduction / switching / diode losses, junction temperatures, DC-link capacitor ripple,
shunt sizing, gate drive and bootstrap, auxiliary supply load, protection thresholds.
Inputs : calc/out/phase1_targets.json, calc/out/phase2_design.json, calc/out/pack_performance.json
Outputs: calc/out/phase5_controller.json, calc/out/phase5_report.txt
"""
import json
import math
import os

import params
from params import CELLS_SERIES, CELLS_SERIES_60V, pack_limits, v

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
T1 = json.load(open(os.path.join(OUT, "phase1_targets.json")))
D2 = json.load(open(os.path.join(OUT, "phase2_design.json")))
lines = []


def say(s=""):
    print(s)
    lines.append(s)


# ---------------------------------------------------------------- component data
FET = {  # Infineon IPB048N15N5, OptiMOS 5, 150 V, D2PAK  [S] LCSC C536509 listing; Qg/Qrr/Qsw [A] confirm on datasheet
    "mpn": "IPB048N15N5ATMA1", "Vds": 150, "Rds25_max": 4.8e-3, "k_T125": 1.85, "Qg": 80e-9, "Qsw": 28e-9,  # Qg 80 typ, Qgd 16 typ [S datasheet]; Qsw = Qgd + part of Qgs [A]
   
    "Vplateau": 5.5, "Rg_int": 1.0, "Qrr": 166e-9,  # datasheet max (83 nC typ) [S]
    "Qoss": 225e-9, "Rth_jc": 0.5, "Vf_diode": 0.9,
}
DRV = {"mpn": "UCC27712", "I_src": 1.8, "I_snk": 2.8, "R_on_src": 5.0, "R_on_snk": 2.5, "UVLO": 8.9}  # [S] 1.8/2.8 A; [A] R
V_GATE = 15.0
F_SW = 16e3
DEAD_T = 1000e-9       # review 2: 1.0 us (SPICE with real UCC27712 drive strength)
RG_EXT = 4.7            # per-FET turn-on resistor (turn-off: 1 ohm + Schottky), SPICE-checked
CGS_EXT = 10e-9         # per-FET external Cgs against Miller turn-on (calc/spice/half_bridge.py)
R_SHUNT = 0.25e-3        # 2 x 0.5 mOhm CSS4J-4026 in parallel (10 W each at 70 C terminal)
OPAMP_GAIN = 16.0       # STM32G431 internal PGA x16 with 0.25 mOhm: about +-425 A range
V_ADC_MID = 1.65
VBUS_MAX = T1["v_pack_full"]
RTH_FET_TO_CASE = 5.0   # [A] review 3: D2PAK on FR4 via array + gap pad, realistic value (was 2.5); measure on the first board
TAU_FET = 2.0           # [A] FET + pad + via array thermal time constant, s (measure)
RTH_CASE_AMB = 0.45     # [A] finned aluminum extrusion about 200 x 110 x 50 mm in partial airflow
T_AMB = 50.0
C_CASE = 900 * 0.9      # [A] 0.9 kg aluminum case, J/K

Kt = D2["constants"]["Kt_Nm_per_A_peak"]
ops = {o["name"]: o for o in D2["operating_points"]}
# Peak current: FEA shows saturation (164 Nm at 216 A vs 175 Nm linear). The firmware limit is set to
# PHASE_LIMIT_A so that the FEA torque still meets the 15 % two-up hill-start need (158 Nm) with margin.
PHASE_LIMIT_A = v(params.PHASE_LIMIT_A)
FEA = json.load(open(os.path.join(OUT, "fea_results.json"))) if os.path.exists(os.path.join(OUT, "fea_results.json")) else {}


def at_limit(op):
    o = dict(op)
    o["p_cu_W"] = op["p_cu_W"] * (PHASE_LIMIT_A / op["i_A_peak"]) ** 2
    o["i_A_peak"] = PHASE_LIMIT_A
    return o


CASES = [
    ("Cruise 60 km/h two up", ops["Cruise 60 km/h two up (2.5 kW)"], "continuous"),
    ("10 % grade 30 km/h two up", ops["10 % grade 30 km/h two up"], "18.3 min"),
    ("Peak torque", at_limit(ops["Peak torque at corner speed"]), "60 s"),
    ("Peak torque at standstill (stall)", at_limit(ops["Peak torque at standstill"]), "1 s"),
]


def modulation(op, vdc):
    return min(op["v_req_V"] / (vdc / 2), 1.15)


def losses(n_par, op, vdc=T1["v_pack_low_loaded"], stall=False):
    I_pk = op["i_A_peak"]
    I_rms = I_pk / math.sqrt(2)
    M = modulation(op, vdc)
    cosphi = 0.95
    # conduction per switch (sinusoidal PWM approximation, Mohan): I^2 R (1/8 + M cos(phi)/(3 pi))
    if stall:
        # at standstill one phase can sit at full current: worst switch carries I_pk at ~50 % duty
        i2_sw = I_pk ** 2 * 0.5
        i_avg_diode = I_pk * 0.5 * 0.5
    else:
        i2_sw = I_pk ** 2 * (1 / 8 + M * cosphi / (3 * math.pi))
        i_avg_diode = I_pk * (1 / (2 * math.pi) - M * cosphi / 8)
    R_hot = FET["Rds25_max"] * FET["k_T125"]
    p_cond_fet = i2_sw / n_par ** 2 * R_hot * 1  # per FET: (I/n)^2 R
    p_cond_fet = (i2_sw / n_par ** 2) * R_hot
    # switching: gate current shared by n_par FETs
    Rg_tot_on = DRV["R_on_src"] * n_par + RG_EXT + FET["Rg_int"]
    Rg_tot_off = DRV["R_on_snk"] * n_par + RG_EXT + FET["Rg_int"]
    i_on = min((V_GATE - FET["Vplateau"]) / Rg_tot_on, DRV["I_src"] / n_par)
    i_off = min(FET["Vplateau"] / Rg_tot_off, DRV["I_snk"] / n_par)
    t_on, t_off = FET["Qsw"] / i_on, FET["Qsw"] / i_off
    i_sw_avg = (I_pk / n_par) * (2 / math.pi) if not stall else I_pk / n_par
    e_sw = 0.5 * vdc * i_sw_avg * (t_on + t_off)
    e_rr = FET["Qrr"] * vdc * 0.5
    e_oss = 0.5 * FET["Qoss"] * vdc * 0.5
    p_sw_fet = (e_sw + e_rr + e_oss) * F_SW * (0.5 if not stall else 1.0)
    p_dead = 2 * DEAD_T * F_SW * FET["Vf_diode"] * (I_pk / n_par) * (2 / math.pi) * 0.5
    p_diode = FET["Vf_diode"] * i_avg_diode / n_par * 0.1  # FOC with sync rectification: body diode only in dead time
    p_fet = p_cond_fet + p_sw_fet + p_dead + p_diode
    return dict(M=M, I_rms=I_rms, p_cond=p_cond_fet, p_sw=p_sw_fet, p_dead=p_dead, p_fet=p_fet,
                p_total=p_fet * 6 * n_par, t_on=t_on, t_off=t_off)


def cap_ripple(op, vdc=T1["v_pack_low_loaded"]):
    """DC-link capacitor RMS current (Kolar / Renken analytic, sinusoidal PWM)."""
    M = modulation(op, vdc)
    c2 = 0.95 ** 2
    I_rms = op["i_A_peak"] / math.sqrt(2)
    return I_rms * math.sqrt(max(2 * M * (math.sqrt(3) / (4 * math.pi) + c2 * (math.sqrt(3) / math.pi - 9 * M / 16)), 0.0))


say("PHASE 5 CONTROLLER POWER STAGE ([C] unless labelled; Tamb 50 C)")
say("=" * 78)
say(f"MOSFET {FET['mpn']} 150 V, Rds(on) 4.8 mOhm max at 25 C [S]; Qg {FET['Qg']*1e9:.0f} nC, Qrr {FET['Qrr']*1e9:.0f} nC [A]")
say(f"Gate driver {DRV['mpn']} 1.8 A / 2.8 A [S]; PWM {F_SW/1e3:.0f} kHz, dead time {DEAD_T*1e9:.0f} ns, gate {V_GATE:.0f} V")
say()
say("1. MOSFET losses and temperatures for 3 and 4 parallel FETs per switch")
choice = None
results = {}
for n in (3, 4):
    say(f"   --- {n} FETs per switch ({6*n} total) ---")
    worst_ok = True
    for nm, op, dur in CASES:
        L = losses(n, op, stall=("stall" in nm))
        p_case = L["p_total"]
        T_case_ss = T_AMB + p_case * RTH_CASE_AMB
        if dur == "continuous":
            T_case = T_case_ss
        else:
            secs = {"18.3 min": 1098, "60 s": 60, "1 s": 1}[dur]
            # start from cruise steady state, first-order rise
            T0 = T_AMB + losses(n, CASES[0][1])["p_total"] * RTH_CASE_AMB
            tau = RTH_CASE_AMB * C_CASE
            T_case = T0 + (T_case_ss - T0) * (1 - math.exp(-secs / tau))
        zf = 1.0 if dur != "1 s" else (1 - math.exp(-1.0 / TAU_FET))     # short pulse: pad and vias not yet saturated
        T_j = T_case + L["p_fet"] * (RTH_FET_TO_CASE * zf + FET["Rth_jc"])
        ok = T_j <= 135.0
        worst_ok &= ok
        results[(n, nm)] = dict(L, T_case=T_case, T_j=T_j)
        say(f"   {nm:34s} Iph {L['I_rms']:5.0f} A rms  M {L['M']:.2f}  per FET {L['p_fet']:4.1f} W "
            f"(cond {L['p_cond']:.1f}, sw {L['p_sw']:.1f})  total {p_case:5.0f} W  case {T_case:5.1f} C  Tj {T_j:5.1f} C  "
            f"{'OK' if ok else 'HOT'} [{dur}]")
    if worst_ok and choice is None:
        choice = n
say("   Locked rotor: firmware clamps to 80 A after 1 s below 0.3 km/h (review 3: 5 K/W FET-to-case). Creeping at 0.3-1 km/h")
say("   (hill start) counts at 40 % because the current moves between legs (electrical period under 1.5 s), so 2.5 s.")
say(f"   -> Selected: {choice} FETs per switch ({6*choice} MOSFETs). Tj limit used: 135 C (175 C rating, 40 K margin)")
n = choice
L0 = results[(n, "Cruise 60 km/h two up")]
eta_ctrl_cruise = 1 - (L0["p_total"] + 6.0) / (T1["cruise_power_two_up_W"] / 0.925)
say(f"   Controller efficiency at cruise: {100*eta_ctrl_cruise:.1f} % (incl. 6 W logic and shunt losses)")
say(f"   Switching transitions: turn-on {L0['t_on']*1e9:.0f} ns, turn-off {L0['t_off']*1e9:.0f} ns per FET")

say()
say("2. DC-link capacitor ripple current")
rip = {}
for nm, op, dur in CASES[:3]:
    rip[nm] = cap_ripple(op)
    say(f"   {nm:34s} {rip[nm]:5.1f} A rms [{dur}]")
# review 3: ripple shares by impedance. Electrolytics (low ESR) in parallel with film took 86-96 % of the ripple,
# so the DC link is now film only (plus 9 x 1 uF MLCC at the legs).
FILM_N, FILM_C, FILM_A = 6, 100e-6, 27.4   # KEMET C4AQGBW6100P3MK 100 uF 450 V, 27.4 A rms [S distributor; confirm conditions]
FILM_DERATE = 0.5                           # [A] unknown test frequency/temperature: use half the listed rating
cap_cap = FILM_N * FILM_A * FILM_DERATE
say(f"   Bank: {FILM_N} x 100 uF 450 V PP film, {FILM_A} A each listed, {FILM_A*FILM_DERATE:.1f} A each used "
    f"(50 % derating) = {cap_cap:.0f} A rms capability; no electrolytics")
say(f"   Margin over the 18.3 min grade case: {cap_cap/rip['10 % grade 30 km/h two up']:.2f}x; "
    f"over peak (60 s): {cap_cap/rip['Peak torque']:.2f}x")
C_bus = FILM_N * FILM_C
dv = rip["Peak torque"] / (2 * math.pi * F_SW * C_bus) * math.sqrt(2)
say(f"   Bulk capacitance {C_bus*1e6:.0f} uF; switching ripple voltage about {dv:.2f} V peak at peak torque")
L_bat, R_bat = 1.0e-6, 0.045               # [A] 2 m battery loop, pack + cable resistance
z0 = math.sqrt(L_bat / C_bus)
say(f"   Battery-lead resonance {1/(2*math.pi*math.sqrt(L_bat*C_bus))/1e3:.1f} kHz, damping ratio {R_bat/(2*z0):.2f} "
    f"(battery resistance damps it). Peak 60 s relies on the listed rating: {FILM_N*FILM_A/rip['Peak torque']:.2f}x, film thermal time constant is minutes")
say("   BMS opens during full regen: bus peaks 93.2 V in the SIL model (hardware trip 96 V, film 450 V, FETs 150 V)")
say("   Voltage rating: 450 V film, 250 V MLCC for an 87.6 V bus")

say()
say("   Hardware OC at high duty (review 3): low-side shunts see phase current only while the low FET conducts.")
T_PWM = 1 / F_SW
di_dt = 87.6 / (2 * 79e-6)                       # phase-to-phase fault through two motor phases, full pack
lo_min = 0.05 * T_PWM
say(f"   At 95 % duty the low-side window is {lo_min*1e6:.1f} us (> 3 x 1 us comparator filter), so a trip is seen "
    f"within one PWM period: overshoot {di_dt*T_PWM:.0f} A, worst current at trip about {289 + di_dt*(T_PWM+1e-6):.0f} A")
say("   Magnet demag (phase 2): safe to 856 A at 120 C. FETs: 4 x IPB048N15N5 pulse rating far above 330 A. A hard B+ to")
say("   phase short with the high FET on bypasses the shunts: covered by the 80 A main fuse (125 V DC, 3 kA)")
say()
say("3. Current sensing (3 low-side shunts + STM32G431 internal PGA)")
I_full = (3.3 - V_ADC_MID - 0.05) / (R_SHUNT * OPAMP_GAIN)
I_pk = PHASE_LIMIT_A
p_sh_pk = 0.5 * (I_pk / math.sqrt(2)) ** 2 * R_SHUNT
p_sh_gr = 0.5 * (ops["10 % grade 30 km/h two up"]["i_A_peak"] / math.sqrt(2)) ** 2 * R_SHUNT
say(f"   Shunt {R_SHUNT*1e3:.2f} mOhm (2 x 0.5 mOhm parallel), gain {OPAMP_GAIN:.0f}: full scale +-{I_full:.0f} A (peak demand {I_pk:.0f} A)")
say(f"   Resolution {I_full*2/4096*1000:.0f} mA per LSB (12-bit)")
say(f"   Shunt power (total per phase, shared by 2 x 10 W parts): peak {p_sh_pk:.1f} W (60 s), grade {p_sh_gr:.1f} W, "
    f"stall {0.5*I_pk**2*R_SHUNT:.1f} W (1 s, then the firmware clamps to 80 A)")
OC_HW = 280.0   # above the 259 A software trip (1.15 x 225 A) so the latching software trip acts first
say(f"   Hardware overcurrent trip: {OC_HW:.0f} A peak (2 x LM339 window comparators on all 3 phases + bus OV -> TIM1 BKIN, CPU-independent)")
say(f"   Software limits: phase {math.ceil(I_pk/5)*5:.0f} A peak, battery {T1['i_batt_limit_A']} A")

say()
say("4. Gate drive and bootstrap")
Qtot = (FET["Qg"] + CGS_EXT * V_GATE) * n
p_gate = Qtot * V_GATE * F_SW * 6
C_boot = 10 * Qtot / 0.5
say(f"   Gate charge per switch {Qtot*1e9:.0f} nC; total gate-drive power {p_gate:.2f} W ({p_gate/V_GATE*1e3:.0f} mA at 15 V)")
say(f"   Bootstrap cap >= {C_boot*1e6:.2f} uF for 0.5 V droop with 10x margin -> 2 x 10 uF 25 V X7R (20 uF fitted); diode ES1D (200 V, 1 A)")
say("   UCC27712: 4 FETs x (10 nF + Qg) per output at 16 kHz and 12 V: about 0.37 W, about 40 K rise in SOIC-8 [E]; "
    "measure its case temperature in the enclosure at the grade test (limit 125 C).")
say(f"   Gate resistors: {RG_EXT} Ohm per FET turn-on; 1 Ohm + MBR0540 Schottky turn-off path; 10 nF + 10 kOhm gate-source")
say(f"   Max duty with SVPWM limited to 95 % keeps the bootstrap refreshed every PWM period")
I_aux_15 = p_gate / V_GATE + 0.060 + 0.020   # logic via 5 V buck + fan/relay headroom
say(f"   15 V rail load about {I_aux_15*1e3:.0f} mA -> 100 V+ input buck rated >= 300 mA (LM5164 1 A or LM5169 class)")

say()
say("5. Protection thresholds (hardware H / firmware F)")
PACK72, PACK60 = pack_limits(v(CELLS_SERIES)), pack_limits(v(CELLS_SERIES_60V))
assert PACK72["bus_undervoltage_fw_V"] == round(T1["v_pack_cutoff"], 1), "rerun phase 1: pack changed"
prot = {
    "bus_overvoltage_hw_V": 96.0, **{k: PACK72[k] for k in (
        "bus_overvoltage_fw_V", "regen_taper_start_V", "regen_zero_V", "bus_undervoltage_fw_V", "undervoltage_derate_start_V")},
    "phase_oc_hw_A": OC_HW, "phase_limit_fw_A": PHASE_LIMIT_A, "batt_limit_fw_A": T1["i_batt_limit_A"],
    "fet_temp_derate_start_C": 85.0, "fet_temp_cut_C": 105.0,
    "motor_temp_derate_start_C": 125.0, "motor_temp_cut_C": 140.0,   # review 3: hard stop 150 C = hall IC limit
    "throttle_valid_V": [0.8, 4.2], "throttle_off_V": 1.0,
}
for k, v_ in prot.items():
    say(f"   {k:32s} {v_}")
say("   Bus capacitors and MOSFETs see at most 96 V before the hardware trip (MOSFET 150 V, caps 160/250 V).")

say()
say(f"6. 60 V pack ({PACK60['series']}S) on the same board")
PERF = json.load(open(os.path.join(OUT, "pack_performance.json")))
P60 = PERF["60V"]
assert P60["limits"] == PACK60, "rerun pack_performance.py: 60 V pack changed"
say("   Firmware limits: " + ", ".join(f"{k} {x}" for k, x in PACK60.items()))
V60 = PACK60["low_loaded_V"]
cr60 = P60["low"]["cruise60"]                      # includes the field-weakening current
CASES60 = [(nm, dict(op, i_A_peak=cr60["i_A_peak"], v_req_V=cr60["v_req_V"]) if dur == "continuous" else op, dur) for nm, op, dur in CASES]
T0_60 = T_AMB + losses(n, CASES60[0][1], V60)["p_total"] * RTH_CASE_AMB
hw60 = {"cases": {}}
for nm, op, dur in CASES60:
    L = losses(n, op, V60, stall=("stall" in nm))
    L72 = results[(n, nm)]
    secs = {"continuous": math.inf, "18.3 min": 1098, "60 s": 60, "1 s": 1}[dur]
    rise = 1 - math.exp(-secs / (RTH_CASE_AMB * C_CASE))
    T_case = T0_60 + (T_AMB + L["p_total"] * RTH_CASE_AMB - T0_60) * rise
    zf = 1.0 if dur != "1 s" else (1 - math.exp(-1.0 / TAU_FET))
    T_j = T_case + L["p_fet"] * (RTH_FET_TO_CASE * zf + FET["Rth_jc"])
    hw60["cases"][nm] = {"p_total_W": round(L["p_total"], 1), "Tj": round(T_j, 1), "ripple_A": round(cap_ripple(op, V60), 1)}
    say(f"   {nm:34s} loss {L['p_total']:4.0f} W (72 V: {L72['p_total']:4.0f})  Tj {T_j:5.1f} C (72 V: {L72['T_j']:5.1f})"
        + (f"  capacitor ripple {cap_ripple(op, V60):5.1f} A rms (72 V: {rip[nm]:5.1f})" if nm in rip else ""))
    assert T_j <= 135.0, "60 V pack: FET too hot"
rip60 = hw60["cases"]["Peak torque"]["ripple_A"]
say(f"   Capacitor bank at peak torque: {cap_cap/rip60:.2f}x derated rating, {FILM_N*FILM_A/rip60:.2f}x listed rating (60 s)")
# LM5169 EN/UVLO divider 1 M / 36 k; thresholds rising 1.45/1.5/1.55 V, falling 1.35/1.4/1.44 V [S datasheet SNVSBS7B]
UV_DIV = (1e6 + 36e3) / 36e3
hw60["reg_start_V"], hw60["reg_stop_V"] = round(1.55 * UV_DIV + 1.0, 1), round(1.44 * UV_DIV + 1.0, 1)   # worst case + 1 V diode and 10 ohm
say(f"   15 V regulator: starts by {hw60['reg_start_V']} V and runs down to {hw60['reg_stop_V']} V (worst case, at the KSI pin); "
    f"margin {PACK60['bus_undervoltage_fw_V'] - hw60['reg_start_V']:.0f} V below the {PACK60['bus_undervoltage_fw_V']} V cutoff")
assert PACK60["bus_undervoltage_fw_V"] > hw60["reg_start_V"] + 5
t_on = 15.0 / PACK60["bus_undervoltage_fw_V"] / 300e3
hw60["fb_ripple_mV"] = round((PACK60["bus_undervoltage_fw_V"] - 15.0) * t_on / (475e3 * 3.3e-9) * 1e3, 1)
say(f"   Regulator feedback ripple at that voltage {hw60['fb_ripple_mV']} mV (datasheet example needs 12 mV or more at minimum input)")
say("   Gate drive stays at 15 V: the driver runs from the regulated rail (UCC27712 turn-off 9.3 V max [S]), not from the pack")
LSB = 3.3 / 4096 * (200e3 + 6.04e3) / 6.04e3
hw60["vbus_lsb_V"] = round(LSB, 4)
say(f"   Voltage reading: {LSB*1e3:.0f} mV per count, 1 % tolerance = {0.01*PACK60['full_V']:.1f} V at full charge; "
    f"derate band {PACK60['undervoltage_derate_start_V'] - PACK60['bus_undervoltage_fw_V']:.1f} V = "
    f"{(PACK60['undervoltage_derate_start_V'] - PACK60['bus_undervoltage_fw_V'])/LSB:.0f} counts")
say(f"   Connect inrush energy {0.5*C_bus*PACK60['full_V']**2:.1f} J (72 V: {0.5*C_bus*PACK72['full_V']**2:.1f} J): easier for the anti-spark connector")
say(f"   Main fuse and 10 mm2 cable: same {T1['i_batt_limit_A']} A limit; cruise {cr60['i_batt_A']:.0f} A (72 V: "
    f"{PERF['72V']['low']['cruise60']['i_batt_A']:.0f} A)")
say(f"   Hardware overvoltage trip stays {prot['bus_overvoltage_hw_V']:.0f} V. It protects the board, NOT a 60 V pack "
    f"({prot['bus_overvoltage_hw_V']/PACK60['series']:.1f} V per cell): the pack relies on the firmware limits and its BMS")

out = {"fets_per_switch": n, "fet": FET, "driver": DRV, "f_sw_Hz": F_SW, "dead_time_s": DEAD_T,
       "R_shunt_ohm": R_SHUNT, "opamp_gain": OPAMP_GAIN, "I_full_scale_A": I_full, "cap_ripple_A": rip,
       "cap_bank": {"film": [FILM_N, "100uF 450V PP C4AQGBW6100P3MK"], "elco": [0, "none"]}, "protection": prot,
       "packs": {"72V": PACK72, "60V": PACK60}, "check_60V": hw60,
       "eta_ctrl_cruise": eta_ctrl_cruise,
       "temps": {f"{k[0]}_{k[1]}": {"Tj": round(v["T_j"], 1), "Tcase": round(v["T_case"], 1)} for k, v in results.items()}}
json.dump(out, open(os.path.join(OUT, "phase5_controller.json"), "w"), indent=2)
open(os.path.join(OUT, "phase5_report.txt"), "w").write("\n".join(lines) + "\n")
