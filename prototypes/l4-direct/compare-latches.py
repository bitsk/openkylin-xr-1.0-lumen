#!/usr/bin/env python3
"""Reduce Monado and Vultra-Direct latch timestamps with the same percentile rule."""
import argparse
import gzip
import json
import math
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("archives", nargs="+", type=Path)
args = parser.parse_args()
comparison = {}
for archive in args.archives:
    if archive.name.endswith("-latches.jsonl.gz"):
        timestamp, frame = "when_ns", "system_frame_id"
    elif archive.name.endswith("-frames.jsonl.gz"):
        timestamp, frame = "latch_ns", "frame_id"
    else:
        raise ValueError("Expected raw Monado latches or direct frame timestamps")
    with gzip.open(archive, "rt") as stream:
        records = [json.loads(line) for line in stream]
    stamps = [r[timestamp] for r in records]
    ids = [r[frame] for r in records]
    assert len(stamps) >= 2 and len(set(ids)) == len(ids)
    intervals = sorted((b - a) / 1e6 for a, b in zip(stamps, stamps[1:]))
    assert intervals[0] > 0
    def percentile(p):
        rank = (len(intervals) - 1) * p / 100
        low, high = math.floor(rank), math.ceil(rank)
        return intervals[low] + (rank - low) * (intervals[high] - intervals[low])
    comparison[archive.name] = {
        "frames": len(stamps), "intervals": len(intervals),
        "interval_rate_hz": 1e9 * len(intervals) / (stamps[-1] - stamps[0]),
        "interval_ms": {f"p{p}": percentile(p) for p in (50, 95, 99)},
    }
print(json.dumps({"method": "Adjacent latch differences; linear interpolation at (n - 1) * p/100.",
                  "runs": comparison}, indent=2))
