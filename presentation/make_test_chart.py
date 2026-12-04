"""Draw test_results.png (pass / expected-fail per module) from test_report.xml (pytest --junitxml)."""

import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
MODULES = OrderedDict([
    ("test_detection", "Vehicle detection"),
    ("test_switching", "Camera switching"),
    ("test_reid", "Re-ID matching"),
    ("test_id_rule", "ID rule (cosine)"),
    ("test_handoff", "Camera hand-off"),
    ("test_attributes", "Colour / type check"),
    ("test_flow", "Box following"),
    ("test_stitching_email", "Stitching & email"),
    ("test_database_jobs", "Database & jobs (new)"),
    ("test_config_tracking", "Config & tracking (new)"),
])

counts = {m: [0, 0, 0] for m in MODULES}  # passed, xfail, failed
total_time = 0.0
for tc in ET.parse(HERE / "test_report.xml").getroot().iter("testcase"):
    mod = tc.get("classname", "").split(".")[-1]
    if mod not in counts:
        continue
    total_time += float(tc.get("time", 0))
    if tc.find("failure") is not None or tc.find("error") is not None:
        counts[mod][2] += 1
    elif tc.find("skipped") is not None:
        counts[mod][1] += 1          # xfail is reported as skipped
    else:
        counts[mod][0] += 1

labels = list(MODULES.values())[::-1]
passed = [counts[m][0] for m in MODULES][::-1]
xfail = [counts[m][1] for m in MODULES][::-1]
failed = [counts[m][2] for m in MODULES][::-1]
P, X, F = sum(passed), sum(xfail), sum(failed)

fig, ax = plt.subplots(figsize=(9, 4.6), dpi=170)
ax.barh(labels, passed, color="#009933", label=f"Passed ({P})")
ax.barh(labels, xfail, left=passed, color="#FF6600", label=f"Expected fail - needs GPU ({X})")
if F:
    ax.barh(labels, failed, left=[a + b for a, b in zip(passed, xfail)], color="#CC0000", label=f"Failed ({F})")
for i, (p, x) in enumerate(zip(passed, xfail)):
    ax.text(p + x + 0.15, i, f"{p}/{p + x + failed[i]}", va="center", fontsize=10, fontweight="bold")
ax.set_xlabel("Number of automated tests (pytest)")
ax.set_title(f"{P + X + F} automated tests run on the project: {P} passed, {X} expected fail, {F} failed",
             fontsize=12, fontweight="bold", color="#0066CC")
ax.spines[["top", "right"]].set_visible(False)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, frameon=False)
ax.set_xlim(0, max(a + b for a, b in zip(passed, xfail)) + 1.5)
fig.tight_layout()
fig.savefig(HERE / "test_results.png", facecolor="white")
print(f"passed {P}, xfail {X}, failed {F}; per module:", {MODULES[m]: c for m, c in counts.items()})
