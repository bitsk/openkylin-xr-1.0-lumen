#!/usr/bin/env python3
"""Reduce private DRM/KMS traces to anonymous consecutive physical scan slots."""
from collections import Counter
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median

def dist(values):
    values = sorted(values)
    def quantile(p):
        return round(values[math.ceil(p * len(values))-1], 4) if values else None
    return dict(n=len(values), p50_ms=quantile(.5), p95_ms=quantile(.95), p99_ms=quantile(.99))

def read_kms(path):
    vblanks, flips, pending = {}, set(), {}
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if "entries-in-buffer/entries-written" in line:
                a,b = map(int, re.search(r": (\d+)/(\d+)",line).groups())
                if a != b:
                    raise ValueError("kernel trace overwritten")
            event = re.search(r'^\s*(\S+?)\s+\[\d+\].*? (\d+\.\d+): (\w+): (.+)',line)
            if not event:
                continue
            task, timestamp, tag, fields = event.groups()
            t = float(timestamp)
            if tag == "drm_vblank_event":
                seq, ns = map(int,re.search(r'crtc=0, seq=(\d+), time=(\d+)',fields).groups())
                vblanks[seq] = ns
            elif tag == "dpu_crtc_complete_flip":
                pending[task] = t
            elif tag == "drm_vblank_event_delivered" and task in pending:
                if t-pending.pop(task) < .001 and "crtc=0," in fields:
                    flips.add(int(re.search(r'seq=(\d+)',fields)[1]))
    return vblanks, flips


def reduce(path):
    track = json.loads(path.with_suffix(".json").read_bytes())
    vblanks, flips = read_kms(path.with_suffix(".trace.gz"))
    frames, timing, visible = {}, {}, {}
    projections = {}
    with gzip.open(path.with_suffix(".direct.gz"), "rt") as log:
        for line in log:
            tag = line.partition(" ")[0]
            if tag not in ("DIRECT_ATW","A081_COMP_TIMING","DIRECT_FRAME","DIRECT_OPENXR"):
                continue
            d = dict(re.findall(r'(\w+)=([^\s]+)',line))
            if tag == "DIRECT_ATW":
                frames[int(d["frame"])]=d
            elif tag == "A081_COMP_TIMING" and d.get("gpu_duration_valid")=="1" and "gpu_duration_ns" in d and "frame" in d:
                timing[int(d["frame"])]=int(d["gpu_duration_ns"])/1e6
            elif tag == "DIRECT_OPENXR":
                projections[int(d["frame_id"])] = int(d["projection_layers"])
            elif tag == "DIRECT_FRAME":
                visible[int(d["frame_id"])]=d
    if track.get("scenario") == "cinema":
        for state, app, overlay in [("cinema", "1", "0"), ("overlay", "1", "1"), ("desktop", "0", "0")]:
            frame = track["stereo_readback_frames"][state]
            g = visible.get(frame, {})
            if (g.get("opaque_app"), g.get("system_overlay")) != (app, overlay):
                raise ValueError(f"stereo readback {frame} missed the {state} transition")
            if state == "overlay" and int(g["visible"]) < 1:
                raise ValueError("system overlay has no visible geometry")
    onset_lo,onset_hi=track["onset_bounds_ns"]
    report = {}
    per_frame=[]
    for name,(start,end) in track["segments_seconds"].items():
        # Trim the uncertain trace-load boundaries out of both directions.
        lo,hi=onset_hi+start*1e9,onset_lo+end*1e9
        ticks=sorted(k for k,ns in vblanks.items() if lo<=ns<hi)
        if len(ticks)<2:
            raise ValueError("missing hardware vblank timestamps")
        # DRM can suppress a redundant IRQ trace while the hardware sequence
        # continues. Flip deliveries carry the exact CRTC sequence independently.
        interval=median([(vblanks[b]-vblanks[a])/(b-a) for a,b in zip(ticks,ticks[1:])])
        ticks=range(ticks[0],ticks[-1]+1)
        done=[k for k in ticks if k in flips]
        missed, longest=0,0
        for k in ticks:
            missed=0 if k in flips else missed+1
            longest=max(longest,missed)
        ids=[k for k,d in frames.items() if lo<=int(d["latch_ns"])<hi]
        if track.get("scenario") in {"single-rgb", "dual-rgb", "android-nv12", "cinema"}:
            if not ids or not any(k in timing for k in ids):
                raise ValueError("missing frame telemetry or GPU timestamps")
        if track.get("scenario") == "cinema":
            expected = dict(opaque_app="1", system_overlay="0", visible="0", sky_px_l="0",
                            sky_px_r="0", companion_model="none", draws="2")
            for k in ids:
                g = visible.get(k, {})
                if (frames[k]["mode"] != "scene" or projections.get(k) != 1
                        or any(g.get(field) != value for field, value in expected.items())):
                    raise ValueError(f"frame {k} did not render one exclusive projection per eye")
        modes=Counter(frames[k]["mode"] for k in ids)
        rows=[]
        for k in ids:
            d=frames[k];g=visible.get(k,{})
            rows.append([k-ids[0],d["mode"],timing.get(k),int(g.get("draws",0)),
                         int(g.get("opaque_colour_px",0)),int(d["tracked"]),int(d.get("reuse_fallback",-1))])
        per_frame.append(dict(scene=name,frames=rows,
                              present_by_physical_vblank=[int(k in flips) for k in ticks]))
        report[name]=dict(physical_vblanks=len(ticks),new_presents=len(done),missed_vblanks=len(ticks)-len(done),
            present_hz=round(len(done)*1e9/(vblanks[ticks[-1]]-vblanks[ticks[0]]+interval),3),
            physical_hz=round(1e9/interval,3),hit_percent=round(100*len(done)/len(ticks),3),
            max_consecutive_misses=longest,intervals=dist([(vblanks[b]-vblanks[a])/1e6 for a,b in zip(done,done[1:]) if a in vblanks and b in vblanks]),
            gpu=dist([timing[k] for k in ids if k in timing]),
            native_gpu=dist([timing[k] for k in ids if k in timing and frames[k]["mode"]=="scene"]),
            distinct_sources=len({frames[k]["source_frame"] for k in ids}),
            native_frames=modes["scene"],warp_frames=modes["warp"],scan_pose_none=sum(frames[k]["tracked"]=="0" for k in ids),
            reuse_fallback_count=sum(int(frames[k]["reuse_fallback"]) for k in ids) if all("reuse_fallback" in frames[k] for k in ids) else None)
    return dict(segments=report, scenario=track.get("scenario", "desktop"),
                playback=track.get("playback"), video_size=track.get("video_size"),
                window_coverage=track.get("window_coverage"), fourcc=track.get("fourcc"),trace_onset_uncertainty_ms=round((onset_hi-onset_lo)/1e6,3),
                input_missed_ticks=track["missed_ticks_delta"],input_backpressure=track["backpressure_delta"],
                raw_sha256={ext:hashlib.sha256(path.with_suffix(ext).read_bytes()).hexdigest()
                            for ext in (".json",".trace.gz",".direct.gz")}),per_frame

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    parser.add_argument("summary",type=Path)
    parser.add_argument("frames",type=Path)
    args=parser.parse_args()
    report,rows=reduce(args.capture)
    args.summary.write_text(json.dumps(report,indent=2)+"\n")
    args.frames.write_bytes(gzip.compress(json.dumps(rows,separators=(",",":")).encode(),mtime=0))
