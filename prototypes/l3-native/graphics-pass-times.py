"""Export per-frame graphics timestamps from one native stereo compositor session."""
import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


def distribution(samples):
    ordered = sorted(samples)
    return {
        "count": len(ordered),
        "p50_ns": ordered[math.ceil(len(ordered) * 0.50) - 1],
        "p95_ns": ordered[math.ceil(len(ordered) * 0.95) - 1],
        "p99_ns": ordered[math.ceil(len(ordered) * 0.99) - 1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service_log", type=Path)
    parser.add_argument("frames_gz", type=Path)
    parser.add_argument("--bench", type=Path, help="select frame starts in this lumen-bench capture")
    args = parser.parse_args()
    window = None
    if args.bench is not None:
        data = json.loads(args.bench.read_bytes(), parse_float=Decimal)
        if not isinstance(data, dict) or not {"start_mono_s", "end_mono_s"} <= data.keys():
            raise ValueError("expected lumen-bench start_mono_s and end_mono_s")
        start, end = data["start_mono_s"], data["end_mono_s"]
        if not all(type(v) in (int, Decimal) and Decimal(v).is_finite() for v in (start, end)) or end <= start:
            raise ValueError("expected a finite, strictly increasing lumen-bench capture window")
        window = (start * 1_000_000_000, end * 1_000_000_000)
    frames = {}
    passes = defaultdict(list)
    digest = hashlib.sha256()
    with args.service_log.open("rb") as stream:
        for line in stream:
            digest.update(line)
            if not line.startswith((b"A081_COMP_TIMING ", b"A081_COMP_GFX_PASS ")):
                continue
            tag, *fields = line.decode("ascii").split()
            row = dict(field.split("=", 1) for field in fields)
            frame = int(row["frame"])
            if tag == "A081_COMP_GFX_PASS":
                passes[frame].append({"pass": row["pass"], "width": int(row["width"]),
                                      "height": int(row["height"]), "gpu_ns": int(row["gpu_ns"])})
            elif int(row["compute"]) == 0:
                if frame in frames:
                    raise ValueError(f"duplicate compositor frame {frame}")
                frames[frame] = row

    orphan_passes = passes.keys() - frames.keys()
    if orphan_passes:
        raise ValueError(f"pass timestamps without a graphics frame: {sorted(orphan_passes)[:5]}")
    if window is not None:
        before = [frame for frame, row in frames.items() if int(row["mono_start_ns"]) <= window[0]]
        after = [frame for frame, row in frames.items() if int(row["mono_start_ns"]) >= window[1]]
        if not before or not after:
            raise ValueError("graphics log does not bracket the entire lumen-bench window")
        first, last = max(before), min(after)
        bracket = sorted(frame for frame in frames if first <= frame <= last)
        if last <= first or len(bracket) != last - first + 1:
            raise ValueError("incomplete compositor frame IDs across the lumen-bench window")
        starts = [int(frames[frame]["mono_start_ns"]) for frame in bracket]
        if any(a >= b for a, b in zip(starts, starts[1:])):
            raise ValueError("non-monotonic compositor frame starts across the lumen-bench window")
    by_stage = defaultdict(list)
    whole_frame = []
    output = []
    for frame, row in sorted(frames.items()):
        start_ns = int(row["mono_start_ns"])
        if window is not None and not window[0] <= start_ns < window[1]:
            continue
        stages = passes[frame]
        names = tuple(stage["pass"] for stage in stages)
        if int(row["gpu_duration_valid"]) != 1 or names not in (
            ("mesh_projection",), ("squash_eye", "squash_eye", "mesh_after_layers"), ("clear",)
        ):
            raise ValueError(f"incomplete stereo GPU timestamps for compositor frame {frame}: {names}")
        elapsed = int(row["gpu_duration_ns"])
        whole_frame.append(elapsed)
        for stage in stages:
            by_stage[stage["pass"]].append(stage["gpu_ns"])
        output.append({"frame": frame, "mono_start_ns": start_ns, "gpu_ns": elapsed, "passes": stages})
    if not output:
        raise ValueError("no graphics frame starts in the selected capture")
    with args.frames_gz.open("wb") as dest, gzip.GzipFile(filename="", fileobj=dest, mode="wb", mtime=0) as zipped:
        for row in output:
            zipped.write((json.dumps(row, separators=(",", ":")) + "\n").encode("ascii"))
    print(json.dumps({"service_log_sha256": digest.hexdigest(), "whole_gpu_frame": distribution(whole_frame),
                      "passes": {k: distribution(v) for k, v in sorted(by_stage.items())},
                      "quantiles": "nearest rank, nanoseconds"}, indent=2))


if __name__ == "__main__":
    main()
