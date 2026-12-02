#!/usr/bin/env python3
"""Separate scene producer passes from late warp and count complete publications."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

from analyze import Direct, distribution, render_spans, trace_frames, write_csv


def durations(path):
    result = {}
    with gzip.open(path, "rt") as stream:
        for frame in trace_frames(stream):
            events = [e for batch in frame["batches"] for e in batch["events"]]
            passes = render_spans(events)
            result[int(frame["frame"]) + 1] = [int(p["end"]["time_ns"]) - int(p["start"]["time_ns"]) for p in passes]
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("capture", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("label")
    args = ap.parse_args()
    result_path = args.results / (args.label + ".json")
    report = json.loads(result_path.read_text())
    direct = Direct(args.capture / "direct.log")
    spans = durations(args.capture / "turnip.jsonl.gz")
    rows = []
    jobs = defaultdict(list)
    for frame, data in sorted(direct.frames.items()):
        b = direct.bands.get(frame)
        a = direct.atw.get(frame, {})
        mode = a.get("mode", "direct" if data.get("draws", 0) else "direct_clear")
        p = spans.get(frame, [])
        if b and (mode not in ("warp", "untracked") or len(p) != 2):
            raise ValueError("band update lacks its producer and presentation pass")
        if mode == "warp" and not b and len(p) != 1:
            raise ValueError("unexpected warp-only pass count")
        stage = p[0] if b or mode in ("scene", "direct") and len(p) == 1 else None
        warp = p[-1] if mode == "warp" else None
        if b:
            jobs[b["source"]].append((b, stage, data["latch_ns"]))
        rows.append(dict(frame=frame, mode=mode, displayed_source=a.get("source_frame"),
                         band_source=b["source"] if b else None, band=b["band"] if b else None,
                         bands=b["total"] if b else None, published=b.get("published") if b else None,
                         passes=len(p), producer_gpu_ns=stage, warp_gpu_ns=warp))
    completed = {}
    for source, intervals in jobs.items():
        last = intervals[-1][0]
        if last.get("published") and [b["band"] for b, _, _ in intervals] == list(range(1, last["total"] + 1)):
            completed[last["scan"]] = (sum(n for _, n, _ in intervals), intervals[-1][2] - intervals[0][2])
    evidence = []
    for section in report["sections"]:
        start, end = section["first_frame"], section["last_frame"]
        chosen = [r for r in rows if start <= r["frame"] <= end]
        finished = [v for f, v in completed.items() if start <= f <= end]
        n_native = sum(r["mode"] in ("direct", "scene") and r["producer_gpu_ns"] is not None for r in chosen)
        seconds = (section["window_end_relative_ns"] - section["window_begin_relative_ns"]) / 1e9
        evidence.append(dict(
            scene=section["scene"], section=section["id"], observed_frames=len(chosen),
            window_seconds=round(seconds, 6), native_full_scene_passes=n_native,
            clear_or_untracked_scans=sum(r["mode"] in ("untracked", "direct_clear") for r in chosen),
            warp_presentations=sum(r["mode"] == "warp" for r in chosen),
            warp_only_scans=sum(r["mode"] == "warp" and r["band"] is None for r in chosen),
            warp_with_band_scans=sum(r["mode"] == "warp" and r["band"] is not None for r in chosen),
            untracked_with_band_scans=sum(r["mode"] == "untracked" and r["band"] is not None for r in chosen), complete_band_images=len(finished),
            complete_source_images_per_second=round((n_native + len(finished)) / seconds, 4),
            native_full_scene_gpu=distribution(r["producer_gpu_ns"] for r in chosen if r["mode"] in ("scene", "direct")),
            all_presentation_warp_gpu=distribution(r["warp_gpu_ns"] for r in chosen),
            single_band_producer_gpu=distribution(r["producer_gpu_ns"] for r in chosen if r["band"] is not None),
            complete_banded_scene_summed_gpu=distribution(v[0] for v in finished),
            complete_banded_scene_first_to_last_scan_latch=distribution(v[1] for v in finished),
        ))
    out = args.results / (args.label + "-atw-work")
    write_csv(out.with_suffix(".csv.gz"), rows)
    out.with_suffix(".json").write_text(json.dumps({
        "capture": args.label, "turnip_sha256": report["input_sha256"]["turnip.jsonl.gz"],
        "method": "Turnip render-pass timestamps in submitted order. A tagged source-band scan first renders that band, then performs the scanout warp or clears the panel when the late pose is invalid. Complete source GPU sums all bands in each full published sequence, including starts before the section. First to last latch spans only those CPU-side sampling instants. Publication is counted separately from display presentation.",
        "sections": evidence,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
