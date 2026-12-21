"""Phase 8: consolidated BOM (motor + controller + vehicle integration) with sourcing and verification status.

Verification status:
  VERIFIED     part number and key spec confirmed on a distributor or manufacturer page (2026-11-16 check)
  CORRECTED    placeholder was wrong; replaced with a confirmed part
  TO VERIFY    plausible but not yet confirmed; must be checked before purchase
  CUSTOM       made to our drawing (no catalogue number)
No prices or lead times are given (none approved).
Run: .venv/bin/python production/build_bom.py
"""
import csv
import os

import json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
# review 3: every made-to-drawing size is taken from the CAD parameters, never typed by hand
C = json.load(open(os.path.join(ROOT, "motor", "cad", "out", "cad_params.json")))
KEY_L = C["STACK"] / 2 - 3.0 - C["KEY_Z0"]
LC = C["CABLE"]["collar"][1] - C["CABLE"]["collar"][0]
LB = C["BRAKE"]["collar"][1] - C["BRAKE"]["collar"][0]

STATUS = {  # controller MPN keyword -> (status, alternate, source)
    "IPB048N15N5": ("VERIFIED", "NCE NCEP15T14D (LCSC C775786), check Rds(on)", "China (LCSC) / global"),
    "UCC27712": ("VERIFIED", "None pin-compatible (TI UCC27734 has a different pinout)", "China (LCSC C485818) / global"),
    "CSS4J-4026R-L500F": ("VERIFIED", "Milliohm HOVB4026-5W-0.5mR (LCSC C481533), check 4-terminal", "China (LCSC C2076423) / global"),
    "STM32G431CBT6": ("VERIFIED", "STM32G431CBT6TR (LCSC C37706925)", "China (LCSC C529355)"),
    "LM5169": ("VERIFIED", "LM5164DDAR (100 V, add input clamp margin)", "China / global"),
    "TPS560430": ("VERIFIED", "TPS560430YFDBVR (fixed freq option), check", "China (LCSC C524782)"),
    "TLV75533": ("VERIFIED", "MICRONE ME6211C33M5G-N (LCSC C82942)", "China (LCSC C404027)"),
    "LM339": ("VERIFIED", "onsemi LM339DR2G (LCSC C63821)", "China (LCSC C7948)"),
    "TCAN1042VDRQ1": ("VERIFIED", "TCAN1042HGVDRQ1 (LCSC C132550)", "China (LCSC C485806)"),
    "ES1D-E3/61T": ("VERIFIED", "Taiwan Semi ES1D R3G (LCSC C5252335)", "China (LCSC C82648)"),
    "S1M-13-F": ("VERIFIED", "MDD S1M (LCSC C64915)", "China (LCSC C155378)"),
    "SMBJ100A": ("VERIFIED", "BLUE ROCKET SMBJ100A (LCSC C2900739)", "China (LCSC C151249)"),
    "BAT54S,215": ("VERIFIED", "CJ BAT54S (LCSC C8592)", "China (LCSC C47546)"),
    "MMBT3904,215": ("VERIFIED", "JSCJ MMBT3904 (LCSC C20526)", "China (LCSC C426835)"),
    "NCP18XH103F03RB": ("VERIFIED", "TDK NTCG163JF103FT1 (LCSC C76589)", "China (LCSC C13564)"),
    "BLM18KG601SN1D": ("CORRECTED", "Sunlord GZ1608D601TF (signal only)", "China (LCSC C85833)"),
    "SRN6028-470M": ("TO VERIFY", "Bourns SRR6028-470Y (verified, different footprint) / Sunlord SWPA6028S470MT (LCSC C42977)", "Global"),
    "MBR0540T1G": ("TO VERIFY", "Nexperia PMEG4005EJ / Diodes B0540W", "China (LCSC) / global"),
    "SRN4018-100M": ("VERIFIED", "TO VERIFY", "China (LCSC C503307)"),
    "MF-NSMF010/30X-2": ("CORRECTED", "TECHFUSE nSMD010 (LCSC C70065)", "Global"),
    "C4AQGBW6100P3MK": ("TO VERIFY", "KEMET C4AQ-P 100 uF 450 V other lead codes; confirm 27.4 A rms conditions and pin pitch", "Global (Farnell)"),
    "ABM8-8.000MHZ-12-D2Y-T": ("CORRECTED", "TKD SX32Y008000BC1T001 (LCSC C20617233)", "Global"),
    "FS43X105K251EGG": ("CORRECTED", "Murata GRM55DR72E105KW01L (2220)", "China (LCSC C381468)"),
    "5566-16A": ("VERIFIED", "Sealed: Molex MX150L 19428-0016 (TO VERIFY)", "China (LCSC C5339222)"),
    "B6B-XH-A": ("VERIFIED", "B6B-XH-A-GU (LCSC C265366)", "China (LCSC C144397)"),
    "SM04B-GHS-TB": ("VERIFIED", "TO VERIFY", "China (LCSC C189895)"),
}

rows = []
# ---------------- motor (from motor/README.md bill of parts)
motor = [
    ("Stator lamination 35W300 0.35 mm", "CUSTOM (die from stator_lamination.dxf)", 126, "Baosteel / Shougang 35W300 coil, stamped locally or in China", "CUSTOM"),
    (f"Magnet N38UH arc R{C['R_MAG_I']:.2f}/R{C['R_MAG_O']:.2f} x {C['MAG_ANG']:.2f} deg x {C['STACK']:.0f} mm, NiCuNi", "CUSTOM to magnet.dxf", 32, "Ningbo / Baotou magnet makers (China)", "CUSTOM"),
    ("Enamelled copper wire 0.75 mm grade 2 class H", "Generic IEC 60317-13", "1.6 kg", "Pakistan (Lahore wire mills) or China", "TO VERIFY"),
    ("Cast wheel A356-T6 (barrel, rim 1.85x17, spokes)", "CUSTOM cast_wheel.step", 1, "Low-pressure die caster (China or Pakistan auto-parts casters)", "CUSTOM"),
    ("Brake cover A356 with HT250 drum liner", "CUSTOM brake_cover.step / drum_liner_HT250.step", 1, "Caster", "CUSTOM"),
    (f"Rotor ring 10#/Q235 tube {2*C['R_MAG_O']:.2f} ID x {2*C['R_RING_O']:.2f} OD x {C['RING_LEN']:.0f}", "CUSTOM rotor_ring.step", 1, "Machine shop", "CUSTOM"),
    ("Stator spider A356-T6 with cast-in insert", "CUSTOM stator_spider.step", 1, "Caster", "CUSTOM"),
    (f"Spider hub insert C45, OD {C['INSERT_OD']:.0f} x {C['STACK']:.0f}, knurled + 2 flats (cast in)", "CUSTOM spider_insert_C45.step", 1, "Machine shop", "CUSTOM"),
    ("Set screw M6x10 cone point 45H + Loctite 243", "ISO 4027", 1, "Pakistan", "VERIFIED"),
    ("Retaining compound Loctite 648 (spider insert) and 641 (bearing outer rings)", "Henkel Loctite", "as req.", "Global", "VERIFIED"),
    ("Circlip DIN 472 47 x 1.75 (brake bearing, inboard)", "DIN 472", 1, "Pakistan / China", "VERIFIED"),
    ("Axle 42CrMo4 Q+T", "CUSTOM axle_42CrMo4.step", 1, "CNC shop", "CUSTOM"),
    (f"Key 8x7x{KEY_L:.0f} DIN 6885 A, C45 (0.6 mm dimple for the set screw)", "Standard, modified", 1, "Pakistan / China", "VERIFIED"),
    ("Bearing 6204-2RS C3", "SKF 6204-2RSH/C3 or C&U / ZWZ", 2, "Pakistan bearing market / China", "VERIFIED"),
    ("Shaft seal TC 28x40x7 FKM (runs on the distance collar)", "Generic", 2, "Pakistan / China", "TO VERIFY"),
    (f"Distance collar C45, d{C['COLLAR_ID']:.1f} / d{C['COLLAR_OD']:.0f} with d{C['COLLAR_STEP_OD']:.0f} x {C['COLLAR_STEP_L']:.0f} contact step "
     f"(cable {LC:.1f} mm; brake {LB:.1f} mm with d{C['COLLAR_FLANGE_D']:.0f} x {C['COLLAR_FLANGE_L']:.0f} flange)", "CUSTOM CD70EV-108", 2, "Machine shop", "CUSTOM"),
    ("O-ring FKM about 250 x 2.5 (size from groove)", "Generic", 1, "Pakistan / China", "TO VERIFY"),
    ("Cover bolt M5x16 A2-70", "ISO 4762", 12, "Pakistan", "VERIFIED"),
    ("Magnet spacer G10 2 mm strip", "CUSTOM", 32, "Local", "CUSTOM"),
    ("Magnet retaining ring 6061 2 mm", "CUSTOM", 2, "Machine shop", "CUSTOM"),
    ("Magnet adhesive 150 C structural", "Loctite AA 326 + SF 7649, or 3M DP460", "as req.", "Global", "TO VERIFY"),
    ("Insulation: Nomex 410 0.25, PA66-GF30 end caps, class H varnish", "Generic", "set", "China", "TO VERIFY"),
    ("Hall sensor 150 C latch SOT-23W (firmware hard stop 150 C winding)", "Allegro A1220LLHLX-T", 3, "Global (DigiKey/Farnell)", "VERIFIED"),
    ("Winding NTC 10k glass B25/85 3950, rated >= 200 C (NOT a KTY84: firmware uses the NTC beta equation)", "Generic glass NTC", 1, "China", "TO VERIFY"),
    ("Phase leads PTFE 10 AWG 260 C, OD <= 4.1 mm (through the axle)", "M22759/12-10 or equal", "3 m", "Global / China", "TO VERIFY (OD)"),
    ("Splice: 10 AWG to 10 mm2 butt crimp + adhesive-lined heat shrink", "Generic", 3, "Pakistan / China", "TO VERIFY"),
    ("Signal cable 6x0.35 mm2 shielded, PTFE insulated, 200 C, OD <= 5.0 mm", "Generic", "1 m", "China / Pakistan", "TO VERIFY (OD, rating)"),
    ("Cable gland + PU potting", "Generic", 1, "China", "TO VERIFY"),
    (f"Torque plates S355 8 mm, bolt at {C['BOLT_R']:.0f} mm", "CUSTOM torque_plate.dxf", 2, "Laser cut locally", "CUSTOM"),
    ("Torque-plate bolt M8x25 8.8 + ISO 7089 washer + ISO 10511 nyloc", "ISO 4017 / 7089 / 10511", 2, "Pakistan", "VERIFIED"),
    ("Axle nut M20x1.5 class 8 nyloc, h 20 + washer ISO 7089 20 (3 mm)", "DIN 985 / ISO 7089", 2, "Pakistan / China", "TO VERIFY (fine-pitch stock)"),
    ("Tire 3.00-17 8PR LI>=52 + tube", "Local tyre makers (Service, Panther, General) or import", 1, "Pakistan", "TO VERIFY (8PR availability)"),
]
for name, mpn, qty, src, st in motor:
    rows.append(["motor", qty, name, mpn, "", src, st])

# ---------------- controller (generated BOM)
with open(os.path.join(ROOT, "controller", "kicad", "bom_controller.csv")) as f:
    for r in csv.DictReader(f):
        mpn = r["mpn"]
        st, alt, src = ("TO VERIFY", "generic equivalent", "China (LCSC) generic") if mpn == "" else ("TO VERIFY", "", "")
        for k, v in STATUS.items():
            if k in mpn:
                st, alt, src = v
        if mpn == "" and any(t in r["value"] for t in ("R", "k", "nF", "uF", "pF", "M")) and "LUG" not in r["footprint"]:
            st, alt, src = "GENERIC", "Any AEC/industrial thick-film or X7R/C0G of the stated value, size and voltage", "China (LCSC basic parts)"
        if "DNP" in r["value"]:
            st = "DNP"
        rows.append(["controller", r["qty"], f"{r['value']} [{r['refs']}]", mpn or r["footprint"].split(":")[-1], alt, src, st])
rows.append(["controller", 1, "PCB 4-layer 2 oz, 240 x 205 mm, FR4 Tg170", "CUSTOM (to be routed)", "", "JLCPCB / PCBWay or local", "CUSTOM"])
rows.append(["controller", 1, "Enclosure 6063-T5 extrusion + 2 end caps", "CUSTOM controller_case.step", "", "Extruder (Pakistan/China)", "CUSTOM"])
rows.append(["controller", 1, "Gap pad 1.5 W/mK insulating 3 kV, 240 x 205 mm", "Bergquist Gap Pad 1500 or equivalent", "Chinese silicone pad", "China", "TO VERIFY"])
rows.append(["controller", "set", "Copper bus bars 2 x 6 mm, tinned", "CUSTOM", "", "Local", "CUSTOM"])
rows.append(["controller", 5, "Cable gland M16 IP68 nylon", "Generic", "", "China / Pakistan", "TO VERIFY"])

# ---------------- integration
integ = [
    ("Battery 24S LiFePO4 30-32 Ah with BMS 60 A cont / 90 A 10 s, pre-charge or SC delay >= 100 us", "Spec in DESIGN_BRIEF section 6", 1, "Pakistan pack assemblers / China", "TO VERIFY"),
    ("Charger 87.6 V LiFePO4 5 A (or 10 A)", "Generic", 1, "China / Pakistan", "TO VERIFY"),
    ("Main fuse 80 A, 125 V DC, 3 kA (MBB battery fuse) + holder", "Littelfuse 0MBB080", 1, "Global", "TO VERIFY (breaking capacity on datasheet)"),
    ("Anti-spark connector AS150", "Amass AS150", 1, "China", "TO VERIFY (voltage rating)"),
    ("DC-DC 72 V -> 12 V 10 A, NON-isolated, 40-120 V input", "Generic", 1, "China", "TO VERIFY"),
    ("DC-DC 72 V -> 12 V 0.5 A always-on (alarm), no-load < 2 mA, 40-120 V input", "Generic", 1, "China", "TO VERIFY"),
    ("Hall throttle 3-wire 0.8-4.2 V", "Generic", 1, "Pakistan EV market / China", "TO VERIFY"),
    ("Switch set: 3-speed, P, reverse, cruise", "Generic handlebar switch pod", 1, "China", "TO VERIFY"),
    ("Brake lever switch (front)", "Generic", 1, "Pakistan", "TO VERIFY"),
    ("Side stand switch", "Generic", 1, "Pakistan / China", "TO VERIFY"),
    ("Display cluster one-wire", "Choose with protocol documentation", 1, "China", "TO VERIFY (protocol)"),
    ("Cable 10 mm2 silicone (B+/B-)", "Generic", "2 m", "Pakistan / China", "TO VERIFY"),
    ("Cable 10 mm2 silicone (phases, controller to motor)", "Generic", "3 m", "Pakistan / China", "TO VERIFY"),
    ("Swingarm: RHS 50x25x2 S355 1.2 m, tube 25x2.5 0.2 m, plates S355 6 mm", "CUSTOM swingarm_weldment.step (CD70EV-201)", 1, "Local fabricator", "CUSTOM"),
    ("LED lamps 12 V (if bike is 6 V)", "Generic", "set", "Pakistan", "TO VERIFY"),
    ("LED flasher relay 12 V", "Generic electronic", 1, "Pakistan", "TO VERIFY"),
]
for name, mpn, qty, src, st in integ:
    rows.append(["integration", qty, name, mpn, "", src, st])

out = os.path.join(HERE, "bom.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["section", "qty_per_vehicle", "part", "mpn_or_drawing", "alternate", "source", "verification"])
    w.writerows(rows)
from collections import Counter
c = Counter(r[6].split(" ")[0] for r in rows)
print(f"{len(rows)} BOM lines -> {out}")
for k, v in sorted(c.items()):
    print(f"  {k:10s} {v}")
