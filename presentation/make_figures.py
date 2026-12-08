"""Figures for the CLO slides, from the project's measured results.

  detector_results.png  YOLOv8n detector before / after fine-tuning (Kaggle T4, held-out frames)
  reid_results.png      cross-camera rank-1: previous ResNet vs RNN-trained ResNet vs GRU
  camera_grid.jpg       the six cameras with the shared 08:00:00-based clock (old timestamp covered)

Run:  python make_figures.py   (from D:\\MCVT-system\\presentation)
"""

import json
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "mcvt"
BLUE, ORANGE, GREY = "#0066CC", "#FF6600", "#9AA4AF"


def detector():
    m = json.loads((ROOT / "storage/training/detector_kaggle/output/detector_metrics.json").read_text())
    old, new = m["current yolov8n_mcvt.pt"], m["new yolov8n_mcvt_v2.pt"]
    keys = [("recall", "Recall"), ("small_recall", "Small vehicles\nrecall"), ("arrival_recall", "Arriving cars\nrecall"),
            ("precision", "Precision"), ("mAP50", "mAP@0.5"), ("mAP50_95", "mAP@0.5:0.95")]
    x = np.arange(len(keys))
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
    b1 = ax.bar(x - 0.2, [old[k] * 100 for k, _ in keys], 0.4, label="Before (CPU, 4 epochs)", color=GREY)
    b2 = ax.bar(x + 0.2, [new[k] * 100 for k, _ in keys], 0.4, label="After (Kaggle T4, 150 epochs)", color=BLUE)
    for bars in (b1, b2):
        for r in bars:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 1, f"{r.get_height():.0f}", ha="center", fontsize=9)
    ax.set_xticks(x, [n for _, n in keys], fontsize=9)
    ax.set_ylim(0, 108)
    ax.set_ylabel("%")
    ax.set_title("YOLOv8n vehicle detector - held-out frames of our 6 cameras (conf 0.50, 640 px)", fontsize=11)
    ax.legend(loc="lower right", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(HERE / "detector_results.png")
    plt.close(fig)


def reid():
    cases = ["1 crop", "1 crop\n(far away)", "2 crops", "2 crops\n(first far)", "4 crops"]
    prev = [63.6, 43.2, 75.0, 63.6, 86.4]
    rnn_avg = [68.2, 63.6, 77.3, 75.0, 90.9]
    gru = [54.5, 40.9, 72.7, 72.7, 90.9]
    x = np.arange(len(cases))
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
    for off, vals, lab, col in ((-0.27, prev, "Previous ResNet-IBN (average)", GREY),
                                (0.0, rnn_avg, "RNN-trained ResNet-IBN (average) - in use", BLUE),
                                (0.27, gru, "RNN-trained ResNet-IBN + GRU", ORANGE)):
        bars = ax.bar(x + off, vals, 0.27, label=lab, color=col)
        for r in bars:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 1, f"{r.get_height():.0f}", ha="center", fontsize=8)
    ax.set_xticks(x, cases, fontsize=9)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Cross-camera rank-1 (%)")
    ax.set_title("Re-identification - test tracks never trained on (44 cross-camera queries)", fontsize=11)
    ax.legend(loc="upper left", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(HERE / "reid_results.png")
    plt.close(fig)


def camera_grid():
    sys.path.insert(0, str(ROOT / "engine"))
    from mcvt.camera import CameraStream
    from mcvt.config import load_config
    from mcvt.pipeline import stamp_clock

    cfg = load_config(str(ROOT / "config.yaml"))
    tiles = []
    for spec in cfg.camera_specs():
        cam = CameraStream.__new__(CameraStream)
        cam.spec = spec
        cam.offset0 = float(spec.extra.get("analysis_start_seconds", 0.0))
        cam.clock_start = spec.extra.get("clock_start")
        cam.timestamp_mask = spec.extra.get("timestamp_mask")
        cap = cv2.VideoCapture(spec.analysis_source or spec.source)
        off = cam.offset0 + 125.0
        cap.set(cv2.CAP_PROP_POS_MSEC, off * 1000)
        ok, f = cap.read()
        if not ok:
            continue
        f = stamp_clock(cv2.resize(f, (640, 360)), cam, off)
        cv2.putText(f, spec.id, (560, 345), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 255), 2, cv2.LINE_AA)
        tiles.append(f)
    while len(tiles) < 6:
        tiles.append(np.zeros((360, 640, 3), np.uint8))
    sheet = np.vstack([np.hstack(tiles[:3]), np.hstack(tiles[3:6])])
    ok, buf = cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    (HERE / "camera_grid.jpg").write_bytes(buf.tobytes())


if __name__ == "__main__":
    detector()
    reid()
    camera_grid()
    print("figures written to", HERE)
