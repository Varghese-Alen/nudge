"""Makes the factory files.   KiCad-python fab.py <kicad folder> <fab folder> <kicad-cli>"""
import csv
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from parts import NAME, NOT_A_PART, NOT_FITTED, PARTS

KICAD, FAB, CLI = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
PCB, SCH = str(KICAD / f"{NAME}.kicad_pcb"), str(KICAD / f"{NAME}.kicad_sch")


def run(*a):
    r = subprocess.run([CLI, *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{a}\n{r.stdout}\n{r.stderr}")


g = FAB / "gerbers"
shutil.rmtree(g, ignore_errors=True)
g.mkdir(parents=True)
run("sch", "export", "pdf", "-o", str(FAB / f"{NAME}_schematic.pdf"), SCH)
run("pcb", "export", "gerbers", "--layers", "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts", "--subtract-soldermask", "--use-drill-file-origin", "-o", str(g), PCB)
run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-separate-th", "--excellon-oval-format", "route", "-o", str(g) + "/", PCB)
with zipfile.ZipFile(FAB / f"{NAME}_gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(g.iterdir()):
        z.write(f, f.name)
run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin", "--exclude-dnp", "-o", str(FAB / f"{NAME}_positions.csv"), PCB)
run("pcb", "export", "step", "--subst-models", "--user-origin", "100x150mm", "--force", "-o", str(FAB / f"{NAME}.step"), PCB)
rows = {}
for ref, (_, _, value, foot, mpn, *_, place) in PARTS.items():
    if ref in NOT_A_PART or ref in NOT_FITTED:
        continue
    rows.setdefault((mpn, value, foot.split(":")[1], {"F": "front", "B": "back"}[place[3]]), []).append(ref)
with open(FAB / f"{NAME}_parts.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["References", "Quantity", "Value", "Maker", "Maker part number", "Footprint", "Side"])
    for (mpn, value, foot, side), refs in rows.items():
        maker, part = ("Texas Instruments", mpn.split()[-1]) if mpn.startswith("Texas") else mpn.split(" ", 1)
        w.writerow([" ".join(refs), len(refs), value, maker, part, foot, side])
for side, name in (("top", "front"), ("bottom", "back")):
    run("pcb", "render", "--side", side, "-w", "1100", "-h", "1500", "--background", "opaque", "--quality", "high", "-o", str(FAB / f"{NAME}_{name}.png"), PCB)
print("done", sum(map(len, rows.values())), "parts")
