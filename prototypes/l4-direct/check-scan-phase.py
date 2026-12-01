#!/usr/bin/env python3
"""Compare observed CPU/GPU stages and replay a bounded display-phase estimate."""
from bisect import bisect_left
from collections import deque
import gzip
import json
from pathlib import Path
from statistics import correlation, quantiles

raw = Path(__file__).resolve().parent / "raw"


def percentiles(samples):
    points = quantiles(samples, n=100, method="inclusive")
    return [round(points[i] / 1e6, 4) for i in (49, 94, 98)]


def intervals(values):
    return [b - a for a, b in zip(values, values[1:])]


def replay(observations, period, edges, window):
    history = deque(maxlen=window)
    offsets, predicted_intervals = [], []
    last_sequence, last_estimate = -2, 0
    for observed in observations:
        history.append(observed)
        estimate = min(stamp + ((observed - stamp + period // 2) // period) * period
                       for stamp in history if observed - stamp < window * period)
        index = bisect_left(edges, observed)
        if index == 0 or index == len(edges):
            continue
        sequence = min((index - 1, index), key=lambda i: abs(edges[i] - observed))
        offsets.append(estimate - edges[sequence])
        if sequence == last_sequence + 1:
            predicted_intervals.append(estimate - last_estimate)
        last_sequence, last_estimate = sequence, estimate
    return {"phase_minus_nearest_kernel_edge_ms": percentiles(offsets),
            "adjacent_phase_interval_ms": percentiles(predicted_intervals)}


def load_rows(name, kind):
    with gzip.open(raw / f"{name}-{kind}.jsonl.gz", "rt") as stream:
        return [json.loads(line) for line in stream]


def analyze(name, sample, columns):
    frames = load_rows(name, "frames")
    crtc = load_rows(name, "crtc")
    stages = [dict(zip(columns, values, strict=True)) for values in sample["extra_frames"]]
    if [r["frame_id"] for r in frames] != [r["frame_id"] for r in stages]:
        raise ValueError(f"{name} frame IDs differ between stage and application traces")
    edges = [r["event_ns"] for r in crtc]
    latch = [f["latch_ns"] for f in frames]
    dt_latch = intervals(latch)
    names = ("awake_ns", "acquired_ns", "submitted_ns", "completed_ns")
    data = {k: [s[k] for s in stages] for k in names}
    predicted = [f["predicted_ns"] for f in frames]
    return {
        "frames": len(frames),
        "latch_intervals_over_11_5_ms": sum(t > 11500000 for t in dt_latch),
        "interval_ms": {"predicted": percentiles(intervals(predicted)),
                        **{k: percentiles(intervals(v)) for k, v in data.items()},
                        "actual_latch": percentiles(dt_latch), "kernel_crtc": percentiles(intervals(edges))},
        "duration_ms": {"gpu_timestamp": percentiles([s["gpu_duration_ns"] for s in stages]),
                        "image_acquire_wait": percentiles([s["wsi_wait_ns"] for s in stages]),
                        "slot_reuse_wait": percentiles([s["slot_reuse_wait_ns"] for s in stages]),
                        "acquired_until_latch": percentiles([f - s["acquired_ns"] for f, s in zip(latch, stages)]),
                        "independent_crtc_reader_minus_kernel": percentiles([e["read_mono_ns"] - e["event_ns"] for e in crtc])},
        "latch_interval_correlation": {k: round(correlation(dt_latch, intervals(data[k])), 4)
                                       for k in ("awake_ns", "acquired_ns")},
        "phase_replay": {str(window): replay(sample["first_pixel_out_ns"], sample["nominal_period_ns"], edges, window)
                         for window in (1, 32)},
    }


if __name__ == "__main__":
    with gzip.open(raw / "mix-scan-phase-stages.json.gz", "rt") as stream:
        records = json.load(stream)
    print(json.dumps({name: analyze(name, sample, records["extra_frame_columns"])
                      for name, sample in records["runs"].items()}, indent=2))
