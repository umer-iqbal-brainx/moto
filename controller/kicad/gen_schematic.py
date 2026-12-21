"""Generate the controller schematic (KiCad 8+ format), symbol library, project file and BOM.

The circuit is described below as components with pin -> net maps. Connectivity in the
schematic uses net labels placed exactly on pin ends, so it is ERC-checkable with
`kicad-cli sch erc`. Values come from calc/out/phase5_controller.json where relevant.

Run: .venv/bin/python controller/kicad/gen_schematic.py
"""
import csv
import json
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PROJ = "cd70_ctrl"
D5 = json.load(open(os.path.join(ROOT, "calc", "out", "phase5_controller.json")))
U = lambda: str(uuid.uuid4())
ROOT_UUID = U()

# ====================================================================== symbols
# pin: (number, name, type, side)   side L or R
SYM = {}


def sym(name, ref, pins, w=10.16, desc=""):
    SYM[name] = {"ref": ref, "pins": pins, "w": w, "desc": desc}


P, PI, PO, BI, IN, OUT, OC = "passive", "power_in", "power_out", "bidirectional", "input", "output", "open_collector"
sym("R", "R", [("1", "1", P, "L"), ("2", "2", P, "R")], 5.08)
sym("C", "C", [("1", "1", P, "L"), ("2", "2", P, "R")], 5.08)
sym("CP", "C", [("1", "+", P, "L"), ("2", "-", P, "R")], 5.08)
sym("L", "L", [("1", "1", P, "L"), ("2", "2", P, "R")], 5.08)
sym("FB", "FB", [("1", "1", P, "L"), ("2", "2", P, "R")], 5.08)
sym("D", "D", [("2", "A", P, "L"), ("1", "K", P, "R")], 5.08)
sym("TVS", "D", [("2", "A", P, "L"), ("1", "K", P, "R")], 5.08)
sym("BAT54S", "D", [("1", "A1", P, "L"), ("2", "K2", P, "L"), ("3", "K1A2", P, "R")], 7.62)
sym("NMOS", "Q", [("1", "G", IN, "L"), ("2", "D", P, "R"), ("3", "S", P, "R")], 7.62)
sym("NPN", "Q", [("1", "B", IN, "L"), ("3", "C", P, "R"), ("2", "E", P, "R")], 7.62)
sym("SHUNT4", "R", [("1", "I+", P, "L"), ("2", "S+", P, "L"), ("4", "I-", P, "R"), ("3", "S-", P, "R")], 7.62)  # pad order of 4026 Kelvin footprints
sym("PTC", "F", [("1", "1", P, "L"), ("2", "2", P, "R")], 5.08)
sym("XTAL4", "Y", [("1", "1", P, "L"), ("3", "3", P, "R"), ("2", "GND", P, "L"), ("4", "GND2", P, "R")], 7.62)
sym("LUG", "J", [("1", "1", P, "L")], 5.08)
sym("PWR_FLAG", "#FLG", [("1", "pwr", PO, "L")], 5.08)
sym("UCC27712", "U", [("1", "LI", IN, "L"), ("2", "HI", IN, "L"), ("3", "VDD", PI, "L"), ("4", "COM", PI, "L"),
                      ("8", "HB", P, "R"), ("7", "HO", OUT, "R"), ("6", "HS", P, "R"), ("5", "LO", OUT, "R")], 12.7,
    "620 V half-bridge gate driver (pinout verified: TI SLUSCE9)")
sym("LM5169", "U", [("2", "VIN", PI, "L"), ("3", "EN/UVLO", IN, "L"), ("4", "RT", P, "L"), ("1", "GND", PI, "L"),
                    ("7", "BST", P, "R"), ("8", "SW", OUT, "R"), ("5", "FB", IN, "R"), ("6", "PGOOD", OC, "R"),
                    ("9", "EP", P, "R")], 15.24,
    "120 V sync buck, pinout verified (TI SNVSBS7), VFB 1.2 V")
sym("TPS560430", "U", [("5", "VIN", PI, "L"), ("4", "EN", IN, "L"), ("2", "GND", PI, "L"),
                       ("1", "CB", P, "R"), ("6", "SW", OUT, "R"), ("3", "FB", IN, "R")], 12.7,
    "36 V 600 mA buck (pinout verified: TI SLVSE22)")
sym("TLV75533", "U", [("1", "IN", PI, "L"), ("3", "EN", IN, "L"), ("2", "GND", PI, "L"), ("5", "OUT", PO, "R"),
                      ("4", "NC", P, "R")], 12.7, "3.3 V 500 mA LDO")
sym("LM339", "U", [("5", "1+", IN, "L"), ("4", "1-", IN, "L"), ("7", "2+", IN, "L"), ("6", "2-", IN, "L"),
                   ("9", "3+", IN, "L"), ("8", "3-", IN, "L"), ("11", "4+", IN, "L"), ("10", "4-", IN, "L"),
                   ("3", "VCC", PI, "R"), ("12", "GND", PI, "R"), ("2", "OUT1", OC, "R"), ("1", "OUT2", OC, "R"),
                   ("14", "OUT3", OC, "R"), ("13", "OUT4", OC, "R")], 12.7, "Quad comparator")
sym("TCAN1042V", "U", [("1", "TXD", IN, "L"), ("4", "RXD", OUT, "L"), ("8", "STB", IN, "L"), ("2", "GND", PI, "L"),
                       ("3", "VCC", PI, "R"), ("5", "VIO", PI, "R"), ("7", "CANH", BI, "R"), ("6", "CANL", BI, "R")],
    12.7, "CAN FD transceiver with VIO")
MCU_PINS = [
    ("1", "VBAT", PI), ("2", "PC13", BI), ("3", "PC14", BI), ("4", "PC15", BI), ("5", "PF0-OSC_IN", BI),
    ("6", "PF1-OSC_OUT", BI), ("7", "PG10-NRST", IN), ("8", "PA0", BI), ("9", "PA1", BI), ("10", "PA2", BI),
    ("11", "PA3", BI), ("12", "PA4", BI), ("13", "PA5", BI), ("14", "PA6", BI), ("15", "PA7", BI), ("16", "PB0", BI),
    ("17", "PB1", BI), ("18", "PB2", BI), ("19", "VSSA", PI), ("20", "VREF+", PI), ("21", "VDDA", PI),
    ("22", "PB10", BI), ("23", "VSS", PI), ("24", "VDD", PI), ("25", "PB11", BI), ("26", "PB12", BI),
    ("27", "PB13", BI), ("28", "PB14", BI), ("29", "PB15", BI), ("30", "PA8", BI), ("31", "PA9", BI),
    ("32", "PA10", BI), ("33", "PA11", BI), ("34", "PA12", BI), ("35", "VSS", PI), ("36", "VDD", PI),
    ("37", "PA13", BI), ("38", "PA14", BI), ("39", "PA15", BI), ("40", "PB3", BI), ("41", "PB4", BI),
    ("42", "PB5", BI), ("43", "PB6", BI), ("44", "PB7", BI), ("45", "PB8-BOOT0", BI), ("46", "PB9", BI),
    ("47", "VSS", PI), ("48", "VDD", PI)]
sym("STM32G431CBT6", "U", [(n, nm, t, "L" if int(n) <= 24 else "R") for n, nm, t in MCU_PINS], 25.4,
    "Cortex-M4F 170 MHz, LQFP48. Pin numbers to be cross-checked with KiCad MCU_ST_STM32G4 library")


def conn_sym(n):
    name = f"CONN_{n:02d}"
    if name not in SYM:
        sym(name, "J", [(str(i), str(i), P, "L") for i in range(1, n + 1)], 5.08)
    return name


# ====================================================================== footprints (KiCad standard libraries)
FP = {
    "R0603": "Resistor_SMD:R_0603_1608Metric", "R0805": "Resistor_SMD:R_0805_2012Metric",
    "R1206": "Resistor_SMD:R_1206_3216Metric", "C0603": "Capacitor_SMD:C_0603_1608Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric", "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "C1210": "Capacitor_SMD:C_1210_3225Metric", "C1812": "Capacitor_SMD:C_1812_4532Metric", "D2PAK": "Package_TO_SOT_SMD:TO-263-2",
    "SOIC8": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "SOIC14": "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    "SO8EP": "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm", "SOT23-6": "Package_TO_SOT_SMD:SOT-23-6",
    "SOT23-5": "Package_TO_SOT_SMD:SOT-23-5", "SOT23": "Package_TO_SOT_SMD:SOT-23",
    "LQFP48": "Package_QFP:LQFP-48_7x7mm_P0.5mm", "SMA": "Diode_SMD:D_SMA", "SOD123": "Diode_SMD:D_SOD-123", "SMB": "Diode_SMD:D_SMB",
    "XTAL3225": "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "L_6x6": "Inductor_SMD:L_Bourns-SRN6028",
    "L_4x4": "Inductor_SMD:L_Bourns-SRN4018", "FB0603": "Inductor_SMD:L_0603_1608Metric",
    "PTC1206": "Fuse:Fuse_1206_3216Metric", "ELCO8": "Capacitor_SMD:CP_Elec_8x10", "ELCO18": "Capacitor_THT:CP_Radial_D18.0mm_P7.50mm",
    "FILM27": "Capacitor_THT:C_Rect_L31.5mm_W20.0mm_P27.50mm_MKS4",
    "FILM575": "cd70_ctrl:C_Film_L57.5_W30_P52.5x20.3_4pin",
    "SHUNT4026": "Resistor_SMD:R_Shunt_Isabellenhuette_BVR4026",  # 4026 Kelvin land pattern; verify vs Bourns CSS4J drawing
    "LUG_M6": "MountingHole:MountingHole_6.4mm_M6_Pad_Via",
    "MAIN16": "Connector_Molex:Molex_Mini-Fit_Jr_5566-16A_2x08_P4.20mm_Vertical",
    "HALL6": "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical",
    "CFG4": "Connector_JST:JST_GH_SM04B-GHS-TB_1x04-1MP_P1.25mm_Horizontal",
    "CAN3": "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical",
    "SWD5": "Connector_PinHeader_1.27mm:PinHeader_1x05_P1.27mm_Vertical",
    "NONE": "",
}

# ====================================================================== circuit
COMPS = []


def add(ref, sym_name, value, fp, nets, mpn="", note="", block="misc"):
    COMPS.append(dict(ref=ref, sym=sym_name, value=value, fp=FP[fp], nets=nets, mpn=mpn, note=note, block=block))


cnt = {}
FIXED_REFS = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "U10", "Y1"}


def nref(prefix):
    """Next free reference for a prefix, never reusing a fixed or already-issued reference."""
    while True:
        cnt[prefix] = cnt.get(prefix, 0) + 1
        r = f"{prefix}{cnt[prefix]}"
        if r not in FIXED_REFS and all(c["ref"] != r for c in COMPS):
            return r


def R(a, b, val, fp="R0603", mpn="", block="misc", note=""):
    add(nref("R"), "R", val, fp, {"1": a, "2": b}, mpn, note, block)


def Cc(a, b, val, fp="C0603", mpn="", block="misc", note=""):
    add(nref("C"), "C", val, fp, {"1": a, "2": b}, mpn, note, block)


# ---------------- power input and bus
add("J1", "LUG", "B+ (M6)", "LUG_M6", {"1": "VBAT"}, "", "Battery + via 80 A fuse and anti-spark connector", "bus")
add("J2", "LUG", "B- (M6)", "LUG_M6", {"1": "GND"}, "", "Battery -", "bus")
# review 3: film-only DC link. With electrolytics in parallel they took 86-96 % of the ripple (low ESR vs film reactance)
for i in range(6):
    add(nref("C"), "C", "100uF 450V film", "FILM575", {"1": "VBAT", "2": "GND"}, "KEMET C4AQGBW6100P3MK",
        "DC link PP film, 27.4 A rms (distributor data, confirm conditions), 57.5x30x45 mm, 125 C [S, verify footprint]", "bus")
R("VBAT", "BLEED", "100k", "R1206", block="bus", note="bleeder")
R("BLEED", "GND", "100k", "R1206", block="bus", note="bleeder, 0.2 W at 88 V across two")
R("VBAT", "VB_MID", "100k 0.1%", "R1206", block="sense")
R("VB_MID", "VB_SENSE", "100k 0.1%", "R1206", block="sense")
R("VB_SENSE", "GND", "6.04k 0.1%", "R0603", block="sense")
Cc("VB_SENSE", "GND", "10nF", block="sense")
add("#FLG1", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "VBAT"}, block="bus")
add("#FLG2", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "GND"}, block="bus")

# ---------------- three half bridges
NF = D5["fets_per_switch"]
for X in "UVW":
    blk = f"leg_{X}"
    add(nref("U"), "UCC27712", "UCC27712DR", "SOIC8",
        {"1": f"LI_{X}", "2": f"HI_{X}", "3": "V15", "4": "GND", "5": f"LO_{X}", "6": f"PH_{X}", "7": f"HO_{X}", "8": f"HB_{X}"},
        "TI UCC27712DR", "", blk)
    R(f"PWM_{X}H", f"HI_{X}", "22R", block=blk); R(f"HI_{X}", "GND", "10k", block=blk, note="keeps FET off in MCU reset")
    R(f"PWM_{X}L", f"LI_{X}", "22R", block=blk); R(f"LI_{X}", "GND", "10k", block=blk, note="keeps FET off in MCU reset")
    Cc("V15", "GND", "1uF 25V", "C0805", block=blk); Cc("V15", "GND", "100nF", block=blk)
    R("V15", f"BA_{X}", "2.2R", "R0805", block=blk, note="bootstrap inrush")
    add(nref("D"), "D", "ES1D", "SMA", {"2": f"BA_{X}", "1": f"HB_{X}"}, "Vishay ES1D-E3/61T", "200 V fast bootstrap diode", blk)
    Cc(f"HB_{X}", f"PH_{X}", "10uF 25V X7R", "C0805", block=blk); Cc(f"HB_{X}", f"PH_{X}", "10uF 25V X7R", "C0805", block=blk)
    for k in range(1, NF + 1):
        # gate network per FET (SPICE-checked, calc/spice/half_bridge.py): 4.7 ohm on, 1 ohm + Schottky off, 10 nF G-S
        for side, drv, src, drain in (("H", f"HO_{X}", f"PH_{X}", "VBAT"), ("L", f"LO_{X}", f"SH_{X}", f"PH_{X}")):
            g = f"G{side}_{X}{k}"
            add(nref("Q"), "NMOS", "IPB048N15N5", "D2PAK", {"1": g, "2": drain, "3": src},
                "Infineon IPB048N15N5ATMA1", f"150 V 4.8 mOhm, {'high' if side == 'H' else 'low'} side", blk)
            R(drv, g, "4.7R", "R0805", block=blk, note="turn-on")
            R(drv, f"GO{side}_{X}{k}", "1R", "R0603", block=blk, note="turn-off path")
            add(nref("D"), "D", "MBR0540", "SOD123", {"2": g, "1": f"GO{side}_{X}{k}"}, "onsemi MBR0540T1G",
                "turn-off Schottky (anode at gate)", blk)
            Cc(g, src, "10nF 50V X7R", "C0603", block=blk, note="Miller divider")
    R(f"GH_{X}1", f"PH_{X}", "10k", block=blk); R(f"GL_{X}1", f"SH_{X}", "10k", block=blk)
    for k in range(3):
        Cc("VBAT", "GND", "1uF 250V X7R", "C1812", mpn="PSA FS43X105K251EGG (LCSC C381468); alt Murata GRM55DR72E105KW01L (2220)", block=blk, note="HF loop cap at leg")
    # two 0.5 mOhm 4-terminal shunts in parallel (0.25 mOhm, 2 x 10 W); Kelvin pickups averaged through 10 ohm
    for n in (1, 2):
        add(nref("R"), "SHUNT4", "0.5mR 10W", "SHUNT4026", {"1": f"SH_{X}", "4": "GND", "2": f"KS{n}_{X}", "3": f"KSN{n}_{X}"},
            "Bourns CSS4J-4026R-L500F", "4-terminal, Kelvin routed, paralleled", blk)
        R(f"KS{n}_{X}", f"KS_{X}", "10R 0.1%", block=blk, note="Kelvin averaging")
        R(f"KSN{n}_{X}", f"KSN_{X}", "10R 0.1%", block=blk, note="Kelvin averaging")
    R(f"KSN_{X}", "GND", "0R", block=blk, note="Kelvin return joins signal ground at the shunts only")
    R(f"KS_{X}", f"AIN_{X}", "1k 0.1%", block=blk)
    R(f"AIN_{X}", "V3V3A", "31.6k 0.1%", block=blk, note="offset 101 mV -> 1.65 V after PGA x16")
    Cc(f"AIN_{X}", "GND", "220pF C0G", block=blk, note="review 2: tau 0.21 us so the ADC settles in the short low-side window at high duty")
    add(nref("J"), "LUG", f"Phase {X} (M6)", "LUG_M6", {"1": f"PH_{X}"}, "", "Motor phase", blk)

# ---------------- auxiliary supplies
add("J3", conn_sym(16), "Main harness", "MAIN16", {
    "1": "KSI", "2": "GND", "3": "V5S", "4": "THR_IN", "5": "BRK_L", "6": "BRK_H", "7": "SPD_L", "8": "SPD_H",
    "9": "REV_IN", "10": "PARK_IN", "11": "CRUISE_IN", "12": "STAND_IN", "13": "THEFT_IN", "14": "SPD_OUT",
    "15": "DISP_LINE", "16": "GND"}, "Molex 5566-16A (prototype); sealed equivalent for production", "", "conn")
add(nref("D"), "D", "S1M", "SMA", {"2": "KSI", "1": "KSI_D"}, "Diodes Inc S1M-13-F", "reverse protection", "supply")
R("KSI_D", "VIN_REG", "10R", "R1206", block="supply")
add(nref("D"), "TVS", "SMBJ90A", "SMB", {"2": "GND", "1": "VIN_REG"}, "Littelfuse SMBJ90A",
    "breakdown 100-110.5 V; with the 10 ohm series resistor surge current stays low so VIN < 115 V", "supply")
Cc("VIN_REG", "GND", "1uF 250V", "C1812", mpn="PSA FS43X105K251EGG", block="supply"); Cc("VIN_REG", "GND", "1uF 250V", "C1812", mpn="PSA FS43X105K251EGG", block="supply")
add("#FLG3", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "VIN_REG"}, block="supply")
add(nref("U"), "LM5169", "LM5169FDDAR", "SO8EP", {"2": "VIN_REG", "3": "EN15", "4": "RT15", "1": "GND", "9": "GND",
                                                   "7": "BST15", "8": "SW15", "5": "FB15", "6": "PG15"},
    "TI LM5169FDDAR", "15 V gate-drive rail", "supply")
R("VIN_REG", "EN15", "1M", "R1206", block="supply"); R("EN15", "GND", "36k", block="supply", note="UVLO about 43 V")
R("RT15", "GND", "124k 1%", block="supply", note="about 300 kHz per LM5169 RT equation (review: 125k)")
Cc("BST15", "SW15", "2.2nF", block="supply")
add(nref("L"), "L", "100uH", "L_6x6", {"1": "SW15", "2": "V15"}, "Bourns SRN6028-101M (TO VERIFY Isat >= 0.5 A)",
    "ripple 0.41 A pk-pk at 87.6 V, peak 0.41 A < 0.71 A limit", "supply")
# ripple injection for constant on-time control with ceramic output caps (Type 3): SW - Rr - Cr - V15, Cac to FB
R("SW15", "RINJ15", "475k 1%", block="supply", note="ripple injection Rr")
Cc("RINJ15", "V15", "3.3nF", block="supply", note="ripple injection Cr")
Cc("RINJ15", "FB15", "100nF", block="supply", note="ripple injection Cac: about 25 mV at FB")
add(nref("C"), "CP", "100uF 25V", "ELCO8", {"1": "V15", "2": "GND"}, "Panasonic EEE-FK1E101P (verify)",
    "bulk for bootstrap charging at first PWM enable", "supply")
R("V15", "FB15", "113k 1%", block="supply"); R("FB15", "GND", "10k 1%", block="supply", note="14.76 V with VFB 1.2 V [S datasheet]")
R("PG15", "GND", "0R DNP", block="supply", note="PGOOD not used")
Cc("V15", "GND", "10uF 25V", "C1206", block="supply"); Cc("V15", "GND", "10uF 25V", "C1206", block="supply")
add("#FLG4", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "V15"}, block="supply")
add(nref("U"), "TPS560430", "TPS560430XDBVR", "SOT23-6", {"5": "V15", "4": "EN5", "2": "GND", "1": "CB5", "6": "SW5", "3": "FB5"},
    "TI TPS560430XDBVR", "5 V logic and sensor rail", "supply")
R("V15", "EN5", "100k", block="supply")
Cc("CB5", "SW5", "100nF", block="supply")
add(nref("L"), "L", "10uH", "L_4x4", {"1": "SW5", "2": "V5"}, "Bourns SRN4018-100M", "", "supply")
R("V5", "FB5", "100k 1%", block="supply"); R("FB5", "GND", "24.9k 1%", block="supply", note="5.02 V with VREF 1.000 V [S datasheet]")
Cc("V15", "GND", "4.7uF 25V", "C0805", block="supply")
Cc("V5", "GND", "22uF 10V", "C0805", block="supply"); Cc("V5", "GND", "22uF 10V", "C0805", block="supply")
add("#FLG5", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "V5"}, block="supply")
add(nref("U"), "TLV75533", "TLV75533PDBVR", "SOT23-5", {"1": "V5", "3": "V5", "2": "GND", "5": "V3V3", "4": "NC_LDO"},
    "TI TLV75533PDBVR", "", "supply")
Cc("V5", "GND", "1uF", block="supply"); Cc("V3V3", "GND", "1uF", block="supply")
add(nref("FB"), "FB", "600R@100MHz", "FB0603", {"1": "V3V3", "2": "V3V3A"}, "Murata BLM18KG601SN1D", "analog supply", "supply")
Cc("V3V3A", "GND", "1uF", block="supply"); Cc("V3V3A", "GND", "100nF", block="supply")
add("#FLG6", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "V3V3A"}, block="supply")
add(nref("F"), "PTC", "0.1A PTC", "PTC1206", {"1": "V5", "2": "V5S"}, "Bourns MF-NSMF010/30X-2 (alt TECHFUSE nSMD010, LCSC C70065)", "sensor supply protection", "supply")
Cc("V5S", "GND", "10uF 10V", "C0805", block="supply")
add("#FLG7", "PWR_FLAG", "PWR_FLAG", "NONE", {"1": "V5S"}, block="supply")

# ---------------- MCU
mcu_nets = {
    "1": "V3V3", "2": "IN_BRAKE", "3": "IN_CRUISE", "4": "IN_STAND", "5": "OSC_IN", "6": "OSC_OUT", "7": "NRST",
    "8": "VB_SENSE", "9": "AIN_U", "10": "IU_OUT", "11": "THR_ADC", "12": "NTC_FET", "13": "NTC_MOT_ADC",
    "14": "IV_OUT", "15": "AIN_V", "16": "AIN_W", "17": "IW_OUT", "18": "SPDSEL_ADC", "19": "GND", "20": "V3V3A",
    "21": "V3V3A", "22": "DISP_TX", "23": "GND", "24": "V3V3", "25": "IN_THEFT", "26": "BKIN_N", "27": "PWM_UL",
    "28": "PWM_VL", "29": "PWM_WL", "30": "PWM_UH", "31": "PWM_VH", "32": "PWM_WH", "33": "CAN_RX", "34": "CAN_TX",
    "35": "GND", "36": "V3V3", "37": "SWDIO", "38": "SWCLK", "39": "IN_PARK", "40": "CFG_TX", "41": "CFG_RX",
    "42": "HALL_A_IN", "43": "HALL_B_IN", "44": "HALL_C_IN", "45": "SPD_DRV", "46": "IN_REV", "47": "GND", "48": "V3V3"}
add("U10", "STM32G431CBT6", "STM32G431CBT6", "LQFP48", mcu_nets, "ST STM32G431CBT6", "", "mcu")
for _ in range(4):
    Cc("V3V3", "GND", "100nF", block="mcu")
Cc("V3V3", "GND", "4.7uF", "C0805", block="mcu")
Cc("NRST", "GND", "100nF", block="mcu")
add("Y1", "XTAL4", "8MHz", "XTAL3225", {"1": "OSC_IN", "3": "OSC_OUT", "2": "GND", "4": "GND"}, "Abracon ABM8-8.000MHZ-12-D2Y-T (alt TKD SX32Y008000BC1T001, LCSC C20617233)", "", "mcu")
Cc("OSC_IN", "GND", "12pF C0G", block="mcu"); Cc("OSC_OUT", "GND", "12pF C0G", block="mcu")
add("J4", conn_sym(5), "SWD", "SWD5", {"1": "V3V3", "2": "SWDIO", "3": "SWCLK", "4": "NRST", "5": "GND"}, "", "programming", "mcu")
R("SPD_DRV", "GND", "10k", block="mcu", note="PB8-BOOT0 low at reset")

# ---------------- hardware overcurrent / overvoltage comparators (CPU independent)
# comparators see a separately filtered copy (1 us) so the diode-recovery spike does not trip the break;
# the ADC path keeps the fast 0.21 us filter
for X in "UVW":
    R(f"I{X}_OUT", f"I{X}_CMP", "1k", block="ocp"); Cc(f"I{X}_CMP", "GND", "1nF C0G", block="ocp", note="comparator filter 1 us")
R("V3V3A", "VREF_HI", "2.05k 1%", block="ocp"); R("VREF_HI", "GND", "10k 1%", block="ocp", note="2.74 V = +280 A")
R("V3V3A", "VREF_LO", "10k 1%", block="ocp"); R("VREF_LO", "GND", "2.05k 1%", block="ocp", note="0.56 V = -281 A")
R("V3V3A", "VREF_OV", "5.1k 1%", block="ocp"); R("VREF_OV", "GND", "30.1k 1%", block="ocp", note="2.82 V = 96 V bus")
Cc("VREF_HI", "GND", "100nF", block="ocp"); Cc("VREF_LO", "GND", "100nF", block="ocp"); Cc("VREF_OV", "GND", "100nF", block="ocp")
add(nref("U"), "LM339", "LM339DR", "SOIC14", {"4": "IU_CMP", "5": "VREF_HI", "6": "VREF_LO", "7": "IU_CMP",
                                              "8": "IV_CMP", "9": "VREF_HI", "10": "VREF_LO", "11": "IV_CMP",
                                              "3": "V5", "12": "GND", "2": "BKIN_N", "1": "BKIN_N", "14": "BKIN_N", "13": "BKIN_N"},
    "TI LM339DR", "U+ / U- / V+ / V- window", "ocp")
add(nref("U"), "LM339", "LM339DR", "SOIC14", {"4": "IW_CMP", "5": "VREF_HI", "6": "VREF_LO", "7": "IW_CMP",
                                              "8": "VB_SENSE", "9": "VREF_OV", "10": "GND", "11": "VREF_HI",
                                              "3": "V5", "12": "GND", "2": "BKIN_N", "1": "BKIN_N", "14": "BKIN_N", "13": "BKIN_N"},
    "TI LM339DR", "W+ / W- / bus OV / spare (held off)", "ocp")
Cc("V5", "GND", "100nF", block="ocp"); Cc("V5", "GND", "100nF", block="ocp")
R("V3V3", "BKIN_N", "4.7k", block="ocp"); Cc("BKIN_N", "GND", "100pF", block="ocp")

# ---------------- rider inputs (switch to ground, 12 V tolerant)
for net_in, net_mcu in (("BRK_L", "IN_BRAKE"), ("CRUISE_IN", "IN_CRUISE"), ("STAND_IN", "IN_STAND"),
                        ("REV_IN", "IN_REV"), ("PARK_IN", "IN_PARK"), ("THEFT_IN", "IN_THEFT")):
    # pull-up on the HARNESS side so a closed switch gives 0 V at the pin (review fix: was 1.65 V)
    R("V3V3", net_in, "4.7k", block="inputs"); R(net_in, net_mcu, "10k", block="inputs")
    Cc(net_mcu, "GND", "100nF", block="inputs")
    add(nref("D"), "BAT54S", "BAT54S", "SOT23", {"1": "GND", "2": "V3V3", "3": net_mcu}, "Nexperia BAT54S,215", "clamp", "inputs")
# 12 V high-level brake signal pulls IN_BRAKE low through an NPN
R("BRK_H", "BRKH_B", "22k", block="inputs"); R("BRKH_B", "GND", "10k", block="inputs")
add(nref("Q"), "NPN", "MMBT3904", "SOT23", {"1": "BRKH_B", "3": "IN_BRAKE", "2": "GND"}, "Nexperia MMBT3904,215", "", "inputs")
# throttle
R("THR_IN", "THR_ADC", "10k 1%", block="inputs"); R("THR_ADC", "GND", "20k 1%", block="inputs")
Cc("THR_ADC", "GND", "100nF", block="inputs")
add(nref("D"), "BAT54S", "BAT54S", "SOT23", {"1": "GND", "2": "V3V3A", "3": "THR_ADC"}, "Nexperia BAT54S,215", "clamp", "inputs")
# speed selector ladder
R("V3V3A", "SPDSEL_ADC", "10k 1%", block="inputs")
R("SPD_L", "SPDSEL_ADC", "1k", block="inputs"); R("SPD_H", "SPDSEL_ADC", "10k", block="inputs")
Cc("SPDSEL_ADC", "GND", "100nF", block="inputs")
add(nref("D"), "BAT54S", "BAT54S", "SOT23", {"1": "GND", "2": "V3V3A", "3": "SPDSEL_ADC"}, "Nexperia BAT54S,215", "clamp", "inputs")

# ---------------- motor sensors
add("J5", conn_sym(6), "Motor sensors", "HALL6", {"1": "V5S", "2": "GND", "3": "HALL_A", "4": "HALL_B", "5": "HALL_C", "6": "NTC_MOT"},
    "JST B6B-XH-A (prototype); sealed 6-pin for production", "", "sensors")
for h in "ABC":
    R("V5", f"HALL_{h}", "4.7k", block="sensors"); R(f"HALL_{h}", f"HALL_{h}_IN", "1k", block="sensors")
    Cc(f"HALL_{h}_IN", "GND", "1nF", block="sensors")
R("V3V3A", "NTC_MOT", "10k 0.5%", block="sensors"); R("NTC_MOT", "NTC_MOT_ADC", "1k", block="sensors")
Cc("NTC_MOT_ADC", "GND", "100nF", block="sensors")
R("V3V3A", "NTC_FET", "10k 0.5%", block="sensors")
add(nref("R"), "R", "NTC 10k B3380", "R0603", {"1": "NTC_FET", "2": "GND"}, "Murata NCP18XH103F03RB", "place between low-side FETs", "sensors")
Cc("NTC_FET", "GND", "100nF", block="sensors")

# ---------------- display, speed output, config, CAN
R("DISP_TX", "DISP_LINE", "220R", block="comms"); R("V5", "DISP_LINE", "4.7k", block="comms")
R("SPD_DRV", "SPDQ_B", "4.7k", block="comms")
add(nref("Q"), "NPN", "MMBT3904", "SOT23", {"1": "SPDQ_B", "3": "SPD_OUT", "2": "GND"}, "Nexperia MMBT3904,215", "", "comms")
R("V5", "SPD_OUT", "4.7k", block="comms")
add("J6", conn_sym(4), "Config", "CFG4", {"1": "V3V3", "2": "CFG_TX_C", "3": "CFG_RX_C", "4": "GND"}, "JST SM04B-GHS-TB", "", "comms")
R("CFG_TX", "CFG_TX_C", "100R", block="comms"); R("CFG_RX_C", "CFG_RX", "100R", block="comms")
add(nref("U"), "TCAN1042V", "TCAN1042VDRQ1", "SOIC8", {"1": "CAN_TX", "4": "CAN_RX", "8": "GND", "2": "GND",
                                                      "3": "V5", "5": "V3V3", "7": "CANH", "6": "CANL"},
    "TI TCAN1042VDRQ1 (2 Mbps, enough for classic CAN; TCAN1042GVDRQ1 for CAN FD 5 Mbps)", "", "comms")
Cc("V5", "GND", "100nF", block="comms"); Cc("V3V3", "GND", "100nF", block="comms")
R("CANH", "CANL", "120R DNP", block="comms", note="fit at end of bus only")
add("J7", conn_sym(3), "CAN", "CAN3", {"1": "CANH", "2": "CANL", "3": "GND"}, "", "", "comms")

# ====================================================================== geometry helpers
PIN_LEN = 2.54


def sym_geom(name):
    s = SYM[name]
    left = [p for p in s["pins"] if p[3] == "L"]
    right = [p for p in s["pins"] if p[3] == "R"]
    rows = max(len(left), len(right), 1)
    h = rows * 2.54 + 2.54
    w = s["w"]
    pos = {}
    for i, p in enumerate(left):
        pos[p[0]] = (-w / 2 - PIN_LEN, h / 2 - 2.54 - i * 2.54, 0)
    for i, p in enumerate(right):
        pos[p[0]] = (w / 2 + PIN_LEN, h / 2 - 2.54 - i * 2.54, 180)
    return w, h, pos


def g(x):
    return round(x / 1.27) * 1.27


def fmt(x):
    return f"{x:.4f}".rstrip("0").rstrip(".")


def sym_lib_entry(name, prefix="cd70_ctrl:"):
    s = SYM[name]
    w, h, pos = sym_geom(name)
    out = [f'  (symbol "{prefix}{name}" {"(power) " if name == "PWR_FLAG" else ""}(pin_names (offset 0.508)) (exclude_from_sim no) (in_bom {"no" if name == "PWR_FLAG" else "yes"}) (on_board {"no" if name == "PWR_FLAG" else "yes"})',
           f'    (property "Reference" "{s["ref"]}" (at 0 {fmt(h/2 + 1.27)} 0) (effects (font (size 1.27 1.27))))',
           f'    (property "Value" "{name}" (at 0 {fmt(-h/2 - 1.27)} 0) (effects (font (size 1.27 1.27))))',
           '    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
           '    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
           f'    (property "Description" "{s["desc"]}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
           f'    (symbol "{name}_0_1" (rectangle (start {fmt(-w/2)} {fmt(h/2)}) (end {fmt(w/2)} {fmt(-h/2)}) (stroke (width 0.254) (type default)) (fill (type background))))',
           f'    (symbol "{name}_1_1"']
    for num, pname, ptype, side in s["pins"]:
        x, y, ang = pos[num]
        hide = " hide" if name == "PWR_FLAG" else ""
        out.append(f'      (pin {ptype} line (at {fmt(x)} {fmt(y)} {ang}) (length {PIN_LEN}){hide} (name "{pname}" (effects (font (size 1.0 1.0)))) (number "{num}" (effects (font (size 1.0 1.0)))))')
    out.append("    )")
    out.append("  )")
    return "\n".join(out)


# ====================================================================== place components
BLOCK_ORDER = ["bus", "sense", "leg_U", "leg_V", "leg_W", "supply", "mcu", "ocp", "inputs", "sensors", "comms", "conn", "misc"]
items = []
x0, y0 = 30.0, 40.0
col_w = 45.72
max_y = 1150.0
x, y = x0, y0
for blk in BLOCK_ORDER:
    bl = [c for c in COMPS if c["block"] == blk]
    if not bl:
        continue
    if y > y0:                       # new block starts in a new column
        x += col_w; y = y0
    for c in bl:
        w, h, pos = sym_geom(c["sym"])
        if y + h + 7.62 > max_y:
            x += col_w; y = y0
        cx, cy = g(x + w / 2 + 12.7), g(y + h / 2 + 2.54)
        c["at"] = (cx, cy)
        y += h + 7.62
items = COMPS
page_w = x + col_w + 40

lines = [f'(kicad_sch (version 20231120) (generator "cd70_gen") (generator_version "8.0") (uuid "{ROOT_UUID}") (paper "User" {fmt(g(page_w))} 1200)',
         '  (title_block (title "CD 70 hub motor controller, 72 V 3 kW") (date "2026-11-15") (rev "A-draft")',
         '    (company "Internal draft - not reviewed") (comment 1 "Generated by controller/kicad/gen_schematic.py") (comment 2 "Net labels on pin ends define connectivity"))',
         "  (lib_symbols"]
for name in SYM:
    lines.append(sym_lib_entry(name))
lines.append("  )")

used_pins = {}
for c in items:
    sname = c["sym"]
    w, h, pos = sym_geom(sname)
    cx, cy = c["at"]
    lines.append(f'  (symbol (lib_id "cd70_ctrl:{sname}") (at {fmt(cx)} {fmt(cy)} 0) (unit 1) (exclude_from_sim no) (in_bom {"no" if sname == "PWR_FLAG" else "yes"}) (on_board {"no" if sname == "PWR_FLAG" else "yes"}) (dnp {"yes" if "DNP" in c["value"] else "no"}) (uuid "{U()}")')
    lines.append(f'    (property "Reference" "{c["ref"]}" (at {fmt(cx)} {fmt(cy - h/2 - 1.27)} 0) (effects (font (size 1.27 1.27))))')
    lines.append(f'    (property "Value" "{c["value"]}" (at {fmt(cx)} {fmt(cy + h/2 + 1.27)} 0) (effects (font (size 1.0 1.0))))')
    lines.append(f'    (property "Footprint" "{c["fp"]}" (at {fmt(cx)} {fmt(cy)} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    lines.append(f'    (property "Datasheet" "" (at {fmt(cx)} {fmt(cy)} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    lines.append(f'    (property "MPN" "{c["mpn"]}" (at {fmt(cx)} {fmt(cy)} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    lines.append(f'    (property "Note" "{c["note"]}" (at {fmt(cx)} {fmt(cy)} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    for num, *_ in SYM[sname]["pins"]:
        lines.append(f'    (pin "{num}" (uuid "{U()}"))')
    lines.append(f'    (instances (project "{PROJ}" (path "/{ROOT_UUID}" (reference "{c["ref"]}") (unit 1))))')
    lines.append("  )")
    for num, pname, ptype, side in SYM[sname]["pins"]:
        px, py, ang = pos[num]
        ax, ay = g(cx + px), g(cy - py)
        net = c["nets"].get(num)
        if net is None:
            lines.append(f'  (no_connect (at {fmt(ax)} {fmt(ay)}) (uuid "{U()}"))')
            continue
        if net.startswith("NC_"):
            lines.append(f'  (no_connect (at {fmt(ax)} {fmt(ay)}) (uuid "{U()}"))')
            continue
        lang = 180 if side == "L" else 0
        just = "right" if side == "L" else "left"
        lines.append(f'  (label "{net}" (at {fmt(ax)} {fmt(ay)} {lang}) (fields_autoplaced yes) (effects (font (size 1.0 1.0)) (justify {just})) (uuid "{U()}"))')
lines.append('  (sheet_instances (path "/" (page "1")))')
lines.append(")")
open(os.path.join(HERE, f"{PROJ}.kicad_sch"), "w").write("\n".join(lines) + "\n")

# symbol library file
lib = ['(kicad_symbol_lib (version 20231120) (generator "cd70_gen") (generator_version "8.0")']
for name in SYM:
    lib.append(sym_lib_entry(name, prefix=""))
lib.append(")")
open(os.path.join(HERE, f"{PROJ}.kicad_sym"), "w").write("\n".join(lib) + "\n")
open(os.path.join(HERE, "sym-lib-table"), "w").write(
    '(sym_lib_table\n  (version 7)\n  (lib (name "cd70_ctrl")(type "KiCad")(uri "${KIPRJMOD}/cd70_ctrl.kicad_sym")(options "")(descr "CD70 controller symbols"))\n)\n')
open(os.path.join(HERE, "fp-lib-table"), "w").write(
    '(fp_lib_table\n  (version 7)\n  (lib (name "cd70_ctrl")(type "KiCad")(uri "${KIPRJMOD}/cd70_ctrl.pretty")(options "")(descr "CD70 controller footprints"))\n)\n')
if not os.path.exists(os.path.join(HERE, f"{PROJ}.kicad_pro")):
    json.dump({"meta": {"filename": f"{PROJ}.kicad_pro", "version": 1}}, open(os.path.join(HERE, f"{PROJ}.kicad_pro"), "w"), indent=2)

# BOM (grouped)
groups = {}
for c in COMPS:
    if c["sym"] == "PWR_FLAG":
        continue
    key = (c["value"], c["fp"], c["mpn"])
    groups.setdefault(key, []).append(c["ref"])
with open(os.path.join(HERE, "bom_controller.csv"), "w", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["qty", "refs", "value", "footprint", "mpn", "note"])
    for (val, fp, mpn), refs in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0][0])):
        note = next(c["note"] for c in COMPS if c["ref"] == refs[0])
        wr.writerow([len(refs), " ".join(refs), val, fp, mpn, note])
nets = sorted({n for c in COMPS for n in c["nets"].values() if not n.startswith("NC_")})
print(f"components {len([c for c in COMPS if c['sym'] != 'PWR_FLAG'])}, nets {len(nets)}, BOM lines {len(groups)}")
json.dump({"components": COMPS, "nets": nets}, open(os.path.join(HERE, "netlist_source.json"), "w"), indent=1)
