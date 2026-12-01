#!/usr/bin/env python3
"""Reduce simultaneously observed temperature, DRM-engine and net battery counters."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def engine_counters(row):
    return {
        (client["device"], client["client_id"], tuple(client["roles"])): client["engine_ns"]
        for client in row["drm_clients"]
    }


def group_intervals(path, frequency):
    with gzip.open(path, "rt") as stream:
        rows = [json.loads(line) for line in stream]
    groups = defaultdict(list)
    for first, second in zip(rows, rows[1:]):
        if any(int(row["devfreq"]["cur_freq"]) != frequency for row in (first, second)):
            continue
        temperature = first["gpu_millicelsius"]["gpu-top-thermal"]
        if second["gpu_millicelsius"]["gpu-top-thermal"] != temperature:
            continue
        before, after = engine_counters(first), engine_counters(second)
        if before.keys() != after.keys():
            continue
        elapsed = (second["resource_observation_ns"] - first["resource_observation_ns"]) / 1e9
        per_role = defaultdict(float)
        for client, value in after.items():
            change = value - before[client]
            if change < 0 or elapsed <= 0:
                raise ValueError(f"Nonmonotonic measurement in {path.name}")
            per_role["+".join(client[2])] += change / 1e6
        battery_w = (first["net_battery_discharge_w"] + second["net_battery_discharge_w"]) / 2
        groups[temperature].append((elapsed, per_role, elapsed * battery_w))
    return groups


def summarize(intervals):
    seconds = sum(item[0] for item in intervals)
    engine_ms = defaultdict(float)
    for _, per_role, _ in intervals:
        for role, duration in per_role.items():
            engine_ms[role] += duration
    return {
        "intervals": len(intervals),
        "seconds": seconds,
        "gpu_ms_per_s": {k: v / seconds for k, v in engine_ms.items()},
        "net_battery_w": sum(item[2] for item in intervals) / seconds,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+", type=Path)
    parser.add_argument("--frequency-hz", type=int, default=587000000)
    options = parser.parse_args()
    groups = {p.name: group_intervals(p, options.frequency_hz) for p in options.archives}
    result = {
        "shared_gpu_top_millicelsius": sorted(set.intersection(*(set(g) for g in groups.values()))),
        "runs": {
            name: {temp: summarize(samples) for temp, samples in sorted(per_temperature.items())}
            for name, per_temperature in groups.items()
        },
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
