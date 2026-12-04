"""Build FYP_Presentation_new_only.tex: a complete deck that starts with the title slide and then
goes straight to the new (CLO) slides -- none of the earlier slides (Introduction .. Dataset).
Preamble, title slide and Thank You slide are taken unchanged from FYP_Presentation_extended.tex."""
from pathlib import Path

here = Path(__file__).resolve().parent
full = (here / "FYP_Presentation_extended.tex").read_text(encoding="utf-8")
new = (here / "new_clo_slides.tex").read_text(encoding="utf-8")

intro = full.index("%------------------ Introduction")
thanks = full.index("%------------------ Thank You")
head, tail = full[:intro], full[thanks:]
assert head.count("\\begin{frame}") == 1 and "\\titlepage" in head
assert tail.count("\\begin{frame}") == 1 and tail.rstrip().endswith("\\end{document}")

out = head + new.rstrip() + "\n\n" + tail
(here / "FYP_Presentation_new_only.tex").write_text(out, encoding="utf-8")
print("frames: title 1 + new", new.count("\\begin{frame}"), "+ thank you 1 =", out.count("\\begin{frame}"))
print("lines:", len(out.splitlines()))
