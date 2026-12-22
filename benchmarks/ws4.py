"""Check paired T3 trials and recompute the WS v4 comparison from numeric rows."""
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path


def summarize(rows):
    def total(field):
        return sum(float(row[field]) for row in rows)

    ttft = sorted(float(row["ttft_s"]) for row in rows)
    full = total("full_s")
    tps = (total("output") - total("measured")) / total("wire_s")
    print(f"{int(total('ok')):2}/{len(rows):2}   {full:8.2f}s   {tps:6.2f} tok/s"
          f"   TTFT p50 {statistics.median(ttft):.3f}s   p95 {ttft[math.ceil(.95*len(rows))-1]:.3f}s"
          f"   uncached {int(total('input') - total('cached'))}")
    return full


groups = defaultdict(list)
with Path(__file__).with_name("ws4.csv").open(encoding="utf-8") as stream:
    for row in csv.DictReader(stream):
        assert int(row["requests"]) >= int(row["measured"]) > 0
        assert float(row["full_s"]) >= float(row["agent_s"]) > 0
        assert 0 <= int(row["cached"]) <= int(row["input"])
        assert row["ok"] in ("0", "1")
        groups[row["profile"]].append(row)

assert set(groups) == {"champion", "control", "ws1", "ws2", "ws3", "ws4"}
keys = [(r["round"], r["task"]) for r in groups["champion"]]
tasks = {task for _, task in keys}
assert len(tasks) == 20 and len(keys) == 60
assert set(keys) == {(n, t) for n in "123" for t in tasks}
times = {}
for profile, rows in groups.items():
    assert [(r["round"], r["task"]) for r in rows] == keys
    print(f"{profile:9}", end=" ")
    times[profile] = summarize(rows)
for field, values in [("round", "123"), ("task", "ADGLR")]:
    for value in values:
        for profile in ("champion", "ws4"):
            print(f"{profile:8}{value}", end=" ")
            summarize([r for r in groups[profile] if r[field][0] == value])

saved = times["champion"] - times["ws4"]
print(f"Saved {saved:.1f}s ({100 * saved / times['champion']:.1f}%) vs champion")
