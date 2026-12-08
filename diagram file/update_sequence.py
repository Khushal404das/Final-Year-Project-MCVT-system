"""Make sequence_updated.drawio from sequence.drawio.

Kept unchanged (same label, same order): captureFrame, detectVehicle + assignTrackID, extractFeatures,
scoreAllCameras, computeScores + DBN_selectBest, switchFeed, displayFeed, loop/nextFrame, stitchClips, sendEmail.

Changed (the code works differently now):
  - the operator first picks the vehicle to follow; the switching engine runs only for followed vehicles
    (dashboard -> engine "focus_set" command)                       -> new selectVehicle / followVehicle
  - Re-ID also uses the camera route + time and stores features / sightings in SQLite
                                                                     -> label + new Database lifeline
  - the journey video is built from the clips stored in the database -> collectClips / clipList
  - email is optional (no address = video only)                     -> requestFullVideo(vehicleID, email?)
                                                                        + opt [email given] around sendEmail
  - the result is shown in the Requests tab (status + watch/download) -> videoReady(status, videoLink)
Everything below an inserted message is moved down to make room.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
tree = ET.parse(HERE / "sequence.drawio")
root = tree.getroot().find(".//root")
P = "7g5JskuU6Pu3ZcFeFxOw-"
cell = {c.get("id"): c for c in root.findall("mxCell")}


def shift(y: float) -> float:
    """Room for 2 new messages at the top, the Database store message and the clip lookup."""
    if y < 100:
        return 0
    if y < 300:
        return 70
    if y < 600:
        return 115
    return 185


def fmt(v):
    return str(int(v)) if float(v).is_integer() else str(v)


# ---------------------------------------------------------------- move existing content down
for c in root.findall("mxCell"):
    g = c.find("mxGeometry")
    if g is None:
        continue
    if c.get("vertex") == "1" and g.get("y") is not None:
        y, h = float(g.get("y")), float(g.get("height", 0))
        if y >= 100:                                   # activation boxes and the loop frame
            ny, end = y + shift(y), y + h + shift(y + h)
            g.set("y", fmt(ny)), g.set("height", fmt(end - ny))
    for p in g.iter("mxPoint"):
        y = float(p.get("y"))
        if y == 860:                                   # lifeline bottoms
            p.set("y", "960")
        elif y >= 100:
            p.set("y", fmt(y + shift(y)))

# ---------------------------------------------------------------- changed labels
cell[P + "18"].set("value", "matchEmbeddings() + routeCheck() + assignGlobalID()")
cell[P + "25"].set("value", "requestFullVideo(vehicleID, email?)")
cell[P + "28"].set("value", "videoReady(status, videoLink)")

# ---------------------------------------------------------------- new elements
HEAD = cell[P + "7"].get("style")
LIFE = cell[P + "14"].get("style")
MSG = cell[P + "15"].get("style")
SELF = cell[P + "26"].get("style")
ACT = cell[P + "33"].get("style")
RET = "dashed=1;endArrow=open;endFill=0;startArrow=none;strokeColor=#000000;fontSize=12;strokeWidth=3;"
FRAME = cell[P + "23"].get("style")
n = 0


def vertex(cid, value, x, y, w, h, style):
    el = ET.SubElement(root, "mxCell", {"id": cid, "parent": "1", "style": style, "value": value, "vertex": "1"})
    ET.SubElement(el, "mxGeometry", {"x": fmt(x), "y": fmt(y), "width": fmt(w), "height": fmt(h), "as": "geometry"})


def message(value, x1, x2, y, style=MSG):
    global n
    n += 1
    el = ET.SubElement(root, "mxCell", {"id": f"seq-upd-{n}", "parent": "1", "style": style, "value": value, "edge": "1"})
    g = ET.SubElement(el, "mxGeometry", {"relative": "1", "as": "geometry"})
    ET.SubElement(g, "mxPoint", {"x": fmt(x1), "y": fmt(y), "as": "sourcePoint"})
    ET.SubElement(g, "mxPoint", {"x": fmt(x2), "y": fmt(y), "as": "targetPoint"})


OP, UI, SW, RE, OUT, DB = 70, 900, 730, 560, 1070, 1240

# Database lifeline (new participant)
vertex("seq-upd-db", '<font style="font-size: 14px;">Database</font>', 1170, 20, 140, 36, HEAD)
life = ET.SubElement(root, "mxCell", {"id": "seq-upd-dbline", "parent": "1", "style": LIFE, "value": "", "edge": "1"})
lg = ET.SubElement(life, "mxGeometry", {"relative": "1", "as": "geometry"})
ET.SubElement(lg, "mxPoint", {"x": "1240", "y": "56", "as": "sourcePoint"})
ET.SubElement(lg, "mxPoint", {"x": "1240", "y": "960", "as": "targetPoint"})

# 1) operator picks the vehicle to follow -> switching engine follows it
vertex("seq-upd-act-ui", "", UI - 6, 72, 12, 48, ACT)
message("selectVehicle(vehicleID)", OP, UI, 80)
message("followVehicle(vehicleID)", UI, SW, 112)

# 2) Re-ID stores what it learned
vertex("seq-upd-act-db1", "", DB - 6, 372, 12, 20, ACT)
message("storeEmbedding() + saveSighting()", RE, DB, 382)

# 3) journey video is built from the clips stored in the database
vertex("seq-upd-act-db2", "", DB - 6, 718, 12, 44, ACT)
message("collectClips(vehicleID)", OUT, DB, 725)
message("clipList", DB, OUT, 755, RET)

# 4) email only when an address was given
vertex("seq-upd-opt", '<font style="font-size: 12px;">opt [email given]</font>', 995, 826, 230, 52, FRAME)

ET.indent(tree, "  ")
out = HERE / "sequence_updated.drawio"
tree.write(out, encoding="utf-8", xml_declaration=False)
print("saved", out.name)
