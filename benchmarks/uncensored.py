"""Recompute paired T3 results with the Python standard library."""
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path


def summarize(profile, rows):
    def total(col):
        return sum(float(row[col]) for row in rows)

    keys = [(row["round"], row["task"]) for row in rows]
    tasks = {task for _, task in keys}
    assert len(tasks) == 20 and len(rows) == 60
    assert set(keys) == {(str(i), task) for i in (1, 2, 3) for task in tasks}
    for row in rows:
        assert row["ok"] in {"True", "False"}
        assert 0 < float(row["t3"]) <= float(row["full"])
        assert 0 <= int(row["initial_cached"]) <= int(row["cached"]) <= int(row["inputs"])
        assert float(row["wire_s"]) > 0 and int(row["requests"]) > 0
    ttft = sorted(float(row["ttft"]) for row in rows)
    passed = sum(row["ok"] == "True" for row in rows)
    seconds = total("full")
    rate = (total("outputs") - total("requests")) / total("wire_s")
    print(f"{profile:10} {passed}/60  {seconds:8.2f}s  {rate:.2f} tok/s  "
          f"TTFT p50 {statistics.median(ttft):.3f}s  "
          f"p95 {ttft[math.ceil(.95 * len(ttft)) - 1]:.3f}s  "
          f"output {int(total('outputs'))}")
    return keys, seconds


def main():
    groups = defaultdict(list)
    with Path(__file__).with_suffix(".csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            groups[row["profile"]].append(row)
    assert set(groups) == {"u22clean", "u22ou", "u22kit", "u22orig"}
    order, base = summarize("u22clean", groups["u22clean"])
    for profile in ("u22ou", "u22kit", "u22orig"):
        keys, elapsed = summarize(profile, groups[profile])
        assert keys == order
        if profile == "u22ou":
            print(f"OpenUncensored saved {base-elapsed:.2f}s ({100*(1-elapsed/base):.1f}%)")


if __name__ == "__main__":
    main()
