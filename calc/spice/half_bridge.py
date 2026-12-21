"""ngspice transient check of one inverter leg at the worst switching point.

Circuit: 88 V bus (full pack + margin) with 20 nH lead inductance, 10 uF film + 3 x 1 uF MLCC per leg,
power-loop stray inductance (PCB) L_LOOP, 4 + 4 paralleled MOSFETs (VDMOS model fitted to
IPB048N15N5 datasheet values), UCC27712-like driver (source/sink resistance, 15 V),
3.3 ohm gate resistor per FET, 500 ns dead time, 216 A phase current (inductive, constant over the event).

Checks: Vds overshoot on both switches, shoot-through current, gate undershoot/overshoot, switching times.
Run: .venv/bin/python calc/spice/half_bridge.py
"""
import json
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")
D5 = json.load(open(os.path.join(OUT, "phase5_controller.json")))
N = D5["fets_per_switch"]
I_PH = 216.0
VBUS = 88.0
L_LOOP = 12e-9          # [A] commutation loop inductance with MLCCs at the leg (layout rule: < 15 nH)
DT = float(os.environ.get("DT_NS", "1000")) * 1e-9
# UCC27712 output: 1.8 A source / 2.8 A sink at 15 V -> equivalent 8.3 ohm / 5.4 ohm (review 2: was 3 / 3)
R_DRV_SRC, R_DRV_SNK = 8.3, 5.4
RG_OFF = 1.0            # per-FET turn-off resistor in series with a BAT54 Schottky
CGS_EXT = float(os.environ.get("CGS_NF", "10")) * 1e-9   # external gate-source capacitor per FET (Miller divider)
RG_ON = 4.7

# VDMOS fitted to IPB048N15N5: Vth ~3.8 V, Rds(on) 4.8 mOhm @25 C (hot x1.85), Ciss ~6 nF, Crss ~20 pF, Qg ~80 nC,
# Qrr ~83-166 nC, BV 150 V  [S datasheet values; fit is approximate, A]
# Subcircuit fitted to IPB048N15N5 datasheet [S]: Rds(on) 4.8 mOhm max at 25 C -> x1.85 hot = 8.9 mOhm,
# Vth ~3.8 V, Qg 80 nC, Qgd 16 nC (avg Cgd = 16 nC / 75 V = 213 pF), Ciss ~6 nF, Qrr 83-166 nC, BV 150 V.
MODEL = """.subckt FET d g s
Rg g gi 1.0
Mint di gi si si NCH W=1 L=1
.model NCH NMOS(LEVEL=1 VTO=3.8 KP=33 LAMBDA=0.001)
Rd d di 6.0m
Rs si s 1.0m
Cgs gi si 5.8n
Cgd gi di 213p
Cds di si 600p
Dbody s d DB
.model DB D(IS=1e-11 N=1.05 RS=2m TT=60n CJO=1.5n VJ=0.8 M=0.5 BV=160)
.ends FET"""


def netlist():
    L = [f"* half bridge, {N} parallel FETs per switch", MODEL]
    L.append(f"Vbat bat 0 {VBUS}")
    L.append("Lbat bat bus 20n")
    L.append("Rbat bus busb 5m")
    L.append("Cfilm busb 0 10u")                         # film cap (ESL lumped in loop)
    L.append("Lel busb el1 15n")
    L.append("Rel el1 el2 15m")
    L.append("Cel el2 0 660u")                           # this leg's share of 6 x 330 uF bulk (1/3) """)
    L.append(f"Lloop busb vp {L_LOOP}")
    L.append("Cmlcc vp 0 3u")
    # gate drive timing: HS on 0.5us..5.5us, LS on 6.0us..10.0us (dead time DT)
    L.append(f"Vhs_cmd hcmd 0 PULSE(0 1 0.5u 5n 5n {5.0e-6} 20u)")
    L.append(f"Vls_cmd lcmd 0 PULSE(0 1 {5.5e-6 + DT} 5n 5n {4.0e-6} 20u)")
    # driver: behavioural 15 V source with asymmetric output resistance (1.8 A src / 2.8 A sink)
    L.append("Bho ho_i sw V = 15*V(hcmd)")
    L.append(f"Rho ho_i ho {R_DRV_SNK}")   # sink value both ways: conservative for dead time (real turn-on is slower)
    L.append("Blo lo_i 0 V = 15*V(lcmd)")
    L.append(f"Rlo lo_i lo {R_DRV_SNK}")
    L.append(".model DS D(IS=2e-7 N=1.0 RS=0.5 CJO=10p)")   # BAT54 class Schottky
    for k in range(N):
        # turn-on through RG_ON; turn-off through Schottky + RG_OFF (stiff hold-off against Miller turn-on)
        L.append(f"Rgh{k} ho gh{k} {RG_ON}")
        L.append(f"Dgh{k} gh{k} gho{k} DS")
        L.append(f"Rgho{k} gho{k} ho {RG_OFF}")
        L.append(f"Dgl{k} gl{k} glo{k} DS")
        L.append(f"Rglo{k} glo{k} lo {RG_OFF}")
        L.append(f"Lsh{k} sw_s{k} sw 1n")
        L.append(f"Xh{k} vp gh{k} sw_s{k} FET")
        L.append(f"Cgsh{k} gh{k} sw_s{k} {CGS_EXT}")
        L.append(f"Rgl{k} lo gl{k} {RG_ON}")
        L.append(f"Lsl{k} ls_s{k} 0 1n")
        L.append(f"Xl{k} sw gl{k} ls_s{k} FET")
        L.append(f"Cgsl{k} gl{k} ls_s{k} {CGS_EXT}")
    # phase current: constant 216 A flowing OUT of the leg into the motor
    L.append(f"Iload sw 0 {I_PH}")
    # small real parasitics that also keep the solver well-conditioned
    L.append("Csw sw 0 200p")
    L.append("Rdamp_ho ho_i sw 10k")
    L.append("Chs ho sw 100p")
    L.append("Cls lo 0 100p")
    L.append(".options method=gear reltol=2e-3 abstol=1e-5 vntol=1e-4 itl4=500 gmin=1e-10 rshunt=1e9")
    L.append(".tran 0.2n 12u 0 0.5n")
    L.append(".control")
    L.append("run")
    L.append("set wr_singlescale")
    vecs = ("v(vp) v(sw) v(xh0.gi) v(xh0.si) v(xl0.gi) v(xl0.si) i(Lloop) "
            + " ".join(f"i(Lsh{k}) i(Lsl{k})" for k in range(N)))
    L.append(f"wrdata {os.path.join(HERE, 'hb_out.txt')} {vecs}")
    L.append(".endc")
    L.append(".end")
    return "\n".join(L)


def main():
    cir = os.path.join(HERE, "half_bridge.cir")
    open(cir, "w").write(netlist())
    r = subprocess.run(["ngspice", "-b", cir], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not os.path.exists(os.path.join(HERE, "hb_out.txt")):
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit("ngspice failed")
    d = np.loadtxt(os.path.join(HERE, "hb_out.txt"))
    t = d[:, 0]
    vp, sw = d[:, 1], d[:, 2]
    vgs_h = d[:, 3] - d[:, 4]
    vgs_l = d[:, 5] - d[:, 6]
    ih = d[:, 8:8 + 2 * N:2].sum(axis=1)
    vds_hs, vds_ls = vp - sw, sw
    hs_off = (t > 5.5e-6 + 100e-9) & (t < 5.5e-6 + DT)          # dead time after HS off
    hs_on_edge = (t > 0.45e-6) & (t < 0.9e-6)                    # HS turn-on: LS must stay off
    res = {
        "Vds_hs_peak_V": float(vds_hs.max()), "Vds_ls_peak_V": float(vds_ls.max()),
        "bus_peak_V": float(vp.max()), "bus_min_V": float(vp.min()),
        "Vgs_hs_die_max_V": float(vgs_h.max()), "Vgs_hs_die_min_V": float(vgs_h.min()),
        "Vgs_ls_die_max_V": float(vgs_l.max()), "Vgs_ls_die_min_V": float(vgs_l.min()),
        "Vgs_ls_during_hs_turn_on_max_V": float(vgs_l[hs_on_edge].max()),
        "hs_peak_current_turn_on_A": float(ih[hs_on_edge].max()),
        "diode_recovery_A": float(ih[hs_on_edge].max() - I_PH),
    }
    k3 = np.argmin(abs(t - 3e-6))
    shares = d[k3, 8:8 + 2 * N:2]
    res["hs_share_min_max_A"] = [float(shares.min()), float(shares.max())]
    m = (t > 0.4e-6) & (t < 1.5e-6)
    tt, ss = t[m], sw[m]
    res["hs_turnon_rise_ns"] = float((tt[np.argmax(ss > 0.9 * VBUS)] - tt[np.argmax(ss > 0.1 * VBUS)]) * 1e9)
    m = (t > 5.4e-6) & (t < 6.4e-6)
    tt, ss = t[m], sw[m]
    res["hs_turnoff_fall_ns"] = float((tt[np.argmax(ss < 0.1 * VBUS)] - tt[np.argmax(ss < 0.9 * VBUS)]) * 1e9)
    # dead-time margin at the hard HS turn-off: HS die gate below 2.5 V (well under Vth min) before LS gate rises above 2.5 V
    m = t > 5.5e-6
    t_hs_off = t[m][np.argmax(vgs_h[m] < 2.5)]
    t_ls_on = t[m][np.argmax(vgs_l[m] > 2.5)]
    res["deadtime_margin_ns"] = float((t_ls_on - t_hs_off) * 1e9)
    res["hs_gate_below_2V5_after_cmd_ns"] = float((t_hs_off - 5.5e-6) * 1e9)
    print(f"Half-bridge transient ({N}+{N} FETs, 216 A, 88 V, loop 12 nH, dead time {DT*1e9:.0f} ns, driver {R_DRV_SRC}/{R_DRV_SNK} ohm, Rg_on {RG_ON} ohm, Rg_off {RG_OFF} ohm + Schottky):")
    for k, v in res.items():
        print(f"  {k:24s} {v}")
    ok = (res["Vds_hs_peak_V"] < 120 and res["Vds_ls_peak_V"] < 120 and
          -8 < res["Vgs_hs_die_min_V"] and res["Vgs_hs_die_max_V"] < 18 and
          -8 < res["Vgs_ls_die_min_V"] and res["Vgs_ls_die_max_V"] < 18 and
          res["Vgs_ls_during_hs_turn_on_max_V"] < 2.5 and res["deadtime_margin_ns"] > 150)
    print(f"  RESULT: {'PASS' if ok else 'FAIL'} (Vds < 120 V = 80 % of 150 V; Vgs die within -8..18 V "
          f"(rating +-20 V); off FET gate < 2.5 V during the opposite switch's edge (Vth 3.8 V): no false turn-on; dead-time margin > 150 ns)")
    res["pass"] = ok
    json.dump(res, open(os.path.join(OUT, "spice_half_bridge.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
