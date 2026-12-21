"""Independent connectivity checks on the controller circuit source (pre-ERC).

Checks: every symbol pin is assigned (or explicitly NC), nets with a single connection,
power-input pins without a driver, duplicated references, output-output conflicts,
and the expected net membership of safety-critical nets.
Run: .venv/bin/python controller/kicad/check_netlist.py
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
src = json.load(open(os.path.join(HERE, "netlist_source.json")))
import importlib.util
spec = importlib.util.spec_from_file_location("gen", os.path.join(HERE, "gen_schematic.py"))
# reuse symbol definitions without regenerating files: parse SYM from the generator module text
gen_text = open(os.path.join(HERE, "gen_schematic.py")).read()
ns = {"__file__": os.path.join(HERE, "gen_schematic.py")}
exec(gen_text.split("# ====================================================================== footprints")[0], ns)
SYM = ns["SYM"]
for _c in src["components"]:
    if _c["sym"].startswith("CONN_") and _c["sym"] not in SYM:
        ns["conn_sym"](int(_c["sym"][5:]))

errors, warns = [], []
refs = defaultdict(int)
net_pins = defaultdict(list)
for c in src["components"]:
    refs[c["ref"]] += 1
    pins = SYM[c["sym"]]["pins"]
    for num, name, ptype, side in pins:
        net = c["nets"].get(num)
        if net is None:
            errors.append(f"{c['ref']} pin {num} ({name}) unassigned")
            continue
        if net.startswith("NC_"):
            continue
        net_pins[net].append((c["ref"], num, name, ptype, c["sym"]))
for r, n in refs.items():
    if n > 1:
        errors.append(f"duplicate reference {r} x{n}")
for net, pins in net_pins.items():
    if len(pins) < 2:
        errors.append(f"net {net} has a single connection: {pins}")
    types = [p[3] for p in pins]
    if "power_in" in types and not any(t in ("power_out",) for t in types):
        errors.append(f"net {net}: power input without power output/flag")
    if types.count("output") > 1:
        errors.append(f"net {net}: {types.count('output')} outputs connected")
    if "output" in types and "power_out" in types:
        errors.append(f"net {net}: output and power output connected")

# safety-critical expectations
def has(net, ref_prefix_pin):
    return any(f"{p[0]}:{p[1]}" == ref_prefix_pin for p in net_pins.get(net, []))

expect = {
    "BKIN_N": ["U10:26"],
    "PWM_UH": ["U10:30"], "PWM_VH": ["U10:31"], "PWM_WH": ["U10:32"],
    "PWM_UL": ["U10:27"], "PWM_VL": ["U10:28"], "PWM_WL": ["U10:29"],
}
for net, members in expect.items():
    for m in members:
        if not has(net, m):
            errors.append(f"expected {m} on {net}")
# every gate-driver input has a pull-down
for X in "UVW":
    for n in (f"HI_{X}", f"LI_{X}"):
        if not any(p[4] == "R" for p in net_pins[n]):
            errors.append(f"{n} has no resistor (pull-down) attached")
# all 4 x 2 comparator outputs on BKIN_N
oc = [p for p in net_pins["BKIN_N"] if p[3] == "open_collector"]
if len(oc) != 8:
    errors.append(f"BKIN_N has {len(oc)} comparator outputs, expected 8")
# FET count
fets = [c for c in src["components"] if c["sym"] == "NMOS"]
print(f"components {len(src['components'])}, nets {len(net_pins)}, power FETs {len(fets)}")
for e in errors:
    print("ERROR", e)
for w in warns:
    print("WARN", w)
print(f"{len(errors)} errors, {len(warns)} warnings")
sys.exit(1 if errors else 0)
