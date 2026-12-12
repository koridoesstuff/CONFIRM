"""Export CONFIRM's verdict rows in the layout audit/scrutiny_full.R reads.

checked: every row that reached a verdict (flagged or passed), both tests.
flagged: the flagged rows only.
"""
import argparse
import csv
from pathlib import Path

COLS = ["test", "pmcid", "variable", "group", "x", "sd", "n"]


def load(path, test):
    rows = list(csv.DictReader(Path(path).open(encoding="utf-8")))
    need = ["pmcid", "variable", "group", "n", "mean", "sd", "category", "reason"]
    missing = [c for c in need if c not in rows[0]]
    if missing:
        raise SystemExit(f"{path}: missing {missing}; header is {list(rows[0])}")
    out = []
    for r in rows:
        if r["category"] not in ("checked-flagged", "checked-passed"):
            continue
        flagged = r["category"] == "checked-flagged"
        out.append({"test": test, "pmcid": r["pmcid"], "variable": r["variable"],
                    "group": r["group"], "x": r["mean"], "sd": r["sd"], "n": r["n"],
                    "confirm": "inconsistent" if flagged else "consistent",
                    "confirm_reason": r["reason"] if flagged else ""})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grim", required=True)
    ap.add_argument("--grimmer", required=True)
    ap.add_argument("--out-checked", required=True)
    ap.add_argument("--out-flagged", required=True)
    a = ap.parse_args()
    rows = load(a.grim, "GRIM") + load(a.grimmer, "GRIMMER")
    with open(a.out_checked, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS + ["confirm", "confirm_reason"])
        w.writeheader()
        w.writerows(rows)
    flagged = [r for r in rows if r["confirm"] == "inconsistent"]
    with open(a.out_flagged, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS + ["confirm_reason"], extrasaction="ignore")
        w.writeheader()
        w.writerows(flagged)
    g = sum(r["test"] == "GRIM" for r in rows)
    print(f"checked: {len(rows)} (GRIM {g}, GRIMMER {len(rows) - g}); "
          f"flagged: {len(flagged)}")


main()