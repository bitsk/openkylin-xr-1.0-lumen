"""Export per-frame graphics timestamps from one native compositor session."""
import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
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
    window = json.loads(args.bench.read_bytes()) if args.bench else None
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

    by_stage = defaultdict(list)
    whole_frame = []
    output = []
    for frame, row in sorted(frames.items()):
        start_ns = int(row["mono_start_ns"])
        if window and not window["start_mono_s"] <= start_ns / 1e9 < window["end_mono_s"]:
            continue
        stages = passes[frame]
        if int(row["gpu_duration_valid"]) != 1 or not stages:
            raise ValueError(f"incomplete GPU timestamps for compositor frame {frame}")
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
