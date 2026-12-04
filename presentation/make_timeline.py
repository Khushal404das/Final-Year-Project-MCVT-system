"""Draw the project timeline as timeline.png: tasks as rounded bars on a month axis
(FYP-I M1-M4, FYP-II M1-M5). GPU training removed; email delivery shown as in progress."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle
from pathlib import Path

BLUE, ORANGE, AXIS, TXT = "#0066CC", "#FF6600", "#333333", "#222222"
months = ["Feb", "Mar", "Apr", "May", "Sep", "Oct", "Nov", "Dec"]
D, P = BLUE, ORANGE
# (task, [(start month index, end month index inclusive, colour), ...])
rows = [
    ("Requirements & SRS",             [(0, 0, D)]),
    ("System design & diagrams",       [(1, 2, D)]),
    ("Dataset collection & labelling", [(2, 3, D)]),
    ("Detection + tracking",           [(3, 4, D)]),
    ("Re-ID",      [(4, 5, D), (6, 6, P)]),
    ("Switching & stitching",          [(5, 6, D)]),
    ("Dashboard",                      [(5, 6, D)]),
    ("Email delivery",                 [(6, 6, P)]),
    ("Final report & deployment",      [(7, 7, P)]),
]

LEFT = 4.6                      # space for task names
def mx(i):                      # x of the start of month i (small gap between FYP-I and FYP-II)
    return LEFT + i + (0.3 if i >= 4 else 0)

n = len(rows)
fig, ax = plt.subplots(figsize=(12, 6.4), dpi=200)
END = mx(7) + 1
ax.set_xlim(0, END + 0.35); ax.set_ylim(-1.6, n + 2.1); ax.axis("off")
F = dict(fontfamily="DejaVu Sans", color=TXT)

# phase labels with brackets
for a, b, name in ((0, 3, "FYP-I"), (4, 7, "FYP-II")):
    x0, x1 = mx(a) + 0.05, mx(b) + 0.95
    ax.plot([x0, x0, x1, x1], [n + 1.25, n + 1.4, n + 1.4, n + 1.25], color=AXIS, lw=1.6)
    ax.text((x0 + x1) / 2, n + 1.55, name, ha="center", va="bottom", fontsize=15, fontweight="bold", **F)

# time axis (arrow) with month ticks, top
ya = n + 0.55
ax.annotate("", xy=(END + 0.3, ya), xytext=(mx(0) - 0.1, ya),
            arrowprops=dict(arrowstyle="-|>", color=AXIS, lw=2.2, mutation_scale=18))
for i, m in enumerate(months):
    cxm = mx(i) + 0.5
    ax.plot([cxm], [ya], "o", color=AXIS, markersize=7, zorder=3)
    ax.text(cxm, ya + 0.15, m, ha="center", va="bottom", fontsize=12, **F)
    ax.plot([cxm, cxm], [ya - 0.1, -0.45], color="#cccccc", lw=0.8, ls=(0, (3, 3)), zorder=0)

# task bars
for r, (name, spans) in enumerate(rows):
    y = n - 1 - r + 0.0
    ax.text(LEFT - 0.25, y, name, ha="right", va="center", fontsize=13, **F)
    for a, b, col in spans:
        x0, x1 = mx(a) + 0.08, mx(b) + 0.92
        ax.add_patch(FancyBboxPatch((x0, y - 0.24), x1 - x0, 0.48,
                                    boxstyle="round,pad=0,rounding_size=0.22",
                                    facecolor=col, edgecolor="none", zorder=2))

# legend
ly = -1.05
for x, col, txt in ((mx(2), BLUE, "done"), (mx(4) + 0.2, ORANGE, "in progress / planned")):
    ax.add_patch(FancyBboxPatch((x, ly - 0.17), 0.7, 0.34, boxstyle="round,pad=0,rounding_size=0.15",
                                facecolor=col, edgecolor="none"))
    ax.text(x + 0.9, ly, txt, va="center", fontsize=13, **F)

out = Path(__file__).with_name("timeline.png")
fig.savefig(out, bbox_inches="tight", pad_inches=0.1, facecolor="white")
print("saved", out)
