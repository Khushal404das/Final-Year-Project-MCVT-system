"""Build FYP_Presentation_extended.tex = the original deck, unchanged, except that the
'Dataset Challenges' slide (with its \\section{Challenges}) is replaced by the new CLO slides."""

from pathlib import Path

here = Path(__file__).resolve().parent
orig = (here / "original_from_chat.tex").read_text(encoding="utf-8")
new = (here / "new_clo_slides.tex").read_text(encoding="utf-8")

start = orig.index("%==================== CHALLENGES ====================%")
end = orig.index("%------------------ Thank You ------------------%")
removed = orig[start:end]
assert "Dataset Challenges" in removed and removed.count("\\begin{frame}") == 1

out = orig[:start] + new + orig[end:]

# check: everything except the replaced part is byte-for-byte the original
assert out.startswith(orig[:start]) and out.endswith(orig[end:])

# Fill "Actual Result" / "Pass / Fail" of the original test-case slides with the measured
# results (pytest run on the project, 9 Nov 2026). Only these cells change.
PASS = r"\textcolor{checkgreen}{\textbf{PASS}}"
ACTUAL = {
    "TC-VD-01": r"Car detected, confidence 0.97, bounding box 587 $\times$ 302 px.",
    "TC-VD-02": r"0 detections, no bounding boxes.",
    "TC-CS-01": r"Camera C2 selected (0.82 vs 0.55).",
    "TC-CS-04": r"C2 active (larger bbox), C1 suppressed; one feed, no duplicate.",
    "TC-RI-01": r"New ID VH-001 created, 1 embedding stored.",
    "TC-RI-03": r"Similarity 0.12 ($<$ 0.75); new ID VH-002 assigned.",
    "TC-VE-01": r"Order C1 $\rightarrow$ C2 $\rightarrow$ C3, duration 40.0 s, no errors.",
    "TC-VE-02": r"Only C2 (1080p) kept; output 8.0 s, no duplicate segment.",
}
TODO = "To be filled after execution"
parts = out.split("Test Case ID & ")
for i in range(1, len(parts)):
    tc = parts[i].split(" ")[0].strip()
    if tc in ACTUAL:
        p = parts[i]
        assert p.count(TODO) >= 2, tc
        p = p.replace(f"Actual Result & {TODO}", f"Actual Result & {ACTUAL[tc]}", 1)
        p = p.replace(f"Pass / Fail & {TODO}", f"Pass / Fail & {PASS}", 1)
        parts[i] = p
filled = "Test Case ID & ".join(parts)
assert TODO not in filled, "a test-case cell was not filled"
changed = [(a, b) for a, b in zip(out.splitlines(), filled.splitlines()) if a != b]
assert len(changed) == 16 and all(TODO in a for a, _ in changed)
assert len(out.splitlines()) == len(filled.splitlines())
out = filled
# pdfLaTeX (Overleaf default) has no definition for the two Unicode symbols the original uses
# (the check mark in \checkicon and the >= in TC-VD-01); define them so they print the same symbols.
FIX = ("\\usepackage{makecell}\n"
       "\\usepackage{amssymb}\n"
       "\\DeclareUnicodeCharacter{2713}{\\checkmark}\n"
       "\\DeclareUnicodeCharacter{2265}{\\ensuremath{\\geq}}\n")
assert out.count("\\usepackage{makecell}\n") == 1
out = out.replace("\\usepackage{makecell}\n", FIX, 1)
print("test-case cells filled:", len(changed), "(only 'To be filled after execution' lines changed)")
(here / "FYP_Presentation_extended.tex").write_text(out, encoding="utf-8")
print("removed slides: 1 (Dataset Challenges)")
print("original frames kept:", orig.count("\\begin{frame}") - 1,
      "| new frames added:", new.count("\\begin{frame}"),
      "| total:", out.count("\\begin{frame}"))
print("original text before / after the insert point unchanged: OK")
