"""Shared design inputs for all calculation scripts.

Every value carries a label:
  [S] sourced (see docs/phase0-research.md), [A] assumed, [M] waiting for measurement,
  [D] user decision, [C] calculated elsewhere.
Change values here only, then rerun the scripts in order (phase1 -> phase2 -> ...).
"""

G = 9.81  # m/s2

# ---------------- Vehicle mass budget (kg) ----------------
MASS = {
    "cd70_dry": (82.0, "[S] Atlas Honda official page"),
    "remove_engine_with_carb": (-24.0, "[A] typical 70 cc engine assembly, replace with F2"),
    "remove_exhaust": (-3.5, "[A] replace with F3"),
    "remove_chain_sprockets_cover": (-2.0, "[A] replace with F3"),
    "remove_stock_rear_wheel_with_tire": (-7.0, "[A] replace with F4"),
    "remove_lead_acid_battery": (-1.0, "[A]"),
    "add_motor_wheel_with_tire": (20.6, "[C] Phase 4 CAD: motor wheel + 3.00-17 tire and tube (updated after 244 mm stator)"),
    "add_battery_with_enclosure": (25.0, "[A] 24S LFP 30 Ah about 22 kg plus 3 kg box"),
    "add_controller": (2.5, "[A]"),
    "add_dcdc_harness_display": (1.5, "[A]"),
    "add_brackets_torque_arms": (3.0, "[A]"),
}

RIDER_SOLO = (75.0, "[A] one rider with light luggage")
RIDERS_TWO_UP = (180.0, "[D] user: rider plus passenger, 150 to 180 kg, upper value used")

ROT_INERTIA_FACTOR = (1.04, "[A] equivalent mass factor for wheel and rotor inertia")

# Static rear-axle share of each mass (fraction carried by the rear tire)
REAR_SHARE = {
    "bike": (0.50, "[A] battery mid-frame, motor at rear axle"),
    "rider": (0.65, "[A] rider seated over the swingarm pivot area"),
    "passenger": (0.92, "[A] passenger seated close to the rear axle"),
}
WHEELBASE_M = (1.206, "[S] secondary source")

# ---------------- Road load ----------------
CRR = (0.015, "[A] bias-ply moto tire on asphalt")
CRR_ROUGH = (0.020, "[A] sensitivity case for rough city roads")
CDA_SOLO = (0.55, "[A] upright commuter plus one rider, m2")
CDA_TWO_UP = (0.65, "[A] upright commuter plus two riders, m2")
RHO_AIR = (1.20, "[A] conservative; Lahore at 45 C is about 1.11 kg/m3")

# ---------------- Tire candidates ----------------
# load index -> kg (ISO 4223 / ETRTO load index table)
LOAD_INDEX_KG = {38: 132, 41: 145, 43: 155, 46: 170, 47: 175, 48: 180, 49: 185, 50: 190, 51: 195, 52: 200, 54: 212}

TIRES = {
    # name: (section width mm, aspect ratio, rim diameter inch, typical load index, label)
    "2.50-17 4PR (stock)": (63.5, 1.00, 17, 38, "[A] typical LI, verify on sidewall (C3)"),
    "2.75-17 6PR": (69.9, 1.00, 17, 47, "[A] typical LI, verify with tire maker"),
    "3.00-17 6PR": (76.2, 1.00, 17, 50, "[A] typical LI, verify with tire maker"),
    "3.00-17 8PR": (76.2, 1.00, 17, 52, "[A] typical LI for 8PR, verify local availability"),
    "90/90-17 tubeless reinforced": (90.0, 0.90, 17, 49, "[A] typical LI, verify with tire maker"),
}
TIRE_LOAD_MARGIN = (0.05, "[A] minimum reserve over static rear load (passenger position, luggage, potholes)")
ROLLING_RADIUS_FACTOR = (0.97, "[A] loaded rolling radius / unloaded radius, bias moto tire")

# ---------------- Performance requirements ----------------
V_TOP_KMH = (60.0, "[D] user")
GRADE_HOLD = (0.15, "[A] hold and creep on a 15 percent ramp, two riders")
GRADE_START = (0.15, "[A] start on a 15 percent ramp (Pakistani flyovers, hill roads), two riders, with ACCEL_ON_GRADE")
ACCEL_ON_GRADE = (0.4, "[A] m/s2; with GRADE_START gives about 175 Nm, in line with 2-3 kW market hubs (160-198 Nm)")
PEAK_OUTPUT_W = (3000.0, "[D] user: about 3000 W peak, taken as motor shaft output")
RATED_NAMEPLATE_W = (1500.0, "[D] user: nameplate")

# ---------------- Battery ----------------
CELLS_SERIES = (24, "[D] 24S LiFePO4")
V_CELL_NOM = (3.2, "[S] LFP nominal")
V_CELL_FULL = (3.65, "[S] LFP charge voltage")
V_CELL_LOW_LOADED = (3.0, "[A] cell voltage under load near 15 percent SoC")
V_CELL_CUTOFF = (2.8, "[A] controller low-voltage cutoff per cell")
# Per-cell controller limits. At 24S they give the Rev B values 70.0 / 86.0 / 89.5 / 92.0 V.
V_CELL_UV_DERATE = (2.917, "[A] undervoltage derate starts")
V_CELL_REGEN_TAPER = (3.583, "[A] regen starts to fade")
V_CELL_REGEN_ZERO = (3.729, "[A] regen fully off (0.08 V above the charge voltage)")
V_CELL_OV = (3.833, "[A] firmware overvoltage stop")
# Second supported pack, chosen by a saved controller setting. "60 V" LFP is sold mostly as 20S with a 73 V charger;
# 19S (60.8 V nominal) also exists. For another count change this one number, then rerun pack_performance.py,
# phase5_controller.py and gen_params.py.
CELLS_SERIES_60V = (20, "[A] 60 V pack = 20S LiFePO4 (64 V nominal, 73 V full)")
PACK_AH = (30.0, "[D] 30 to 32 Ah, lower value used")
PACK_USABLE = (0.90, "[A] usable fraction of rated capacity")
PACK_R_OHM = (0.075, "[A] pack plus BMS plus wiring resistance")

# ---------------- Drive efficiencies (Phase 2 replaces with maps) ----------------
ETA_MOTOR_CRUISE = (0.88, "[A] Phase 2 target at the cruise point")
ETA_MOTOR_PEAK = (0.80, "[A] at peak torque")
ETA_CTRL = (0.97, "[A]")
AUX_LOAD_W = (35.0, "[A] lights, horn, display, DC-DC losses")

# ---------------- Controller limits ----------------
PHASE_LIMIT_A = (225.0, "[D] firmware phase current limit, A peak (review: FEA saturation)")

# ---------------- Controller voltage use ----------------
SVPWM_MOD_MAX = (0.95, "[A] usable fraction of Vdc/sqrt(3)")


def v(x):
    """Return the numeric value of a (value, label) tuple."""
    return x[0] if isinstance(x, tuple) else x


def pack_limits(n):
    """Pack voltages and the five controller limits for n LiFePO4 cells in series, from the cell voltages."""
    return {
        "series": n,
        "nominal_V": round(n * v(V_CELL_NOM), 1), "full_V": round(n * v(V_CELL_FULL), 1),
        "low_loaded_V": round(n * v(V_CELL_LOW_LOADED), 1),
        "bus_undervoltage_fw_V": round(n * v(V_CELL_CUTOFF), 1),
        "undervoltage_derate_start_V": round(n * v(V_CELL_UV_DERATE), 1),
        "regen_taper_start_V": round(n * v(V_CELL_REGEN_TAPER), 1),
        "regen_zero_V": round(n * v(V_CELL_REGEN_ZERO), 1),
        "bus_overvoltage_fw_V": round(n * v(V_CELL_OV), 1),
    }
