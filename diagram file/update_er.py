"""Make ER_updated.drawio from ER.drawio so it matches the real database (mcvt/schema.sql).

Same drawing style (entity boxes, crow's-foot lines, 1 / N labels). Entity boxes that still exist
keep their cell ids; their attributes follow the real tables:
  CAMERA            -> cameras        (attributes updated)
  TRACK             -> SIGHTING       (sightings: one visit of a vehicle to one camera = its clip;
                                       the old TRACK and CLIP are one table now)
  VEHICLE           -> vehicles       (attributes updated, MergedInto self-relation)
  FEATURE_EMBEDDING -> embeddings     (belongs to the VEHICLE now, not to a track; + camera)
  VIDEO_REQUEST     -> jobs           (optional email; status / message / output video kept here)
Removed (no such table any more): CLIP (merged into SIGHTING), NOTIFICATION (result kept in VIDEO_REQUEST)
Added (new tables): USER, WS_TOKEN, SWITCH_EVENT, LOG
"""

import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
tree = ET.parse(HERE / "ER.drawio")
root = tree.getroot().find(".//root")
P = "8FRUbx71UWvdTxL9wxwY-"
cell = {c.get("id"): c for c in root.findall("mxCell")}

HEAD = cell[P + "2"].get("style")
BODY = cell[P + "3"].get("style")
GROUP = cell[P + "1"].get("style")
EDGE = "endArrow=ERmany;startArrow=ERone;strokeColor=#000000;strokeWidth=2;edgeStyle=orthogonalEdgeStyle;rounded=0;"
LABEL = "text;html=1;fontSize=12;strokeColor=none;fillColor=none;strokeWidth=2;align=center;verticalAlign=middle;labelBackgroundColor=#ffffff;"
LINE = 14

# ---------------------------------------------------------------- drop what no longer exists
keep_entities = {"1", "2", "3", "4", "5", "6", "7", "8", "9", "16", "17", "18", "43", "44", "45"}
for c in list(root.findall("mxCell")):
    cid = c.get("id")
    if cid.startswith(P) and cid[len(P):] not in keep_entities:
        root.remove(c)          # CLIP, NOTIFICATION, all old lines and 1/N labels (redrawn below)


def body(lines):
    return "<b>" + "<br>".join(lines) + "</b>"


def entity(group_id, head_id, body_id, title, lines, x, y, w):
    """Create or update an entity box (group = header + attribute body)."""
    h = 12 + LINE * len(lines)
    if group_id in cell and group_id.startswith(P):
        grp, hd, bd = cell[group_id], cell[head_id], cell[body_id]
    else:
        grp = ET.SubElement(root, "mxCell", {"id": group_id, "parent": "1", "style": GROUP, "value": "", "vertex": "1"})
        ET.SubElement(grp, "mxGeometry", {"as": "geometry"})
        hd = ET.SubElement(root, "mxCell", {"id": head_id, "parent": group_id, "style": HEAD, "vertex": "1"})
        ET.SubElement(hd, "mxGeometry", {"as": "geometry"})
        bd = ET.SubElement(root, "mxCell", {"id": body_id, "parent": group_id, "style": BODY, "vertex": "1"})
        ET.SubElement(bd, "mxGeometry", {"as": "geometry"})
    hd.set("value", f'<font style="font-size: 14px;">{title}</font>')
    bd.set("value", body(lines))
    g = grp.find("mxGeometry")
    g.attrib.update({"x": str(x), "y": str(y), "width": str(w), "height": str(28 + h)})
    hd.find("mxGeometry").attrib.update({"width": str(w), "height": "28"})
    bg = bd.find("mxGeometry")
    bg.attrib.update({"y": "28", "width": str(w), "height": str(h)})
    for k in ("x",):
        bg.attrib.pop(k, None)
    return group_id


S = "      "  # indent used in the original for non-key attributes
CAMERA = entity(P + "1", P + "2", P + "3", "CAMERA", [
    "PK  CameraID", S + "Name", S + "Source (file / RTSP)", S + "Width", S + "Height", S + "FPS",
    S + "ResolutionWeight", S + "Status", S + "SessionStart"], 50, 60, 185)
SIGHT = entity(P + "4", P + "5", P + "6", "SIGHTING (TRACK / CLIP)", [
    "PK  SightingID", "FK  VehicleID", "FK  CameraID", S + "LocalTrackID", S + "SessionID",
    S + "SourceVideo", S + "StartTime", S + "EndTime", S + "StartOffset", S + "EndOffset",
    S + "BestScore", S + "Frames", S + "Width", S + "Height", S + "BBoxData"], 330, 60, 215)
VEHICLE = entity(P + "7", P + "8", P + "9", "VEHICLE", [
    "PK  VehicleID (VH-...)", S + "Seq", S + "Type", S + "Color", S + "Motion", S + "FirstSeen", S + "LastSeen",
    S + "FirstCamera", S + "LastCamera", S + "ThumbPath", S + "EmbeddingCount", "FK  MergedInto"], 640, 60, 205)
EMB = entity(P + "16", P + "17", P + "18", "FEATURE_EMBEDDING", [
    "PK  EmbeddingID", "FK  VehicleID", "FK  CameraID", S + "FeatureVector (2048-d)", S + "Timestamp"],
    330, 430, 215)
REQ = entity(P + "43", P + "44", P + "45", "VIDEO_REQUEST", [
    "PK  RequestID", "FK  VehicleID", "FK  RequestedBy (UserID)", S + "RecipientEmail (optional)", S + "Status",
    S + "Message", S + "OutputVideoPath", S + "CreatedAt", S + "UpdatedAt"], 640, 430, 205)
SWITCH = entity("er-upd-sw", "er-upd-sw-h", "er-upd-sw-b", "SWITCH_EVENT", [
    "PK  SwitchID", "FK  VehicleID", "FK  FromCamera", "FK  ToCamera", S + "Reason", S + "Timestamp"],
    50, 430, 185)
USER = entity("er-upd-user", "er-upd-user-h", "er-upd-user-b", "USER", [
    "PK  UserID", S + "Username", S + "PasswordHash", S + "Role", S + "CreatedAt"], 940, 430, 185)
TOKEN = entity("er-upd-tok", "er-upd-tok-h", "er-upd-tok-b", "WS_TOKEN", [
    "PK  Token", "FK  UserID", S + "ExpiresAt"], 940, 640, 185)
LOG = entity("er-upd-log", "er-upd-log-h", "er-upd-log-b", "LOG", [
    "PK  LogID", S + "Timestamp", S + "Level", S + "Source", S + "Message"], 50, 640, 185)

# ---------------------------------------------------------------- relationships (1 -> N)
n = 0


def rel(one, many, exit_, entry, points=None, one_lbl="1", many_lbl="N"):
    global n
    n += 1
    eid = f"er-upd-e{n}"
    st = EDGE + (f"exitX={exit_[0]};exitY={exit_[1]};exitDx=0;exitDy=0;"
                 f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;")
    e = ET.SubElement(root, "mxCell", {"id": eid, "parent": "1", "style": st, "edge": "1",
                                       "source": one, "target": many, "value": ""})
    g = ET.SubElement(e, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(g, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})
    for txt, pos in ((one_lbl, -0.75), (many_lbl, 0.75)):   # cardinality next to each end
        lb = ET.SubElement(root, "mxCell", {"id": f"{eid}-{txt}{'s' if pos < 0 else 't'}", "parent": eid,
                                            "style": LABEL, "value": txt, "vertex": "1", "connectable": "0"})
        lg = ET.SubElement(lb, "mxGeometry", {"x": str(pos), "relative": "1", "as": "geometry"})
        ET.SubElement(lg, "mxPoint", {"x": "10", "y": "-10", "as": "offset"})


rel(CAMERA, SIGHT, (1, 0.35), (0, 0.232))                                # camera has many sightings
rel(VEHICLE, SIGHT, (0, 0.35), (1, 0.291))                               # vehicle has many sightings
rel(VEHICLE, EMB, (0.25, 1), (0.75, 0), points=[(691, 380), (491, 380)])  # vehicle has many feature vectors
rel(CAMERA, EMB, (1, 0.85), (0.25, 0), points=[(285, 201), (285, 395), (384, 395)])  # captured on a camera
rel(CAMERA, SWITCH, (0.5, 1), (0.5, 0))                                  # switches from / to a camera
rel(VEHICLE, SWITCH, (0.1, 1), (0.8, 0), points=[(661, 365), (198, 365)])  # switches of a followed vehicle
rel(VEHICLE, REQ, (0.75, 1), (0.75, 0))                                  # journey videos of a vehicle
rel(USER, REQ, (0, 0.3), (1, 0.2))                                       # operator who requested it
rel(USER, TOKEN, (0.5, 1), (0.5, 0))                                     # live-link tokens of a user
rel(VEHICLE, VEHICLE, (1, 0.25), (1, 0.75), points=[(885, 112), (885, 216)],
    one_lbl="1", many_lbl="N  merged into")                              # merged duplicate ids

ET.indent(tree, "  ")
out = HERE / "ER_updated.drawio"
tree.write(out, encoding="utf-8", xml_declaration=False)
print("saved", out.name)
