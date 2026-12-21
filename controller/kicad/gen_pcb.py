"""Generate a STARTER controller PCB: 4-layer stack-up, outline, all footprints placed by block
with nets assigned, GND and VBAT planes on the inner layers. NOT ROUTED.

Must be run with KiCad's bundled Python (has the pcbnew module):
  <KiCad.app>/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 controller/kicad/gen_pcb.py <footprint_dir>
The layout engineer completes placement refinement and routing per controller/README.md section 5.
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = sys.argv[1]
src = json.load(open(os.path.join(HERE, "netlist_source.json")))
MM = pcbnew.FromMM
BW, BH = 240.0, 205.0

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))

# outline
pts = [(0, 0), (BW, 0), (BW, BH), (0, BH)]
for i in range(4):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(pts[i][0]), MM(pts[i][1])))
    s.SetEnd(pcbnew.VECTOR2I(MM(pts[(i + 1) % 4][0]), MM(pts[(i + 1) % 4][1])))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    board.Add(s)
# M4 mounting holes in the corners
for x, y in ((5, 5), (BW - 5, 5), (5, BH - 5), (BW - 5, BH - 5)):
    fp = pcbnew.FootprintLoad(os.path.join(FPDIR, "MountingHole.pretty"), "MountingHole_4.3mm_M4")
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fp.SetReference(f"H{len([1 for f in board.GetFootprints() if f.GetReference().startswith('H')]) + 1}")
    board.Add(fp)

nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


# placement regions (x0, y0, x1, y1) in mm, per schematic block
REG = {
    "leg_U": (8, 9, 82, 96), "leg_V": (84, 9, 158, 96), "leg_W": (160, 9, 234, 96),
    "bus": (8, 98, 234, 166),
    "sense": (9, 168, 66, 201), "supply": (9, 168, 66, 201), "misc": (9, 168, 66, 201),
    "mcu": (68, 168, 122, 201), "ocp": (68, 168, 122, 201),
    "sensors": (124, 168, 162, 201),
    "inputs": (164, 168, 231, 201), "comms": (164, 168, 231, 201), "conn": (164, 168, 231, 201),
}
FALLBACK = [(9, 168, 66, 201), (68, 168, 122, 201), (124, 168, 162, 201), (164, 168, 231, 201)]
cursor = {}
GAP = 1.0
placed, failed, overflow = 0, [], []
order = sorted(src["components"], key=lambda c: (c["block"], -1 if c["fp"].startswith("Capacitor_THT") else 0))
for c in order:
    if not c["fp"]:
        continue                                  # power flags have no footprint
    lib, name = c["fp"].split(":")
    libdir = os.path.join(HERE, lib + ".pretty") if lib == "cd70_ctrl" else os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(libdir, name)
    if fp is None:
        failed.append(c["ref"]); continue
    fp.SetReference(c["ref"]); fp.SetValue(c["value"])
    for pad in fp.Pads():
        n = c["nets"].get(pad.GetNumber())
        if n and not n.startswith("NC_"):
            pad.SetNet(net(n))
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False)
    w, h = pcbnew.ToMM(bb.GetWidth()) + GAP, pcbnew.ToMM(bb.GetHeight()) + GAP
    blk = c["block"] if c["block"] in REG else "misc"
    tries = [REG[blk]] + [r for r in FALLBACK if r != REG[blk]]
    spot = None
    for key in tries:
        x0, y0, x1, y1 = key
        cx, cy, rowh = cursor.get(key, (x0, y0, 0.0))
        if cx + w > x1:
            cx, cy, rowh = x0, cy + rowh, 0.0
        if cy + h <= y1 and cx + w <= x1:
            spot = (key, cx, cy, rowh)
            break
    if spot is None:
        overflow.append(c["ref"])
        key, cx, cy, rowh = tries[0], tries[0][0], tries[0][1], 0.0
    else:
        key, cx, cy, rowh = spot
    off = fp.GetPosition() - bb.GetCenter()
    fp.SetPosition(pcbnew.VECTOR2I(MM(cx + w / 2), MM(cy + h / 2)) + off)
    cursor[key] = (cx + w, cy, max(rowh, h))
    board.Add(fp)
    placed += 1

# inner planes: In1 = GND (whole board), In2 = VBAT (power area only)
def zone(netname, layer, poly):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname))
    o = z.Outline(); o.NewOutline()
    for x, y in poly:
        o.Append(MM(x), MM(y))
    z.SetMinThickness(MM(0.25))
    z.SetLocalClearance(MM(0.5))
    board.Add(z)
    return z

zone("GND", pcbnew.In1_Cu, [(1, 1), (BW - 1, 1), (BW - 1, BH - 1), (1, BH - 1)])
zone("VBAT", pcbnew.In2_Cu, [(7, 8), (235, 8), (235, 166), (7, 166)])
filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())

out = os.path.join(HERE, "cd70_ctrl.kicad_pcb")
pcbnew.SaveBoard(out, board)
print(f"placed {placed} footprints, missing {failed}, region overflow {overflow}, nets {len(nets)} -> {out}")
