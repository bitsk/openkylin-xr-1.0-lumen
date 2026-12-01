#!/usr/bin/env python3
"""Summarize Turnip pass and draw timestamps during the measured presentation window."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
from statistics import median
import tarfile


def summarize(trace, measured):
    rows = []
    formats = Counter()
    pipelines = defaultdict(list)
    for frame in trace:
        frame_id = int(frame["frame"]) + 1
        if frame_id not in measured:
            continue
        events = [event for batch in frame["batches"] for event in batch["events"]]
        durations = {}
        draws = []
        for stage in ("render_pass", "binning_ib", "draw_ib_gmem", "draw_ib_sysmem", "draw"):
            starts = [e for e in events if e["event"] == "start_" + stage]
            ends = [e for e in events if e["event"] == "end_" + stage]
            if len(starts) != len(ends):
                raise ValueError(f"unpaired {stage} timestamps at frame {frame_id}")
            spans = []
            for start, end in zip(starts, ends):
                ns = int(end["time_ns"]) - int(start["time_ns"])
                if ns < 0:
                    raise ValueError(f"negative {stage} duration at frame {frame_id}")
                spans.append(ns)
                if stage == "render_pass":
                    begin, finish = start["params"], end["params"]
                    formats[(begin["width"], begin["height"], begin["ubwc"],
                             begin["attachment_count"], begin["loadCPP"], begin["storeCPP"],
                             finish["tiledRender"], finish["lrzStatus"])] += 1
                if stage == "draw":
                    inputs = start["params"]
                    draws.append((int(start["time_ns"]), ns, int(inputs["count"]), inputs["fs_sha1"]))
            if spans:
                durations[stage] = sum(spans)
            if stage == "render_pass" and len(starts) != 1:
                raise ValueError(f"expected one scanout pass at frame {frame_id}")
        groups = Counter()
        for _, ns, _, shader in draws:
            groups[shader] += ns
        for shader, ns in groups.items():
            pipelines[shader].append(ns)
        rows.append((frame_id, durations, draws))
    if not rows:
        raise ValueError("no matched Turnip frames")
    median_pass = median(d["render_pass"] for _, d, _ in rows)
    sample = min(rows, key=lambda item: abs(item[1]["render_pass"] - median_pass))
    start = sample[2][0][0] if sample[2] else 0
    names = sorted(set.union(*(set(r[1]) for r in rows)))
    return {
        "selected_frames": len(measured),
        "traced_frames": len(rows),
        "pass_configurations": [
            dict(width=int(w), height=int(h), ubwc=ubwc, attachments=int(a), load_cpp=int(ld),
                 store_cpp=int(st), tiled=tiled, lrz_status=lrz, frames=count)
            for (w,h,ubwc,a,ld,st,tiled,lrz), count in formats.items()
        ],
        "per_frame_median_ms": {s: median(r[1][s] for r in rows if s in r[1])/1e6 for s in names},
        "per_fragment_shader": {
            shader: {"frames": len(v), "median_sum_ms_when_present": median(v)/1e6}
            for shader, v in pipelines.items()
        },
        "representative_frame": {
            "frame_id": sample[0], "stage_ns": sample[1],
            "draws": [{"ordinal": i, "relative_begin_ns": tick-start, "duration_ns": ns,
                       "indices": count, "fragment_shader": shader}
                      for i, (tick, ns, count, shader) in enumerate(sample[2])],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("collector", type=Path)
    parser.add_argument("frames", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scene", choices=["all", "mixed", "camera", "initial-fade"], default="all",
                        help="select confirmed visible mixed/camera frames, or the initial six fade frames")
    args = parser.parse_args()
    with gzip.open(args.frames, "rt") as f:
        frames = list(csv.DictReader(f))
    if args.scene in ("camera", "mixed"):
        key = "camera_fresh" if args.scene == "camera" else "layers"
        frames = [r for r in frames if r["presented"] == "1" and int(r["visible"]) > 0
                  and r[key] and int(r[key]) > 0]
    with tarfile.open(args.collector) as tar:
        if args.scene == "initial-fade":
            [window] = [p for p in tar.getnames() if p.endswith("/measure/window.json")]
            first_command_ns = json.load(tar.extractfile(window))["commands"][0][0]
            frames = [r for r in frames if int(r["relative_latch_ns"]) >= first_command_ns][:6]
            if len(frames) != 6:
                raise ValueError("incomplete initial transition")
        [path] = [p for p in tar.getnames() if p.endswith("/native/turnip-trace.ndjson")]
        trace = json.load(tar.extractfile(path))
    measured = {int(row["frame"]) for row in frames}
    args.output.write_text(json.dumps(summarize(trace, measured), indent=2) + "\n")


if __name__ == "__main__":
    main()
