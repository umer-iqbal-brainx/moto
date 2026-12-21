"""Phase 2: analytical electromagnetic design of the outer-rotor hub motor.

Method: classical analytical sizing (magnetic circuit, winding factor by star of slots,
Steinmetz iron loss, permeance-based inductance) plus a constrained grid search.
It is NOT a field (FEA) solution. FEA must confirm torque, back-EMF, cogging and
saturation before tooling (see docs/phase2-motor-em.md).

Inputs : calc/out/phase1_targets.json
Outputs: calc/out/phase2_design.json, calc/out/phase2_report.txt
Run    : .venv/bin/python calc/phase2_motor_em.py
"""
import itertools
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
T1 = json.load(open(os.path.join(OUT, "phase1_targets.json")))
MU0 = 4e-7 * math.pi
lines = []


def say(s=""):
    print(s)
    lines.append(s)


# ------------------------------------------------------------------ materials
# Magnet N42SH sintered NdFeB. GB/T 13560 grade minimums: Br >= 1.29 T, Hcj >= 1592 kA/m (20 kOe).
MAGS = {}
MAG = {"grade": "N42SH", "Br20": 1.29, "Hcj20_kA_m": 1592, "aBr": -0.0012, "aHcj": -0.0055,
       "mu_r": 1.05, "rho": 7500,
       "label": "[S] grade minimums; [A] temperature coefficients typical for SH grade", "cost_rel": 1.00}
MAGS["N42SH"] = MAG
# N38UH: GB/T 13560 minimums Br >= 1.22 T, Hcj >= 1990 kA/m (25 kOe)
MAGS["N38UH"] = {"grade": "N38UH", "Br20": 1.22, "Hcj20_kA_m": 1990, "aBr": -0.0012, "aHcj": -0.0050,
                 "mu_r": 1.05, "rho": 7500,
                 "label": "[S] grade minimums; [A] temperature coefficients typical for UH grade", "cost_rel": 1.25}
# Lamination 35W300, 0.35 mm non-oriented (GB/T 2521: P1.5/50 <= 3.00 W/kg).
# Steinmetz fit to typical data 2.5 W/kg @1.5 T/50 Hz and 17 W/kg @1.0 T/400 Hz.
STEEL = {"grade": "35W300", "t_mm": 0.35, "kh": 0.01933, "ke": 5.79e-5, "rho": 7650,
         "stack_factor": 0.96, "build_factor": 1.6,
         "label": "[S] grade limit; [A] typical loss fit; [A] build factor 1.6 for punching and rotating flux"}
CU = {"rho20": 1.724e-8, "alpha": 0.00393, "density": 8890}
ROTOR_RING_BMAX = 1.6   # [A] 10# / Q235 low-carbon steel ring
K_LEAK = 0.954          # [C] calibrated to FEA: flux linkage 35.15 vs 33.88 mWb analytical at 0.92 (calc/fea/fea_motor.py)
SIGMA_HARM = 0.6        # [A] harmonic leakage of a 9/8-family tooth-coil winding, relative to Lm
STRAND_D = 0.75e-3      # [A] bare strand diameter, grade 2 enamel, class H (200 C)

FIXED = {
    "slots": 36, "poles": 32,
    "g_mm": 0.70,         # [A] air gap; rotor bore machined after casting, runout <= 0.10 mm TIR (market hubs 0.5 mm)
    "alpha_mag": 0.83,    # [A] magnet arc / pole pitch
    "bo_mm": 3.5,         # [A] slot opening, sized for needle-winding nozzle with a strand bundle
    "h0_mm": 1.0, "h1_mm": 1.5,
    "By_target": 1.40,
    "liner_mm": 0.25,     # [A] Nomex 410 / DMD slot liner
    "fill_max": 0.40,     # [A] bare copper / net slot area, realistic for needle winding of strand bundles
    "slot_bottom_min_mm": 3.0,
    "T_wind_C": 120.0, "T_mag_C": 80.0,
    "stator_id_min_mm": 140.0,  # [A] room for aluminum stator spider, axle and cable channel
}
SEARCH = {
    "Ds_mm": range(226, 247, 2),
    "L_mm": range(36, 49, 2),
    "hm_mm": [3.0, 3.5, 4.0, 4.5, 5.0, 5.5],
    "Bt_target": [1.60, 1.70],      # open circuit at 20 C
    "hs_mm": range(12, 31, 1),
    "paths": [1, 2, 4],
    "grade": ["N42SH", "N38UH"],
}
MAX_STACK_MM = 46     # [A] keeps hub width modest until swingarm is measured (OI-01)
DEMAG_MARGIN = 0.85   # [A] field must stay below 85 % of the knee field
MAX_STRANDS = 10      # [A] strand bundle that a needle winder can lay neatly


def winding_layout(Q, P):
    p = P // 2
    phases = []
    for i in range(Q):
        ang = (p * i * 360.0 / Q) % 360.0
        sector = int(((ang + 30.0) % 360.0) // 60.0)
        phases.append(["+A", "-B", "+C", "-A", "+B", "-C"][sector])
    re = im = 0.0
    n = 0
    for i, ph in enumerate(phases):
        if ph[1] == "A":
            s = 1 if ph[0] == "+" else -1
            a = math.radians(p * i * 360.0 / Q)
            re += s * math.cos(a)
            im += s * math.sin(a)
            n += 1
    kw = math.hypot(re, im) / n * math.sin(math.pi * p / Q)
    counts = {ph: sum(1 for x in phases if x[1] == ph) for ph in "ABC"}
    return kw, phases, len(set(counts.values())) == 1


Q, P = FIXED["slots"], FIXED["poles"]
p = P // 2
KW, PHASES, _ = winding_layout(Q, P)
r_roll = T1["rolling_radius_m"]
rpm60 = T1["rpm_at_top_speed"]
m2 = T1["gross_two_up_kg"]
KE_T = T1["ke_phase_peak_V_per_rad_s"]
V_PH_LOW = 0.95 * T1["v_pack_low_loaded"] / math.sqrt(3)


def mag_temp(Tm, mag=None):
    mag = mag or MAG
    return (mag["Br20"] * (1 + mag["aBr"] * (Tm - 20)),
            mag["Hcj20_kA_m"] * (1 + mag["aHcj"] * (Tm - 20)))


def build(Ds_mm, L_mm, hm_mm, Bt_target, hs_mm, a, grade="N42SH"):
    mag = MAGS[grade]
    """Return a design dict, or None if a hard constraint fails."""
    f = FIXED
    Ds, L, g, hm = Ds_mm / 1e3, L_mm / 1e3, f["g_mm"] / 1e3, hm_mm / 1e3
    hs, h0, h1, bo = hs_mm / 1e3, f["h0_mm"] / 1e3, f["h1_mm"] / 1e3, f["bo_mm"] / 1e3
    kfe = STEEL["stack_factor"]
    Dg = Ds + g
    tau_p = math.pi * Dg / P
    tau_s = math.pi * Ds / Q
    ge0 = g + hm / mag["mu_r"]
    gam = (bo / ge0) ** 2 / (5 + bo / ge0)
    kc = tau_s / (tau_s - gam * ge0)

    def gap(Tm):
        Br, _ = mag_temp(Tm, mag)
        Bg = K_LEAK * Br * hm / (hm + mag["mu_r"] * g * kc)
        return Bg, 4 / math.pi * Bg * math.sin(f["alpha_mag"] * math.pi / 2)

    Bg20, B1_20 = gap(20)
    Bg80, B1_80 = gap(f["T_mag_C"])
    phi = Bg20 * f["alpha_mag"] * tau_p * L
    wt = Bg20 * tau_s / (Bt_target * kfe)
    hy = phi / (2 * f["By_target"] * L * kfe)
    r_tip = Ds / 2 - h0 - h1
    b_top = 2 * math.pi * r_tip / Q - wt
    b_bot = 2 * math.pi * (r_tip - hs) / Q - wt
    if b_bot < f["slot_bottom_min_mm"] / 1e3:
        return None
    Dsi = 2 * (r_tip - hs - hy)
    if Dsi < f["stator_id_min_mm"] / 1e3:
        return None
    # winding
    cpp = Q // 3
    if cpp % a:
        return None
    cps = cpp // a
    N_exact = KE_T / (KW * B1_80 * Dg * L)
    Nc = max(1, round(N_exact / cps))
    N = Nc * cps
    Ke80 = N * KW * B1_80 * Dg * L
    if not (0.95 * KE_T <= Ke80 <= 1.03 * KE_T):
        return None
    liner = f["liner_mm"] / 1e3
    A_raw = math.pi * (r_tip ** 2 - (r_tip - hs) ** 2) / Q - wt * hs
    perim = 2 * hs + b_top + b_bot
    A_net = A_raw - liner * perim - 2.0e-6
    a_str = math.pi * STRAND_D ** 2 / 4
    n_str = math.floor(f["fill_max"] * A_net / (2 * Nc * a_str))
    if n_str < 1 or n_str > MAX_STRANDS:
        return None
    A_c = n_str * a_str
    fill = 2 * Nc * A_c / A_net
    w_coil = (b_top + b_bot) / 4
    ins = 0.002
    MLT = 2 * (L + 2 * ins) + 2 * (wt + 2 * liner) + math.pi * w_coil
    overhang = w_coil + ins

    def R(T):
        return CU["rho20"] * (1 + CU["alpha"] * (T - 20)) * Nc * cps * MLT / A_c / a

    ge = g * kc + hm / mag["mu_r"]
    Lm = 3 * MU0 * Dg * L * (KW * N) ** 2 / (math.pi * p ** 2 * ge)
    lam_slot = hs / (3 * (b_top + b_bot) / 2) + h0 / bo + 2 * h1 / (bo + b_top)
    L_slot = cpp * 2 * MU0 * L * Nc ** 2 * lam_slot / a ** 2 * 0.5
    Ls = (Lm * (1 + SIGMA_HARM) + L_slot) * 1.1
    m_teeth = (Q * wt * (hs + h1) + Q * (tau_s - bo) * h0) * L * kfe * STEEL["rho"]
    m_yoke = math.pi * ((Dsi / 2 + hy) ** 2 - (Dsi / 2) ** 2) * L * kfe * STEEL["rho"]
    m_mag = P * f["alpha_mag"] * tau_p * hm * L * mag["rho"]
    m_cu = Q * Nc * MLT * A_c * CU["density"]
    Dmo = Ds + 2 * g + 2 * hm
    hry = phi / (2 * ROTOR_RING_BMAX * L)
    m_ring = math.pi * ((Dmo / 2 + hry) ** 2 - (Dmo / 2) ** 2) * L * 7850
    d = dict(mag=mag, Ds=Ds, L=L, g=g, hm=hm, hs=hs, h0=h0, h1=h1, bo=bo, a=a, Bt_target=Bt_target,
             Dg=Dg, tau_p=tau_p, tau_s=tau_s, kc=kc, ge=ge, Bg20=Bg20, Bg80=Bg80, B1_80=B1_80,
             phi=phi, wt=wt, hy=hy, b_top=b_top, b_bot=b_bot, Dsi=Dsi, Dmo=Dmo, hry=hry,
             cps=cps, Nc=Nc, N=N, N_exact=N_exact, Ke80=Ke80, n_str=n_str, A_c=A_c, A_net=A_net,
             fill=fill, MLT=MLT, overhang=overhang, R=R, Lm=Lm, L_slot=L_slot, Ls=Ls,
             m_teeth=m_teeth, m_yoke=m_yoke, m_mag=m_mag, m_cu=m_cu, m_ring=m_ring, gap=gap)
    d["m_active"] = m_teeth + m_yoke + m_mag + m_cu + m_ring
    return d


def iron_loss(d, rpm, Tm):
    f = p * rpm / 60
    s = d["gap"](Tm)[0] / d["Bg20"]
    Bt = d["Bt_target"] * s
    By = FIXED["By_target"] * s
    w = lambda B: STEEL["kh"] * f * B ** 2 + STEEL["ke"] * f ** 2 * B ** 2
    return STEEL["build_factor"] * (w(Bt) * d["m_teeth"] + w(By) * d["m_yoke"])


def op_point(d, name, torque, rpm, Tw=120.0, Tm=80.0, vph=V_PH_LOW):
    ke = d["Ke80"] * d["gap"](Tm)[1] / d["B1_80"]
    kt = 1.5 * ke
    iq = torque / kt
    wm = rpm * 2 * math.pi / 60
    we = p * wm
    R = d["R"](Tw)
    Ls = d["Ls"]

    def volts(id_):
        vq = R * iq + wm * ke + we * Ls * id_
        vd = R * id_ - we * Ls * iq
        return math.hypot(vq, vd)

    id_ = 0.0
    if volts(0.0) > vph:
        lo, hi = -400.0, 0.0
        for _ in range(80):
            mid = (lo + hi) / 2
            if volts(mid) > vph:
                hi = mid
            else:
                lo = mid
        id_ = lo
    i = math.hypot(iq, id_)
    p_cu = 1.5 * R * i ** 2
    p_fe = iron_loss(d, rpm, Tm)
    k = rpm / 562.0
    p_rot = 15.0 * k ** 2 * (i / 50) ** 2 + 3.0 * k ** 2   # [A] magnet and ring eddy loss
    p_mech = 8.0 * k + 4.0 * k ** 2                         # [A] bearings, seals, windage
    p_out = torque * wm
    loss = p_cu + p_fe + p_rot + p_mech
    B_arm = MU0 * d["Nc"] * (i / d["a"]) / (2 * d["ge"]) * d["tau_s"] / (d["wt"] * STEEL["stack_factor"])
    Bt = math.hypot(d["Bt_target"] * d["gap"](Tm)[0] / d["Bg20"], B_arm)
    return dict(name=name, torque_Nm=torque, rpm=rpm, iq_A=iq, id_A=id_, i_A_peak=i, v_req_V=volts(id_),
                v_avail_V=vph, p_out_W=p_out, p_cu_W=p_cu, p_fe_W=p_fe, p_rotor_W=p_rot, p_mech_W=p_mech,
                p_loss_W=loss, eta=p_out / (p_out + loss) if p_out > 0 else 0.0, Bt_T=Bt)


def demag_cases(d):
    """(name, temperature C, Id A, |H| kA/m, knee kA/m, ok) for the two worst cases."""
    ke = d["Ke80"]
    lam = ke / p
    isc = lam / d["Ls"]
    i_pk = T1["peak_torque_Nm"] / (1.5 * ke)
    res = []
    for nm, Tm, Id in (("Peak phase current on -d axis", 150.0, i_pk),
                       ("Three-phase short transient 2 x lam/L", 120.0, 2 * isc)):
        mg = d["mag"]
        Br, Hcj = mag_temp(Tm, mg)
        pc = d["hm"] / (mg["mu_r"] * d["g"] * d["kc"])
        H_oc = Br / (MU0 * mg["mu_r"]) / (1 + pc)
        H_arm = d["Nc"] * (Id / d["a"]) / (2 * (d["hm"] / mg["mu_r"] + d["g"] * d["kc"])) / mg["mu_r"]
        H = (H_oc + H_arm) / 1e3
        knee = 0.90 * Hcj   # [A] knee at 90 % of Hcj
        res.append((nm, Tm, Id, H, knee, H < DEMAG_MARGIN * knee))
    return res


F10 = m2 * 9.81 * (0.015 * math.cos(math.atan(0.10)) + math.sin(math.atan(0.10))) + 0.5 * 1.2 * 0.65 * (30 / 3.6) ** 2
T_CR = T1["cruise_torque_two_up_Nm"]
T_GR = F10 * r_roll

# ------------------------------------------------------------------ 1. slot/pole comparison
say("PHASE 2 MOTOR ELECTROMAGNETIC DESIGN (analytical; [C] unless labelled)")
say("=" * 76)
say("1. Slot/pole comparison (double-layer tooth coils)")
say("   Q/2p   kw1    LCM  Ct  force-mode  f_e@60km/h  coils  verdict")
for Qc, Pc in [(27, 30), (36, 32), (36, 40), (36, 42), (48, 44), (54, 48)]:
    kw, _, bal = winding_layout(Qc, Pc)
    lcm = Qc * Pc // math.gcd(Qc, Pc)
    mode = math.gcd(Qc, Pc)
    note = []
    if kw < 0.94: note.append("lower kw")
    if mode < 4: note.append("low force mode (noise)")
    if Qc > 40: note.append("more coils to wind")
    if not bal: note.append("UNBALANCED")
    say(f"   {Qc:2d}/{Pc:2d}  {kw:.3f}  {lcm:4d}  {Qc*Pc//lcm:2d}  {mode:6d}      {Pc/2*rpm60/60:6.0f} Hz  {Qc:4d}   "
        f"{', '.join(note) if note else 'good'}")
say("   Selected 36/32: highest kw in the 36-coil group, force mode 4, cogging factor 4,")
say("   36 coils (practical for in-house winding), lowest iron frequency of the good options.")

# ------------------------------------------------------------------ 2. grid search
cands = []
for Ds_mm, L_mm, hm_mm, Bt, hs_mm, a, grade in itertools.product(*SEARCH.values()):
    if L_mm > MAX_STACK_MM:
        continue
    d = build(Ds_mm, L_mm, hm_mm, Bt, hs_mm, a, grade)
    if d is None:
        continue
    cr = op_point(d, "cruise", T_CR, rpm60)
    if cr["id_A"] < -1e-6:      # cruise must not need field weakening at low SoC
        continue
    gr = op_point(d, "grade", T_GR, rpm60 * 0.5)
    pk = op_point(d, "peak", T1["peak_torque_Nm"], 205)
    if pk["Bt_T"] > 1.95:
        continue
    if not all(c[5] for c in demag_cases(d)):
        continue
    score = (cr["p_loss_W"] + 0.25 * gr["p_loss_W"] + 4.0 * d["m_active"] + 1.5 * (Ds_mm - 226)
             + 40.0 * d["m_mag"] * d["mag"]["cost_rel"])
    cands.append((score, Ds_mm, L_mm, hm_mm, Bt, hs_mm, a, cr, gr, d))
cands.sort(key=lambda c: c[0])
say()
say(f"2. Constrained grid search: {len(cands)} feasible designs. Top 8 (score = cruise loss + 0.25 grade loss")
say("   + 4 W per kg active mass + 1.5 W per mm diameter above 226 + 40 W per kg magnet x relative cost):")
say("   grade  Ds  L  hm  Bt   hs  a  Nc  str  fill  R120mOhm  cruise loss  grade loss  active kg  score")
for c in cands[:8]:
    sc, Ds_mm, L_mm, hm_mm, Bt, hs_mm, a, cr, gr, d = c
    say(f"   {d['mag']['grade']}  {Ds_mm} {L_mm} {hm_mm:.1f} {Bt:.2f} {hs_mm:2d} {a}  {d['Nc']:2d}  {d['n_str']:2d}  {d['fill']:.2f}  "
        f"{d['R'](120)*1000:6.1f}    {cr['p_loss_W']:6.0f} W    {gr['p_loss_W']:6.0f} W   {d['m_active']:6.2f}   {sc:6.0f}")
if not cands:
    raise SystemExit("No feasible design. Relax constraints.")

sc, Ds_mm, L_mm, hm_mm, Bt, hs_mm, a, _, _, D = cands[0]

# ------------------------------------------------------------------ 3. selected design
say()
say("3. Selected design: main dimensions")
say(f"   Stator OD {D['Ds']*1e3:.1f} mm, ID {D['Dsi']*1e3:.1f} mm, stack {D['L']*1e3:.0f} mm, 35W300 0.35 mm")
say(f"   Air gap {D['g']*1e3:.2f} mm, magnets {D['mag']['grade']} {D['hm']*1e3:.1f} mm thick x {FIXED['alpha_mag']*D['tau_p']*1e3:.2f} mm wide x {D['L']*1e3:.0f} mm long, {P} pcs")
say(f"   Rotor ring inner diameter {D['Dmo']*1e3:.2f} mm, magnetic thickness needed {D['hry']*1e3:.2f} mm")
say(f"   Tooth width {D['wt']*1e3:.2f} mm, slot depth {D['hs']*1e3:.1f} mm, slot opening {D['bo']*1e3:.1f} mm, "
    f"stator yoke {D['hy']*1e3:.2f} mm")
say(f"   Slot width at tip {D['b_top']*1e3:.2f} mm, at bottom {D['b_bot']*1e3:.2f} mm, net area {D['A_net']*1e6:.0f} mm2")
say(f"   Air-gap flux density {D['Bg20']:.3f} T at 20 C, {D['Bg80']:.3f} T at 80 C; Carter {D['kc']:.3f}")

say()
say("4. Winding")
say(f"   kw1 {KW:.4f}; 12 coils per phase, {D['a']} parallel path(s), {D['cps']} coils in series per path")
say(f"   Turns per coil {D['Nc']} (exact need {D['N_exact']/D['cps']:.2f}); series turns per phase {D['N']}")
say(f"   Conductor per turn: {D['n_str']} strands x {STRAND_D*1e3:.2f} mm bare, {D['A_c']*1e6:.2f} mm2; copper fill {D['fill']:.3f}")
say(f"   Mean turn {D['MLT']*1e3:.1f} mm, end-turn overhang {D['overhang']*1e3:.1f} mm per side")
say(f"   Phase resistance {D['R'](20)*1e3:.1f} mOhm at 20 C, {D['R'](120)*1e3:.1f} mOhm at 120 C (line-line = 2x)")
say("   Coil phase by tooth (tooth 1..36; '-' = wound in reverse):")
for k in range(0, Q, 12):
    say("     " + " ".join(f"{i+1:2d}:{PHASES[i]}" for i in range(k, k + 12)))
say("   Pattern: four identical 9-tooth sectors, each A(-+-) C(-+-) B(-+-). Electrical sequence of the")
say("   physical layout is A-C-B; connect terminals so the controller sees A-B-C for forward rotation.")

Ke80 = D["Ke80"]
Ke20 = Ke80 * D["gap"](20)[1] / D["B1_80"]
Ke120 = Ke80 * D["gap"](120)[1] / D["B1_80"]
lam = Ke80 / p
Isc = lam / D["Ls"]
say()
say("5. Motor constants")
say(f"   Ke {Ke80:.4f} V/(rad/s) phase peak at 80 C (target {KE_T:.4f}); {Ke20:.4f} at 20 C; {Ke120:.4f} at 120 C")
say(f"   Ke line-line {Ke80*math.sqrt(3)*1000*2*math.pi/60:.1f} V peak per 1000 rpm ({Ke80*math.sqrt(1.5)*1000*2*math.pi/60:.1f} V rms)")
say(f"   Kt {1.5*Ke80:.4f} Nm/A phase peak ({1.5*Ke80*math.sqrt(2):.4f} Nm/A rms)")
say(f"   PM flux linkage {lam*1e3:.2f} mWb; pole pairs {p}")
say(f"   Inductance Ld = Lq: magnetizing {D['Lm']*1e6:.0f} uH, slot {D['L_slot']*1e6:.0f} uH, total {D['Ls']*1e6:.0f} uH (+-30 %)")
say(f"   Characteristic current lam/L {Isc:.0f} A peak")

ops = [
    op_point(D, "Nameplate 1500 W at 60 km/h", 1500 / (rpm60 * 2 * math.pi / 60), rpm60),
    op_point(D, "Cruise 60 km/h two up (2.5 kW)", T_CR, rpm60),
    op_point(D, "Cruise 60 km/h, cold motor", T_CR, rpm60, Tw=40, Tm=30),
    op_point(D, "Cruise 50 km/h two up", (m2 * 9.81 * 0.015 + 0.5 * 1.2 * 0.65 * (50 / 3.6) ** 2) * r_roll, rpm60 * 50 / 60),
    op_point(D, "10 % grade 30 km/h two up", T_GR, rpm60 * 0.5),
    op_point(D, "Peak torque at corner speed", T1["peak_torque_Nm"], T1["peak_output_W"] / T1["peak_torque_Nm"] * 60 / (2 * math.pi)),
    op_point(D, "Peak torque at standstill", T1["peak_torque_Nm"], 5),
    op_point(D, "Top speed cap, full pack, cold", 30 * r_roll if False else (m2 * 9.81 * 0.015 + 0.5 * 1.2 * 0.65 * (60 / 3.6) ** 2) * r_roll,
             rpm60, Tw=40, Tm=30, vph=0.95 * T1["v_pack_full"] / math.sqrt(3)),
]
say()
say("6. Operating points (winding 120 C, magnets 80 C unless stated)")
say("   point                             T Nm   rpm   Iq A   Id A  Vreq/Vavail  Pcu W  Pfe W  Prot W  Pmech W  eff %  Bt T")
for o in ops:
    say(f"   {o['name']:32s} {o['torque_Nm']:5.1f} {o['rpm']:5.0f} {o['iq_A']:6.1f} {o['id_A']:6.1f} "
        f"{o['v_req_V']:5.1f}/{o['v_avail_V']:4.1f}  {o['p_cu_W']:5.0f} {o['p_fe_W']:6.0f} {o['p_rotor_W']:6.0f} "
        f"{o['p_mech_W']:7.0f}  {o['eta']*100:5.1f}  {o['Bt_T']:4.2f}")

# ------------------------------------------------------------------ demag
say()
say("7. Demagnetization check (current fully on the negative d-axis)")
demag = demag_cases(D)
demag_ok = all(c[5] for c in demag)
for nm, Tm, Id, H, knee, ok in demag:
    say(f"   {nm:40s} magnet {Tm:.0f} C, Id {Id:4.0f} A -> |H| {H:4.0f} kA/m vs knee {knee:4.0f} kA/m: {'OK' if ok else 'FAIL'} (limit {DEMAG_MARGIN*knee:4.0f})")
say("   Rotor temperature must stay below 120 C in service (checked in Phase 3).")

# ------------------------------------------------------------------ summary
hall = [i for i in range(Q) if round((p * i * 360 / Q) % 360, 6) in (0.0, 120.0, 240.0)][:3]
say()
say("8. Masses and other data")
say(f"   Magnets {D['m_mag']:.2f} kg, teeth {D['m_teeth']:.2f} kg, stator yoke {D['m_yoke']:.2f} kg, "
    f"copper {D['m_cu']:.2f} kg, rotor ring (magnetic part) {D['m_ring']:.2f} kg, active total {D['m_active']:.2f} kg")
say(f"   Cogging fundamental period {360/(Q*P//math.gcd(Q,P)):.2f} deg mechanical (288 cycles per revolution)")
say(f"   Hall sensors in slot openings after teeth {[h+1 for h in hall]}: 0/120/240 deg electrical")
flags = []
if ops[1]["id_A"] < 0: flags.append("cruise needs field weakening")
if not demag_ok: flags.append("demag margin")
say(f"   Flags: {flags if flags else 'none'}")

out = {
    "date": "2026-11-15", "method": "analytical + grid search; FEA verification required",
    "fixed": FIXED, "magnet": D["mag"], "steel": STEEL, "strand_d_mm": STRAND_D * 1e3,
    "slots": Q, "poles": P, "pole_pairs": p, "kw1": KW, "phase_by_tooth": PHASES,
    "geometry_mm": {
        "stator_od": D["Ds"] * 1e3, "stator_id": D["Dsi"] * 1e3, "stack": D["L"] * 1e3, "air_gap": D["g"] * 1e3,
        "magnet_thickness": D["hm"] * 1e3, "magnet_width": FIXED["alpha_mag"] * D["tau_p"] * 1e3,
        "magnet_length": D["L"] * 1e3, "magnet_inner_d": (D["Ds"] + 2 * D["g"]) * 1e3,
        "rotor_ring_id": D["Dmo"] * 1e3, "rotor_ring_magnetic_min": D["hry"] * 1e3,
        "tooth_width": D["wt"] * 1e3, "slot_depth": D["hs"] * 1e3, "slot_opening": D["bo"] * 1e3,
        "tip_h0": D["h0"] * 1e3, "tip_h1": D["h1"] * 1e3, "stator_yoke": D["hy"] * 1e3,
        "end_overhang": D["overhang"] * 1e3, "slot_top_width": D["b_top"] * 1e3, "slot_bottom_width": D["b_bot"] * 1e3,
    },
    "winding": {"paths": D["a"], "coils_in_series_per_path": D["cps"], "turns_per_coil": D["Nc"],
                "series_turns_per_phase": D["N"], "strands": D["n_str"], "strand_d_mm": STRAND_D * 1e3,
                "cond_area_mm2": D["A_c"] * 1e6, "fill": D["fill"], "MLT_mm": D["MLT"] * 1e3,
                "R20_mOhm": D["R"](20) * 1e3, "R120_mOhm": D["R"](120) * 1e3, "copper_kg": D["m_cu"]},
    "constants": {"Ke_80C": Ke80, "Ke_20C": Ke20, "Ke_120C": Ke120, "Kt_Nm_per_A_peak": 1.5 * Ke80,
                  "flux_linkage_Wb": lam, "Ls_uH": D["Ls"] * 1e6, "I_char_A": Isc},
    "masses_kg": {"magnets": D["m_mag"], "teeth": D["m_teeth"], "stator_yoke": D["m_yoke"],
                  "copper": D["m_cu"], "rotor_ring_magnetic": D["m_ring"], "active": D["m_active"]},
    "hall_after_teeth": [h + 1 for h in hall],
    "operating_points": ops, "demag": demag, "flags": flags,
}
json.dump(out, open(os.path.join(OUT, "phase2_design.json"), "w"), indent=2, default=str)
open(os.path.join(OUT, "phase2_report.txt"), "w").write("\n".join(lines) + "\n")
