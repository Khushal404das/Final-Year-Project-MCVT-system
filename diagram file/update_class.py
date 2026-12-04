"""Make classDiagramFinal_updated.drawio from classDiagramFinal.drawio so it matches the code
(mcvt/engine/mcvt/*.py and the dashboard web/public/assets/app.js).

Every class box keeps its place, its cell ids and all its relationship lines; its name and
members now follow the real class. Design name -> real class:
  Camera -> CameraStream            Frame -> FramePacket           Vehicle Detector -> VehicleDetector
  Bounding Box -> Detection         Tracker -> CameraTracker       Feature Extractor -> FeatureExtractor
  ReID Matcher -> CrossCameraMatcher  Vehicle -> VehicleLive      Camera Scorer -> OverlapDetection (+ camera_score)
  Camera Switcher -> CameraSwitchingEngine  Live View UI -> Dashboard (app.js)
  Clip Storage -> Database (SQLite)  Video Stitcher -> VideoStitcher  Email Delivery -> EmailService
New classes: JourneyWorker (builds + emails journey videos), Bridge (engine <-> WebSocket hub).
"""

import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
tree = ET.parse(HERE / "classDiagramFinal.drawio")
root = tree.getroot().find(".//root")
P = "x3swzGPuUjWLbwiIGflP-"
cell = {c.get("id"): c for c in root.findall("mxCell")}

FONT, LINE_H, CHAR_W = 12, 15, 8.2          # 12 px bold Verdana


def text(lines):
    return f'<b><font style="font-size: {FONT}px;">' + "<br>".join(escape(l) for l in lines) + "</font></b>"


def need_width(name, lines):
    return max(len(name) * 10.5 + 30, max(len(l) for l in lines) * CHAR_W + 14)


def set_geo(cid, x, y, w, h):
    g = cell[cid].find("mxGeometry")
    for k, v in (("x", x), ("y", y), ("width", w), ("height", h)):
        g.set(k, f"{v:g}")


def fill(k, name, attrs, methods, x=None, y=None, w=None):
    """Class k = swimlane P+k, attributes P+(k+1), divider P+(k+2), methods P+(k+3)."""
    sw = cell[P + str(k)]
    g = sw.find("mxGeometry")
    x = float(g.get("x")) if x is None else x
    y = float(g.get("y")) if y is None else y
    w = max(float(g.get("width")) if w is None else w, need_width(name, attrs + methods))
    ha, hm = 8 + LINE_H * len(attrs), 8 + LINE_H * len(methods)
    sw.set("value", name)
    cell[P + str(k + 1)].set("value", text(attrs))
    cell[P + str(k + 3)].set("value", text(methods))
    set_geo(P + str(k), x, y, w, 26 + ha + 8 + hm + 6)
    set_geo(P + str(k + 1), x, y + 26, w, ha)
    set_geo(P + str(k + 2), x, y + 26 + ha, w, 8)
    set_geo(P + str(k + 3), x, y + 26 + ha + 8, w, hm)


# ---------------------------------------------------------------- existing classes -> real classes
fill(1, "CameraStream", [
    "- id: str", "- name: str", "- source: str (file / RTSP)", "- width, height: int", "- fps: float",
    "- resolutionWeight: float", "- status: str", "- clockStart: float"], [
    "+ start(): void", "+ stop(): void", "+ latest(): FramePacket", "+ probe(): bool", "+ clockAt(offset): float"])
fill(5, "FramePacket", [
    "- cameraId: str", "- frame: ndarray", "- frameIndex: int", "- offset: float", "- ts: float",
    "- motion: ndarray"], ["(data class - no methods)"])
fill(9, "VehicleDetector", [
    "- model: YOLOv8n (fine-tuned)", "- confidence: float", "- classIds: List[int]", "- imgsz: int",
    "- nmsIou: float", "- device: str"], [
    "+ detect(frame): List[Detection]", "+ detectBatch(frames): List"])
fill(13, "Detection", [
    "- x1, y1, x2, y2: float", "- label: str", "- confidence: float"], [
    "+ area(): float", "+ ltwh(): List[float]"])
fill(17, "CameraTracker", [
    "- cameraId: str", "- maxAge: int", "- nInit: int", "- deepSort: DeepSort (Kalman + Hungarian)",
    "- alive: Set[str]"], [
    "+ update(dets, embeds, shape): (tracks, removed)", "+ delete(trackId): void"])
fill(21, "FeatureExtractor", [
    "- model: ResNet50-IBN", "- inputSize: (256, 256)", "- device: str", "- dim: int (2048)",
    "- adapter: ReIDAdapter"], [
    "+ extractFeatures(crops): ndarray", "+ colorHistogram(crop): ndarray"])
fill(29, "CrossCameraMatcher", [
    "- threshold: float (0.64)", "- gallery: Dict[gid, vectors]", "- route: List[cameraId]",
    "- routeMaxSeconds: float", "- overlaps: Set[cameraPair]", "- followed: Set[gid]", "- db: Database"], [
    "+ matchAcrossCameras(track): MatchResult", "+ computeCosineSimilarity(a, b): float",
    "+ newVehicle(track): MatchResult", "+ routeCandidate(track, now)", "+ linkOverlap(track, gid)",
    "+ merge(src, dst): void", "+ release(gid, camera, track): void"])
fill(33, "VehicleLive", [
    "- gid: str (VH-...)", "- firstSeen, lastSeen: float", "- labels, colors: VoteBox",
    "- camerasSeen: Dict[camera, time]", "- now: Dict[camera, box]", "- primary: str", "- moving: bool",
    "- searchFrom: str"], ["(data class - updated by the Pipeline)"])
fill(25, "OverlapDetection", [
    "- cameraId: str", "- bboxArea: float", "- frameArea: float", "- resolutionWeight: float"], [
    "+ score(): float", "  = camera_score(bboxArea, frameArea,", "    resolutionWeight)",
    "  = bboxArea / frameArea x weight"])
fill(37, "CameraSwitchingEngine", [
    "- active: str", "- hysteresis: float (0.15)", "- bufferFrames: int (5)", "- fallbackFrames: int (3)",
    "- belief: Dict (DBN)", "- stay: float (0.85)"], [
    "+ selectBestCamera(scores): str", "+ update(scores): SwitchDecision", "+ setActive(camera): void",
    "+ handleOverlapZone(dets) (static)"])
fill(41, "Dashboard (app.js)", [
    "- follow: gid", "- mode: grid | focus", "- autoSwitch: bool", "- mainCam: str", "- manualCam: str",
    "- vehicles: Map[gid, vehicle]"], [
    "+ track(gid): void", "+ chooseMain(): void", "+ startReplay(): void", "+ renderGallery(): void",
    "+ onSwitch(msg): void"])
fill(45, "Database", [
    "- path: Path (mcvt.sqlite)", "- conn: sqlite3 (WAL)", "- lock: RLock"], [
    "+ addEmbeddings(rows): void", "+ loadGallery(since, n): Dict", "+ mergeVehicle(src, dst): void",
    "+ claimJob(): Row", "+ updateJob(id, status, msg): void", "+ query(sql, params): List[Row]"])
fill(49, "VideoStitcher", [
    "- ffmpeg: str", "- width, height: int (1280x720)", "- fps: int", "- crf: int", "- minSegment: float",
    "- clips: List[Clip]", "- masks: Dict"], [
    "+ addClip(clip): void", "+ ordered(): List[Clip]", "+ deduplicateOverlaps(): List[Segment]",
    "+ stitch(output): StitchResult"])
fill(53, "EmailService", [
    "- host: str", "- port: int", "- username, password (.env)", "- sender: str", "- recipient: str (optional)",
    "- attachment: Path", "- lastError: str"], [
    "+ fromConfig(cfg): EmailService", "+ attachVideo(path): bool", "+ sendEmail(recipient, subject, body): bool"])

# lines that started at a fixed point: attach them to their class so they follow its new size
for eid, src in (("XbX4xRWpYHzu22PNckVx-14", P + "9"), ("XbX4xRWpYHzu22PNckVx-17", P + "37"),
                 ("XbX4xRWpYHzu22PNckVx-18", P + "37")):
    e = next(c for c in root.findall("mxCell") if c.get("id") == eid)
    e.set("source", src)
    for p in list(e.find("mxGeometry")):
        if p.get("as") == "sourcePoint":
            e.find("mxGeometry").remove(p)

# ---------------------------------------------------------------- new classes
SW, TXT, LINE = cell[P + "1"].get("style"), cell[P + "2"].get("style"), cell[P + "3"].get("style")


def new_class(k, name, attrs, methods, x, y):
    for i, st in enumerate((SW, TXT, LINE, TXT)):
        el = ET.SubElement(root, "mxCell", {"id": P + str(k + i), "parent": "1", "style": st, "value": "",
                                            "vertex": "1"})
        ET.SubElement(el, "mxGeometry", {"as": "geometry"})
        cell[P + str(k + i)] = el
    fill(k, name, attrs, methods, x, y, 0)


new_class(900, "JourneyWorker (thread)", [
    "- db: Database", "- bridge: Bridge", "- outDir: Path (storage/journeys)"], [
    "+ run(): void", "+ process(job): void"], 880, 1190)
new_class(910, "Bridge", [
    "- url: str (ws://...:8090)", "- connected: bool", "- events: deque", "- frames: Dict[camera, jpeg]"], [
    "+ start(): void", "+ sendEvent(payload): void", "+ sendFrame(camera, header, jpeg): void",
    "+ onCommand(msg) (callback)"], 331, 1190)

DEP = ("html=1;verticalAlign=bottom;labelBackgroundColor=none;endArrow=block;endFill=1;dashed=1;rounded=0;"
       "fontStyle=0;strokeWidth=3;edgeStyle=orthogonalEdgeStyle;")
n = 0


def uses(src, dst, exit_, entry, points=()):
    global n
    n += 1
    st = DEP + (f"exitX={exit_[0]};exitY={exit_[1]};exitDx=0;exitDy=0;"
                f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;")
    el = ET.SubElement(root, "mxCell", {"id": f"cls-upd-e{n}", "parent": "1", "style": st, "edge": "1",
                                        "source": src, "target": dst, "value": ""})
    g = ET.SubElement(el, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(g, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": f"{x:g}", "y": f"{y:g}"})


def box(k):
    g = cell[P + str(k)].find("mxGeometry")
    return [float(g.get(a)) for a in ("x", "y", "width", "height")]


jw, br, st_, em, db, ui = box(900), box(910), box(49), box(53), box(45), box(41)
# JourneyWorker uses VideoStitcher (up), EmailService (right then up), Database (left, up the gap), Bridge (left)
uses(P + "900", P + "49", (0.75, 0), ((jw[0] + 0.75 * jw[2] - st_[0]) / st_[2], 1))
uses(P + "900", P + "53", (1, 0.3), (0.4, 1), [(em[0] + 0.4 * em[2], jw[1] + 0.3 * jw[3])])
uses(P + "900", P + "45", (0, 0.75), (0.15, 1),
     [(705, jw[1] + 0.75 * jw[3]), (705, 705), (db[0] + 0.15 * db[2], 705)])
uses(P + "900", P + "910", (0, 0.3), (1, (jw[1] + 0.3 * jw[3] - br[1]) / br[3]))
# Bridge pushes frames and events to the Dashboard
uses(P + "910", P + "41", (0.45, 0), ((br[0] + 0.45 * br[2] - ui[0]) / ui[2], 1))

ET.indent(tree, "  ")
out = HERE / "classDiagramFinal_updated.drawio"
tree.write(out, encoding="utf-8", xml_declaration=False)
print("saved", out.name)
for k, nm in ((1, "Camera"), (5, "Frame"), (9, "Det"), (13, "BBox"), (17, "Tracker"), (21, "FE"), (25, "Scorer"),
              (29, "ReID"), (33, "Vehicle"), (37, "Switch"), (41, "UI"), (45, "DB"), (49, "Stitch"), (53, "Email"),
              (900, "Worker"), (910, "Bridge")):
    print(nm, [round(v) for v in box(k)])
