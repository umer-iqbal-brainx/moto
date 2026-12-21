"""Winding diagram for the 36-slot / 32-pole tooth-coil winding (2 parallel paths, star).

Output: motor/cad/out/winding_diagram.png, motor/cad/out/winding_table.csv
Run: .venv/bin/python motor/cad/winding_diagram.py
"""
import csv
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "out")
D2 = json.load(open(os.path.join(ROOT, "calc", "out", "phase2_design.json")))
PH = D2["phase_by_tooth"]
Q = D2["slots"]
p = D2["pole_pairs"]
Nc = D2["winding"]["turns_per_coil"]
NS = D2["winding"]["strands"]
SD = D2["winding"]["strand_d_mm"]
COL = {"A": "#d62728", "B": "#2ca02c", "C": "#1f77b4"}

# groups of three consecutive teeth with the same phase (-,+,-)
groups = []
k = Q - 1  # tooth 36 starts the first A group
seen = set()
order = [(k + i) % Q for i in range(Q)]
i = 0
while i < Q:
    t = order[i]
    ph = PH[t][1]
    grp = [t]
    j = i + 1
    while j < Q and PH[order[j]][1] == ph and len(grp) < 3:
        grp.append(order[j]); j += 1
    groups.append((ph, grp))
    i = j
# paths: for each phase, groups 1+2 -> path 1, groups 3+4 -> path 2
rows = []
paths = {}
for ph in "ABC":
    g = [grp for (x, grp) in groups if x == ph]
    paths[ph] = [g[0] + g[1], g[2] + g[3]]
for ph in "ABC":
    for pi, path in enumerate(paths[ph], 1):
        for n, t in enumerate(path, 1):
            ang = (p * t * 360 / Q) % 360
            rows.append({"phase": ph, "path": pi, "order_in_path": n, "tooth": t + 1, "direction": "CW" if PH[t][0] == "+" else "CCW",
                         "emf_angle_deg": round(ang, 1), "turns": Nc, "conductor": f"{NS} x {SD} mm"})
with open(os.path.join(OUT, "winding_table.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

fig, ax = plt.subplots(figsize=(10, 10))
ax.set_aspect("equal"); ax.axis("off")
for t in range(Q):
    a = math.radians(t * 360 / Q)
    ph = PH[t]
    x, y = 1.0 * math.cos(a), 1.0 * math.sin(a)
    ax.add_patch(plt.Circle((x, y), 0.075, color=COL[ph[1]], alpha=0.9))
    ax.text(x, y, f"{t+1}", ha="center", va="center", color="white", fontsize=8, weight="bold")
    xo, yo = 1.17 * math.cos(a), 1.17 * math.sin(a)
    ax.text(xo, yo, ph, ha="center", va="center", fontsize=9, color=COL[ph[1]], weight="bold")
    ax.text(1.29 * math.cos(a), 1.29 * math.sin(a), "CW" if ph[0] == "+" else "CCW", ha="center", va="center", fontsize=6)
for h in D2["hall_after_teeth"]:
    a = math.radians((h - 1) * 360 / Q + 180 / Q)
    ax.plot([0.9 * math.cos(a)], [0.9 * math.sin(a)], marker="s", color="k", ms=7)
    ax.text(0.78 * math.cos(a), 0.78 * math.sin(a), "H", ha="center", va="center", fontsize=8)
txt = ["36 slots / 32 poles, double-layer tooth coils, 2 parallel paths, star",
       f"Each coil: {Nc} turns of {NS} strands x {SD} mm (grade 2, class H)",
       "Group = 3 adjacent teeth wound continuously: CCW, CW, CCW",
       "(viewed from outside, looking at the tooth tip; start lead on cable side)", ""]
for ph in "ABC":
    for pi, path in enumerate(paths[ph], 1):
        txt.append(f"{ph}{pi}: terminal {ph} -> teeth " + " ".join(str(t + 1) for t in path) + " -> star point")
txt += ["", "H = hall sensor in slot opening (0/120/240 deg electrical)",
        "Forward direction is set in the controller (CLI learn,",
        "spin, confirm / swap). Never swap phase leads."]
ax.text(0, 0, "\n".join(txt), ha="center", va="center", fontsize=7.5, family="monospace")
ax.set_xlim(-1.45, 1.45); ax.set_ylim(-1.45, 1.45)
ax.set_title("CD 70 hub motor winding diagram (generated from phase2_design.json)")
plt.tight_layout()
plt.savefig(os.path.join(OUT, "winding_diagram.png"), dpi=140)
for ph in "ABC":
    for pi, path in enumerate(paths[ph], 1):
        print(f"{ph}{pi}: " + " ".join(f"{t+1}{'CW' if PH[t][0]=='+' else 'CCW'}" for t in path))
