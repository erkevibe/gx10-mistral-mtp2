"""Recompute per-series metrics from 20 tasks x 3 rounds in t3.csv."""
from collections import defaultdict
from pathlib import Path
import csv
import math
import statistics

def report(rows):
    def total(field):
        return sum(float(r[field]) for r in rows)
    first = sorted(float(r["ttft"]) for r in rows)
    t = round(total("time"))
    speed = (total("out") - total("requests")) / total("wire_s")
    print(f"{int(total('ok')):2}/{len(rows):2}  {t//60:2}:{t%60:02d}  {speed:6.2f} tok/s"
          f"  TTFT p50 {statistics.median(first):.3f}s  p95 {first[math.ceil(.95*len(first))-1]:.3f}s"
          f"  output {int(total('out'))}")

groups=defaultdict(list)
with Path(__file__).with_name("t3.csv").open(encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        groups[row["profile"]].append(row)
assert set(groups)=={"mp02","fcup","evcup","wscup"}
keys = [(r["round"],r["task"]) for r in groups["mp02"]]
assert len(set(keys))==len(keys)==60 and len({k[1] for k in keys})==20
for name, rows in groups.items():
    assert [(r["round"],r["task"]) for r in rows]==keys
    print(name,end="  ")
    report(rows)
print("wscup / rounds and categories")
for field, values in [("round","123"),("task","ADGLR")]:
    for name in values:
        print(name,end="     ")
        report([r for r in groups['wscup'] if r[field][0]==name])
