"""Build the container's configuration from environment variables.

Runs once when the container starts (docker/entrypoint.sh). It never touches the university
MediaMTX server; it only writes this container's own config files:

* /app/config.container.yaml  - read by the AI engine: the university cameras as RTSP sources
* /app/config.yaml            - read by the PHP web app & hub: listen on all interfaces inside Docker

Environment variables
  MCVT_CAMERAS        required  camera id = MediaMTX path, comma separated
                                e.g.  C11=gate_1,C21=gate_2,C31=entrance
  MCVT_STREAM_BASE    optional  default rtsp://mediamtx_nuces_cctv:8554
                                (the MediaMTX container name on the shared Docker network)
  MCVT_STREAM_TOKEN   required  NUtomate MediaMTX token, appended as ?token=... to every stream
  MCVT_ROUTE          optional  driving route in camera order, e.g. C11,C21,C31 (empty = no route rule)
  MCVT_OVERLAPS       optional  camera pairs watching the same place, e.g. C11:C21,C41:C51
  MCVT_LOAD_GALLERY   optional  true/false (default true for live CCTV so IDs persist across restarts)
  MCVT_WS_PUBLIC_URL  optional  browser WebSocket URL if behind a reverse proxy or custom host
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import yaml

APP = Path(__file__).resolve().parents[1]
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
PATH_RE = re.compile(r"^[A-Za-z0-9_./-]{1,128}$")


def fail(msg: str) -> None:
    sys.stderr.write(f"[make_config] {msg}\n")
    sys.exit(1)


def parse_cameras(raw: str) -> list[tuple[str, str]]:
    cams = []
    for item in [x.strip() for x in raw.split(",") if x.strip()]:
        if "=" not in item:
            fail(f"MCVT_CAMERAS entry '{item}' must look like ID=path")
        cam_id, path = (s.strip() for s in item.split("=", 1))
        if not ID_RE.match(cam_id) or not PATH_RE.match(path) or ".." in path:
            fail(f"invalid camera entry '{item}'")
        cams.append((cam_id, path.strip("/")))
    if not cams:
        fail("MCVT_CAMERAS is empty: list the university MediaMTX paths, e.g. C11=gate_1,C21=gate_2")
    return cams


def parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def main() -> None:
    cams = parse_cameras(os.environ.get("MCVT_CAMERAS", ""))
    token = os.environ.get("MCVT_STREAM_TOKEN", "").strip()
    if not token:
        fail("MCVT_STREAM_TOKEN is not set (the NUtomate MediaMTX token)")
    base = os.environ.get("MCVT_STREAM_BASE", "rtsp://mediamtx_nuces_cctv:8554").rstrip("/")
    ids = {c for c, _ in cams}

    cfg_path = APP / "config.yaml"
    orig_path = APP / "config.yaml.orig"
    if not orig_path.exists():
        shutil.copy2(cfg_path, orig_path)

    data = yaml.safe_load(orig_path.read_text(encoding="utf-8")) or {}
    cam_cfg = data.setdefault("cameras", {})
    cam_cfg["discover"] = {}                      # no local video files
    cam_cfg["sources"] = [{"id": cid, "name": cid, "source": f"{base}/{path}?token={quote(token, safe='')}"}
                          for cid, path in cams]
    cam_cfg["overrides"] = {}                     # clock/mask overrides were for the recordings
    cam_cfg.setdefault("analysis", {})["enabled"] = False

    reid = data.setdefault("reid", {})
    route = [c.strip() for c in os.environ.get("MCVT_ROUTE", "").split(",") if c.strip()]
    bad = [c for c in route if c not in ids]
    if bad:
        fail(f"MCVT_ROUTE uses unknown camera ids: {bad}")
    reid["route"] = route
    overlaps = []
    for pair in [p.strip() for p in os.environ.get("MCVT_OVERLAPS", "").split(",") if p.strip()]:
        a, _, b = pair.partition(":")
        if a not in ids or b not in ids:
            fail(f"MCVT_OVERLAPS pair '{pair}' uses unknown camera ids")
        overlaps.append([a, b])
    reid["overlapping_cameras"] = overlaps
    reid["load_gallery_on_start"] = parse_bool(os.environ.get("MCVT_LOAD_GALLERY"), True)

    # Verify required model weights exist before launching the engine.
    for label, rel in (
        ("detection.model", data.get("detection", {}).get("model", "")),
        ("reid.weights", reid.get("weights", "")),
    ):
        if rel:
            p = Path(str(rel))
            full = p if p.is_absolute() else (APP / p)
            if not full.exists():
                fail(f"missing {label} at '{full}'. Place the weight file in ./models-host/ on the host.")

    public = os.environ.get("MCVT_WS_PUBLIC_URL", "").strip()
    server = data.setdefault("server", {})
    server["web_host"] = "0.0.0.0"
    if public:
        server["ws_public_url"] = public

    # Engine config: connects locally to the WebSocket hub inside the same container.
    engine_data = copy.deepcopy(data)
    engine_data.setdefault("server", {})["ws_host"] = "127.0.0.1"
    (APP / "config.container.yaml").write_text(yaml.safe_dump(engine_data, sort_keys=False), encoding="utf-8")

    # PHP web app + WebSocket hub config: binds on 0.0.0.0 and shares synced overrides/reid settings.
    web_data = copy.deepcopy(data)
    web_data.setdefault("server", {})["ws_host"] = "0.0.0.0"
    cfg_path.write_text(yaml.safe_dump(web_data, sort_keys=False), encoding="utf-8")

    print(f"[make_config] {len(cams)} university cameras from {base}: " + ", ".join(c for c, _ in cams))


if __name__ == "__main__":
    main()
