"""Make componentDiagramFinal_updated.drawio from componentDiagramFinal.drawio.

Kept unchanged: Input interface, Detection Engine, Tracker, ReID Module, Camera Switching Engine,
Video Stitcher, Email Delivery Service, LiveFeed + Mail interfaces, Video Recipient,
VehicleTrackDB, VideoClipStore and all their existing connections.

Changed (the system works differently now):
  - cameras are C11 .. C61 (were C1, C2, Cn)
  - live view: engine -> WebSocket Hub (PHP, port 8090) -> web dashboard (PHP + JS, port 8080)
      -> new "WebSocket Hub" component, Live View UI is now the web dashboard
  - journey requests are queued in the database by the dashboard and picked up by a background
    Journey Worker that drives the stitcher and the email service
      -> new "Journey Worker" (Processing Server) and "JobQueue" (Database Server) + links
Nodes are enlarged / moved only to make room.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
tree = ET.parse(HERE / "componentDiagramFinal.drawio")
root = tree.getroot().find(".//root")
P = "qyjqSYowobA08P2SQ9re-"
cell = {c.get("id"): c for c in root.findall("mxCell")}


def geo(cid, **kw):
    g = cell[cid].find("mxGeometry")
    for k, v in kw.items():
        g.set(k, str(v))


# ---------------------------------------------------------------- changed labels
cell[P + "101"].set("value", "<b>Camera C11</b>")
cell[P + "102"].set("value", "<b>Camera C21</b>")
cell[P + "103"].set("value", "<b>Camera C31 … C61</b>")
cell[P + "118"].set("value", "<b>Live View UI<br>(Web Dashboard)</b>")

# ---------------------------------------------------------------- make room
geo(P + "105", height=650)                         # Processing Server taller (Journey Worker)
geo(P + "120", y=850, width=730)                   # Database Server lower and wider (JobQueue)
geo(P + "121", y=924)
geo(P + "122", y=924)
geo(P + "115", width=610)                          # Output and Delivery wider (WebSocket Hub)
geo(P + "118", x=1705, width=190)                  # Live View UI moved right of the hub

# ---------------------------------------------------------------- new components / links
COMP = cell[P + "107"].get("style")
LINK = ("html=1;verticalAlign=bottom;labelBackgroundColor=none;endArrow=none;endFill=0;endSize=6;"
        "align=left;rounded=0;strokeWidth=3;")
n = 0


def component(cid, label, x, y, w, h=60):
    el = ET.SubElement(root, "mxCell", {"id": cid, "parent": "1", "style": COMP, "value": label, "vertex": "1"})
    ET.SubElement(el, "mxGeometry", {"x": str(x), "y": str(y), "width": str(w), "height": str(h), "as": "geometry"})


def link(src, dst, exit_, entry, points=None, label=None, orth=False):
    global n
    n += 1
    st = LINK + ("edgeStyle=orthogonalEdgeStyle;" if orth else "")
    st += f"exitX={exit_[0]};exitY={exit_[1]};exitDx=0;exitDy=0;entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
    if label:
        st += "fontFamily=Verdana;fontSize=11;fontStyle=2;labelPosition=right;spacingLeft=6;"
    el = ET.SubElement(root, "mxCell", {"id": f"comp-upd-e{n}", "parent": "1", "style": st, "edge": "1",
                                        "source": src, "target": dst, "value": label or ""})
    g = ET.SubElement(el, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(g, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})


component("comp-upd-worker", "<b>Journey Worker</b>", 560, 660, 210)
component("comp-upd-hub", "<b>WebSocket Hub</b>", 1464, 299, 190)
component("comp-upd-jobs", "<b>JobQueue</b>", 1031, 924, 190)

# live view chain: LiveFeed -> WebSocket Hub -> Live View UI
cell["Jm7UuuQ02OG08PCW3IRD-19"].set("target", "comp-upd-hub")
st = cell["Jm7UuuQ02OG08PCW3IRD-19"].get("style").replace("entryX=0.09;entryY=0.472", "entryX=0.09;entryY=0.5")
cell["Jm7UuuQ02OG08PCW3IRD-19"].set("style", st)
link("comp-upd-hub", P + "118", (1, 0.5), (0.09, 0.5))

# Journey Worker drives the stitcher and the email service
link("comp-upd-worker", P + "111", (0.29, 0), (0.18, 1))
link("comp-upd-worker", P + "112", (1, 0.5), (0.75, 1), points=[(981, 690)], orth=True)

# the dashboard queues journey requests in the database
link(P + "118", "comp-upd-jobs", (0.5, 1), (1, 0.5), points=[(1800, 954)], orth=True,
     label="journey requests")

ET.indent(tree, "  ")
out = HERE / "componentDiagramFinal_updated.drawio"
tree.write(out, encoding="utf-8", xml_declaration=False)
print("saved", out.name)
