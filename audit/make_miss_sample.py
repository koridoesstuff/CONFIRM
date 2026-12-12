"""Fresh random sample of rows CONFIRM excluded as continuous/unknown.

Writes a blind rating sheet (no classifier output shown) and a separate key.
Rows already in audit/miss_sample.csv are excluded, so the sample is fresh.
"""
import argparse
import csv
import random
from pathlib import Path

EXCLUDED = {"not applicable - continuous measure", "not applicable - measure type unknown"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grim", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", default="audit/miss_sample_v2.csv")
    ap.add_argument("--key", default="audit/miss_sample_v2_key.csv")
    a = ap.parse_args()

    rows = list(csv.DictReader(Path(a.grim).open(encoding="utf-8")))
    cap = next((k for k in rows[0] if "caption" in k.lower()), None)

    seen = set()
    old = Path("audit/miss_sample.csv")
    if old.exists():
        for r in csv.DictReader(old.open(encoding="utf-8")):
            seen.add((r.get("pmcid", ""), r.get("variable", "")))

    pool = [r for r in rows
            if r["category"] == "not-applicable" and r["reason"] in EXCLUDED
            and (r["pmcid"], r["variable"]) not in seen]
    random.Random(a.seed).shuffle(pool)
    pick = pool[:a.n]

    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["verdict", "variable", "mean", "sd", "n", "pmcid", "table_caption"])
        for r in pick:
            w.writerow(["", r["variable"], r["mean"], r["sd"], r["n"],
                        r["pmcid"], r[cap] if cap else ""])
    with open(a.key, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(pick)
    print(f"pool {len(pool)} rows (after excluding {len(seen)} already sampled); "
          f"sampled {len(pick)}, seed {a.seed}")


main()