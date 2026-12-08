"""Make UsecaseDiagram_updated.drawio from UsecaseDiagram.drawio.

Only what changed in the working system is changed; every other shape and line is kept as-is.
  changed : camera names (C1 -> C11 main gate, C2..Cn -> C21..C61), typo "Svea" -> "Save"
            email is optional now -> "Send compiled video via email" is <<extend>> (was <<include>>)
  new     : Log in, Select vehicle to track, Select camera manually, Replay vehicle journey,
            Search vehicle history, Watch / download journey video
  layout  : system box widened to the left and the operator moved left to make room
"""

import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
tree = ET.parse(HERE / "UsecaseDiagram.drawio")
root = tree.getroot().find(".//root")
cell = {c.get("id"): c for c in root.findall("mxCell")}
P = "B6bE9bYxWYgpC7QiDMun-"


def geo(cid, **kw):
    g = cell[P + cid].find("mxGeometry")
    for k, v in kw.items():
        g.set(k, str(v))


# ---------------------------------------------------------------- layout room
geo("1", x=-250, width=1255, height=980)           # system boundary: wider (left) and taller
geo("39", x=-385, y=470)                           # Security Operator moved left

# ---------------------------------------------------------------- changed labels
cell[P + "6"].set("value", "<b>Save Capture live video feed<br>(Camera C11 — main gate entry)</b>")
cell[P + "7"].set("value", "<b>Save Capture feed from<br>other cameras (C21…C61)</b>")

# email is optional (no address = video only) -> extend, arrow from the extension to the base
e27 = cell[P + "27"]
e27.set("value", "<<extend>>")
e27.set("source", P + "13")
e27.set("target", P + "12")

# ---------------------------------------------------------------- new elements
UC = "ellipse;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=3;fontSize=12;"
ASSOC = "endArrow=none;strokeColor=#000000;strokeWidth=3;"
DEP = "dashed=1;strokeColor=#000000;strokeWidth=3;endArrow=open;endFill=0;fontSize=11;fontStyle=2;"
n = 0


def add(attrs, geometry=None, points=None):
    el = ET.SubElement(root, "mxCell", attrs)
    g = ET.SubElement(el, "mxGeometry", geometry or {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(g, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})
    return el


def usecase(cid, label, x, y, w=220, h=60):
    add({"id": cid, "parent": "1", "style": UC, "value": f"<b>{label}</b>", "vertex": "1"},
        {"x": str(x), "y": str(y), "width": str(w), "height": str(h), "as": "geometry"})


def edge(src, dst, style, value=None, points=None):
    global n
    n += 1
    a = {"id": f"upd-e{n}", "parent": "1", "style": style, "edge": "1", "source": src, "target": dst}
    if value:
        a["value"] = value
    add(a, points=points)


usecase("upd-login", "Log in to<br>dashboard", -95, 120, 200, 55)
usecase("upd-select", "Select vehicle<br>to track", -95, 210, 200, 55)
usecase("upd-manual", "Select camera manually<br>(auto-switch off)", -121, 680, 230, 60)
usecase("upd-replay", "Replay vehicle<br>journey", -138, 805, 200, 55)
usecase("upd-search", "Search vehicle<br>history", -210, 923, 200, 55)
usecase("upd-watch", "Watch / download<br>journey video", 255, 860, 210, 60)

INC, EXT = "<<include>>", "<<extend>>"
edge(P + "5", "upd-login", DEP, INC)                      # monitoring needs a signed-in operator
edge("upd-select", P + "8", DEP, INC)                     # following a vehicle uses cross-camera Re-ID
edge("upd-manual", P + "9", DEP, EXT)                     # manual camera overrides automatic switching
edge("upd-watch", P + "11", DEP, EXT)                     # video can be watched / downloaded in the app
op = P + "39"
for target in ("upd-select", "upd-manual", "upd-replay", "upd-search"):
    edge(op, target, ASSOC)

ET.indent(tree, "  ")
out = HERE / "UsecaseDiagram_updated.drawio"
tree.write(out, encoding="utf-8", xml_declaration=False)
print("saved", out.name)
