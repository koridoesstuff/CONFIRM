"""Are age means whole-year values? Run GRIM on every plain-age row and compare
the pass rate with chance. A true integer measure passes (almost) always; a
continuous one passes only at chance."""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from grimmer_check import grim_totals  # noqa: E402

AGE = re.compile(r"^\s*(?:mean\s+)?age\b", re.I)
SKIP = re.compile(r"gestational|first|onset|diagnos|menarche|injury|surgery|"
                  r"inclusion|vaccin|stroke|disease", re.I)


def last(label):
    return label.split(" - ")[-1]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "results/extracted_data_v19.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    tot = pas = 0
    chance = 0.0
    fails = []
    for r in rows:
        seg = last(r["variable"])
        if not AGE.search(seg) or SKIP.search(seg):
            continue
        m, n = (r.get("mean") or "").strip(), (r.get("n") or "").strip()
        if not m or not n.isdigit() or "." not in m:
            continue
        n = int(n)
        d = len(m.split(".")[1])
        if n < 2 or n >= 10 ** d:      # no discriminating power
            continue
        tot += 1
        chance += n / 10 ** d
        if grim_totals(m, n):
            pas += 1
        else:
            fails.append((r["pmcid"], r["variable"][:40], m, n))
    print(f"age rows with discriminating power: {tot}")
    print(f"pass GRIM as integers: {pas} ({100 * pas / max(tot, 1):.1f}%)")
    print(f"expected to pass by chance alone: {chance:.1f} ({100 * chance / max(tot, 1):.1f}%)")
    for f in fails[:10]:
        print("  fails:", f)


main()