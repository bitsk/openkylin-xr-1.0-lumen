#!/usr/bin/env python3
"""Replay the bounded FIFO-2 pose rule against the four original MIX timelines."""
import bisect
import gzip
import json
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PERIOD = 11112963


def read_lines(path):
    with gzip.open(ROOT / path, "rt") as stream:
        return [json.loads(line) for line in stream]


def percentiles_ns(values):
    ordered = sorted(values)
    result = {}
    for p in [0, 50, 95, 99, 100]:
        rank, rem = divmod((len(ordered) - 1) * p, 100)
        low = ordered[rank]
        high = ordered[min(rank + 1, len(ordered) - 1)]
        result[f"p{p}_ms"] = round((low + rem / 100 * (high - low)) / 1e6, 6)
    return result


def intervals(values):
    return [b - a for a, b in zip(values, values[1:])]


def replay(label, fields, data):
    extra = [dict(zip(fields, row, strict=True)) for row in data["frames"]]
    frames = read_lines(f"raw/{label}-frames.jsonl.gz")
    poses = read_lines(f"raw/{label}-pose-timing.jsonl.gz")
    frames_by_id = {frame["frame_id"]: frame for frame in frames}
    poses_by_id = {pose["frame_id"]: pose for pose in poses}
    for record in extra:
        record.update(frames_by_id[record["id"]])
        record.update(poses_by_id[record["id"]])
        assert record["latch_ns"] == record["latch_return_ns"]

    edges = [row["event_ns"] for row in read_lines(data["crtc"])]
    observations = []
    confirmed_edges = {}
    for row in extra:
        lo, hi = row["present_lower"], row["present_upper"]
        if lo is None or hi is None or hi - lo >= PERIOD or lo < edges[0] or hi > edges[-1]:
            continue
        start, stop = bisect.bisect_left(edges, lo), bisect.bisect_right(edges, hi)
        if stop - start == 1:
            edge = edges[start]
            depth = (edge - row["desired"] + PERIOD // 2) // PERIOD
            observations.append((hi, row["id"], depth))
            confirmed_edges[row["id"]] = edge
    observations.sort()

    last_id = last_depth = index = 0
    history = deque(maxlen=64)
    replayed, actual, shifts, margins, previous_margins, real_phases = [], [], [], [], [], []
    certified_depths = Counter()
    late_targets = eligible_frames = 0
    for row in extra:
        frame_id = row["id"]
        # update_timings executes before the wait-entry timestamp. Later evidence
        # for an earlier frame cannot be used to decide this frame's pose time.
        while index < len(observations) and observations[index][0] <= row["before"]:
            _, observed_id, depth = observations[index]
            if observed_id > last_id:
                last_id, last_depth = observed_id, depth
            index += 1
        ready, desired = row["prepared_ns"], row["desired"]
        work = desired - row["wake"]
        target, pose = row["pose_target_ns"], row["pose_read_ns"]
        eligible = (last_depth == 2 and 0 < frame_id - last_id <= 8
                    and row["period_ns"] == PERIOD and work < PERIOD and ready >= desired)
        if eligible:
            cutoff = min(desired + max(history, default=0), desired + PERIOD - work, ready + PERIOD // 5)
            target = max(target, cutoff)
            history.append(min(ready - desired, PERIOD))
            eligible_frames += 1
        else:
            history.clear()
        late_targets += ready > row["pose_target_ns"]
        shift = max(0, target - max(pose, row["pose_target_ns"]))
        actual.append(row["latch_ns"])
        replayed.append(row["latch_ns"] + shift)
        shifts.append(shift)
        if frame_id in confirmed_edges:
            edge = confirmed_edges[frame_id]
            real_phases.append(edge - row["latch_ns"])
            certified_depths[(edge - desired + PERIOD // 2) // PERIOD] += 1
            margins.append(edge - row["gpu_fence_ns"] - shift)
            previous_margins.append(edge - PERIOD - row["gpu_fence_ns"] - shift)

    return {
        "frames": len(extra),
        "same_id_unique_crtc_depth_counts": dict(sorted(certified_depths.items())),
        "measured": {
            "latch_interval": percentiles_ns(intervals(actual)),
            "intervals_over_11p5ms": sum(value > 11500000 for value in intervals(actual)),
            "pose_target_interval": percentiles_ns(intervals([r["pose_target_ns"] for r in extra])),
            "coarse_return_interval": percentiles_ns(intervals([r["real_coarse_return_ns"] for r in extra])),
            "prepared_interval": percentiles_ns(intervals([r["prepared_ns"] for r in extra])),
            "ready_after_target": late_targets,
            "wsi_wait": percentiles_ns([r["wsi_wait"] for r in extra]),
            "slot_reuse_wait": percentiles_ns([r["slot_wait"] for r in extra]),
            "gpu_duration": percentiles_ns([r["gpu_duration"] for r in extra]),
            "preparation_excluding_wsi_and_slot": percentiles_ns([
                r["prepared_ns"] - r["real_coarse_return_ns"] - r["wsi_wait"] - r["slot_wait"] for r in extra]),
            "latch_to_crtc": percentiles_ns(real_phases),
        },
        "counterfactual": {
            "eligible_frames": eligible_frames,
            "frames_with_extra_wait": sum(shift > 0 for shift in shifts),
            "latch_interval": percentiles_ns(intervals(replayed)),
            "extra_wait": percentiles_ns(shifts),
            "shifted_fence_before_same_edge": percentiles_ns(margins),
            "shifted_fence_before_preceding_edge": percentiles_ns(previous_margins),
        },
    }


def main():
    with gzip.open(ROOT / "raw/fifo-ready-replay.json.gz", "rt") as stream:
        archive = json.load(stream)
    print(json.dumps({label: replay(label, archive["fields"], data)
                      for label, data in archive["runs"].items()}, indent=2))


if __name__ == "__main__":
    main()
