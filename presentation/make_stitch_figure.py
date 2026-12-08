"""Build a journey video with the project's own stitcher and draw a slide figure from it.

- picks a recent vehicle seen on >= 3 cameras (or the one given: python make_stitch_figure.py VH-24847)
- stitches its clips exactly like the journey worker (no email, nothing written to the DB)
- saves stitch_journey.mp4 and stitching_figure.png (one frame per camera + timeline)
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "mcvt" / "engine"
sys.path.insert(0, str(ENGINE))

from mcvt.config import format_clock, load_config  # noqa: E402
from mcvt.jobs import collect_clips  # noqa: E402
from mcvt.stitcher import VideoStitcher  # noqa: E402

cfg = load_config()


class RODB:
    """Read-only access to the project database (what collect_clips needs)."""

    def __init__(self, path):
        self.c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.c.row_factory = sqlite3.Row

    def query(self, sql, p=()):
        return self.c.execute(sql, tuple(p)).fetchall()

    def one(self, sql, p=()):
        return self.c.execute(sql, tuple(p)).fetchone()


db = RODB(cfg.path("paths.storage") / "mcvt.sqlite")


def pick_vehicle() -> str:
    rows = db.query("""
        SELECT s.gid, COUNT(DISTINCT s.camera_id) AS ncam, COUNT(*) AS n, MAX(s.end_ts) AS last
        FROM sightings s JOIN vehicles v ON v.gid = s.gid
        WHERE v.merged_into IS NULL AND s.start_clock IS NOT NULL
          AND s.end_clock >= s.start_clock AND s.end_ts - s.start_ts BETWEEN 1 AND 60
        GROUP BY s.gid HAVING ncam >= 3 AND n <= 6
        ORDER BY ncam DESC, last DESC LIMIT 10""")
    if not rows:
        sys.exit("no vehicle seen on 3+ cameras yet - let the engine run longer")
    for r in rows:
        print(f"  candidate {r['gid']}: {r['ncam']} cameras, {r['n']} clips")
    return rows[0]["gid"]


gid = sys.argv[1] if len(sys.argv) > 1 else pick_vehicle()
clips = collect_clips(db, gid, float(cfg.get("stitching.clip_padding", 1.0)),
                      float(cfg.get("stitching.max_clip_seconds", 90)))
print(f"{gid}: {len(clips)} clips -> " + " -> ".join(c.camera_id for c in clips))

st = VideoStitcher(cfg.get("stitching.ffmpeg", "auto"), cfg.get("stitching.output_width", 1280),
                   cfg.get("stitching.output_height", 720), cfg.get("stitching.fps", 15),
                   cfg.get("stitching.crf", 27), cfg.get("stitching.preset", "veryfast"),
                   cfg.get("stitching.min_segment_seconds", 0.5), cfg.get("stitching.label_clips", True))
st.masks = {cid: [float(v) for v in ov["timestamp_mask"]]
            for cid, ov in (cfg.get("cameras.overrides") or {}).items()
            if isinstance(ov, dict) and ov.get("timestamp_mask")}
for c in clips:
    st.addClip(c)
out = HERE / "stitch_journey.mp4"
res = st.stitch(out)
if not res.ok:
    sys.exit("stitching failed: " + res.message)
print(f"stitched {res.duration:.1f} s, {len(res.segments)} segments -> {out.name}")

# ---- shared-clock time of each segment: wall time -> clock via the sighting it came from
sight = db.query("SELECT camera_id, start_ts, start_clock FROM sightings WHERE gid=? AND start_clock IS NOT NULL", (gid,))


def to_clock(cam, ts):
    rows = [r for r in sight if r["camera_id"] == cam]
    if not rows:
        return None
    r = min(rows, key=lambda r: abs(r["start_ts"] - ts))
    return r["start_clock"] + (ts - r["start_ts"])


clock = [(to_clock(s.clip.camera_id, s.start_ts), to_clock(s.clip.camera_id, s.end_ts)) for s in res.segments]

# ---- one frame from the middle of every segment (boundaries scaled to the real video length)
cap = cv2.VideoCapture(str(out))
nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
total = sum(s.duration for s in res.segments)
t0, frames, spans = 0.0, [], []
for s in res.segments:
    idx = int((t0 + s.duration / 2) / total * nframes)
    cap.set(cv2.CAP_PROP_POS_FRAMES, min(idx, nframes - 2))
    ok, fr = cap.read()
    frames.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB) if ok else None)
    spans.append((t0, s.duration, s.clip.camera_id))
    t0 += s.duration
cap.release()

PALETTE = ["#0066CC", "#FF6600", "#009933", "#8E44AD", "#C0392B", "#16A085"]
CAMCOL = {c: PALETTE[k % len(PALETTE)] for k, c in enumerate(dict.fromkeys(s[2] for s in spans))}
n = len(frames)
fig = plt.figure(figsize=(4.2 * n, 4.6), dpi=150)
gs = fig.add_gridspec(2, n, height_ratios=[4, 0.8], hspace=0.12, wspace=0.05)
for i, (fr, (start, dur, cam)) in enumerate(zip(frames, spans)):
    ax = fig.add_subplot(gs[0, i])
    if fr is not None:
        ax.imshow(fr)
    ax.set_xticks([]), ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_edgecolor(CAMCOL[cam]), sp.set_linewidth(4)
    c = clock[i]
    when = f"{format_clock(c[0])} - {format_clock(c[1])}" if c[0] is not None else ""
    ax.set_title(f"{i + 1}. Camera {cam}\n{when}", fontsize=13, fontweight="bold",
                 color=CAMCOL[cam])
tl = fig.add_subplot(gs[1, :])
for i, (start, dur, cam) in enumerate(spans):
    tl.barh(0, dur, left=start, color=CAMCOL[cam], edgecolor="white", height=0.6)
    tl.text(start + dur / 2, 0, cam, ha="center", va="center", color="white", fontsize=12, fontweight="bold")
tl.set_xlim(0, t0), tl.set_yticks([])
tl.set_xlabel(f"Stitched journey video of {gid}: {t0:.0f} s, one clip per instant, in time order", fontsize=12)
for sp in ("top", "right", "left"):
    tl.spines[sp].set_visible(False)
fig.savefig(HERE / "stitching_figure.png", bbox_inches="tight", facecolor="white")
print("saved stitching_figure.png")
