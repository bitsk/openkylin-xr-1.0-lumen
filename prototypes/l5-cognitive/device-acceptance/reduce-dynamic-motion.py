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
import runpy
from statistics import median

def dist(values):
    values = sorted(values)
    def quantile(p):
        return round(values[math.ceil(p * len(values))-1], 4) if values else None
    return dict(n=len(values), p50_ms=quantile(.5), p95_ms=quantile(.95), p99_ms=quantile(.99))

def gpu_percentile_ns(samples_ms, percentile):
    ns = sorted(round(ms * 1e6) for ms in samples_ms)
    return ns[(percentile * len(ns) - 1) // 100] if ns else None


def both_hands_rendered(sample):
    return (sample["native_frames"] > 0
            and sample["controller_coverage"] == {"3/3": sample["native_frames"]}
            and sample["isolated_stereo_hands"] == sample["native_frames"])


def read_kms(path):
    vblanks, flips, pending = {}, set(), {}
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if "entries-in-buffer/entries-written" in line:
                a,b = map(int, re.search(r": (\d+)/(\d+)",line).groups())
                if a != b:
                    raise ValueError("kernel trace overwritten")
            event = re.search(r'^\s*(\S.*?)\s+\[\d+\].*? (\d+\.\d+): (\w+): (.+)',line)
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


def controller_coverage(frames, events):
    # Changes can precede the first scored frame. A truncated log cannot establish
    # the initial state until the renderer has actually reported it.
    changes = iter(sorted(events.items()))
    change = next(changes, None)
    mask = "unknown"
    coverage = Counter()
    for frame in sorted(frames):
        while change is not None and change[0] <= frame:
            mask = change[1]
            change = next(changes, None)
        coverage[mask] += 1
    return dict(coverage)


def reduce(path, refresh_hz=72, perf3=False):
    track = json.loads(path.with_suffix(".json").read_bytes())
    vblanks, flips = read_kms(path.with_suffix(".trace.gz"))
    frames, timing, visible = {}, {}, {}
    projections, controller_events, stereo_events = {}, {}, {}
    bands, strip_times = {}, {}
    profiled_frames = set()
    with gzip.open(path.with_suffix(".direct.gz"), "rt") as log:
        for line in log:
            tag = line.partition(" ")[0]
            if tag == "DIRECT_NATIVE_TIMING":
                profiled_frames.add(int(re.search(r"\bframe=(\d+)", line)[1]))
                continue
            if tag not in ("DIRECT_ATW","A081_COMP_TIMING","DIRECT_FRAME","DIRECT_OPENXR","DIRECT_CONTROLLERS","DIRECT_ATW_BAND","DIRECT_BAND_TIMING"):
                continue
            d = dict(re.findall(r'(\w+)=([^\s]+)',line))
            if tag == "DIRECT_ATW":
                frames[int(d["frame"])]=d
            elif tag == "A081_COMP_TIMING" and d.get("gpu_duration_valid")=="1" and "gpu_duration_ns" in d and "frame" in d:
                timing[int(d["frame"])]=int(d["gpu_duration_ns"])/1e6
            elif tag == "DIRECT_CONTROLLERS":
                frame = int(d["frame"])
                controller_events[frame] = f"{d['hands']}/{d['visuals']}"
                stereo_events[frame] = (d.get("stereo") == "2" and d.get("source") == "isolated-replay"
                                        and d["hands"] == "3" and d["visuals"] == "3")
            elif tag == "DIRECT_BAND_TIMING":
                strip_times[int(d["scan"])] = (int(d["producer_ns"])/1e6, int(d["warp_ns"])/1e6)
            elif tag == "DIRECT_ATW_BAND":
                bands[int(d["scan"])]=d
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
        if name == "WearerEntryStress":
            expected = refresh_hz * (hi - lo) / 1e9
            if (min(vblanks.values()) > lo or max(vblanks.values()) < hi
                    or not math.floor(expected) - 1 <= len(ticks) <= math.ceil(expected) + 1):
                raise ValueError(f"incomplete {refresh_hz} Hz physical scan interval")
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
        if name == "WearerEntryStress":
            entry = report[name]
            if len(track["window_poses"]) != 3 or set(track["endpoints"]) != {"dock","system_ui"}:
                raise ValueError("incomplete three-window replay desktop")
            if not all(k in visible and k in timing for k in ids):
                raise ValueError("missing optical draw or GPU timestamp")
            geometry = track.get("entry_geometry", {})
            controls = geometry.get("controls", {})
            loaded = (len(geometry.get("window_normals", [])) == 3
                      and controls.get("grab") == 3 and controls.get("orb") == 3
                      and all(controls.get(k, 0) > 0 for k in ("close", "minimize", "curve"))
                      and any(r > 0 for r in geometry.get("dock_curve_radii_m", []))
                      and geometry.get("translation_m") == .04
                      and geometry.get("yaw_speed_deg_s") == 150)
            strips = sorted(k for k in ids if k in bands)
            abandoned = sum(
                bands[a]["source"] != bands[b]["source"] and bands[a]["published"] == "0"
                for a,b in zip(strips, strips[1:])
            )
            companion = any(visible[k]["companion_model"] != "none" for k in ids)
            peak = max(int(visible[k]["draws"])+int(bands.get(k,{}).get("draws",0)) for k in ids)
            measured_draws = bool(strips) and all("draws" in bands[k] for k in strips)
            opaque = any(int(v.get("opaque_cores",0)) or int(v.get("culled_scissor_px",0))
                         for k in ids for v in (visible[k],bands.get(k,{})))
            chain = longest_chain = 0
            for k in ids:
                chain = chain+1 if frames[k]["reuse_fallback"]=="1" else 0
                longest_chain = max(longest_chain,chain)
            strip_gpu = dist([timing[k] for k in strips])
            split = [strip_times[k] for k in strips if k in strip_times]
            entry["native_pass_profiled"] = not profiled_frames.isdisjoint(ids)
            entry["band_gpu"] = dist([producer for producer, _ in split])
            entry["warp_after_band_gpu"] = dist([warp for _, warp in split])
            scene_gpu = entry["native_gpu"]["p95_ms"]
            masks = Counter(frames[k].get("reuse_reject_mask","unavailable") for k in ids)
            entry.update(native_probe=all(frames[k].get("native_probe")=="1" for k in ids), draws_max=peak, strip_draw_counts_present=measured_draws,
                         opaque_acceleration=opaque, warp_plus_band_gpu=strip_gpu,
                         longest_fallback=longest_chain, reject_mask_counts=masks,
                         companion_present=companion, abandoned_jobs=abandoned,
                         entry_geometry=geometry, trace_sha256=track.get("trace_sha256"),
                         renderer_sha256=track.get("renderer_sha256"),
                         gates=dict(scene_present=loaded and companion, complete_jobs=bool(strips) and abandoned==0,
                                    draws=measured_draws and peak<=100, opaque=opaque,
                                    scene_gpu=scene_gpu is not None and scene_gpu<=25,
                                    warp_band=bool(strips) and strip_gpu["p99_ms"] < (13.89 if refresh_hz == 72 else 1000 / refresh_hz),
                                    no_cascade=longest_chain<2, zero_misses=entry["missed_vblanks"]==0))
            if perf3:
                entry["controller_coverage"] = controller_coverage(ids, controller_events)

                entry["isolated_stereo_hands"] = controller_coverage(ids, stereo_events).get(True, 0)
                costs = {
                    "band_before_warp": [producer for producer, _ in split],
                    "warp_plus_band": [timing[k] for k in strips],
                    "forced_native": [timing[k] for k in ids if frames[k]["mode"] == "scene"],
                }
                entry["p95_ns"] = {key: gpu_percentile_ns(values, 95) for key, values in costs.items()}
                entry["p99_ns"] = {key: gpu_percentile_ns(values, 99) for key, values in costs.items()}
                for key in ("band_before_warp", "warp_plus_band"):
                    p99 = entry["p99_ns"][key]
                    entry["gates"][key + "_deadline"] = p99 is not None and p99 < (13_890_000 if refresh_hz == 72 else 1e9 / refresh_hz)
                entry["gates"]["full_scan_interval"] = entry["physical_vblanks"] == 4 * refresh_hz
                entry["gpu_ms_per_s"] = sum(timing[k] for k in ids) / ((hi - lo) / 1e9)

    return dict(segments=report, scenario=track.get("scenario", "desktop"),
                playback=track.get("playback"), video_size=track.get("video_size"),
                window_coverage=track.get("window_coverage"), fourcc=track.get("fourcc"),trace_onset_uncertainty_ms=round((onset_hi-onset_lo)/1e6,3),
                input_missed_ticks=track["missed_ticks_delta"],input_backpressure=track["backpressure_delta"],
                raw_sha256={ext:hashlib.sha256(path.with_suffix(ext).read_bytes()).hexdigest()
                            for ext in (".json",".trace.gz",".direct.gz")}),per_frame

def validate_native(scan, native):
    if (native["native_pass_profiled"] or scan["native_probe"] or not native["native_probe"]
            or native["warp_frames"] or not native["native_frames"] or not native["gates"]["scene_present"]
            or any(not scan[key] or native[key] != scan[key] for key in ("renderer_sha256", "trace_sha256"))
            or native["entry_geometry"] != scan["entry_geometry"]):
        raise ValueError("incompatible native reference capture")


def perf3_comparison(control, candidate, control_native, candidate_native):
    comparisons = {}
    for name in ("band_before_warp", "warp_plus_band", "forced_native"):
        a, b = (control_native, candidate_native) if name == "forced_native" else (control, candidate)
        for arm in (a, b):
            if (arm["native_pass_profiled"] or not arm["gates"]["full_scan_interval"]
                    or arm["band_gpu"]["n"] != arm["warp_plus_band_gpu"]["n"]):
                raise ValueError("incomplete or instrumented PERF3 sample")
        before, after = a["p95_ns"][name], b["p95_ns"][name]
        if before is None or after is None:
            raise ValueError(f"missing PERF3 timestamps for {name}")
        comparisons[name] = dict(before_ns=before, after_ns=after, passed=after < before)
    return comparisons


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    parser.add_argument("summary",type=Path)
    parser.add_argument("frames",type=Path)
    parser.add_argument("--require-wearer-entry", metavar="MTF_COMPARISON", type=Path,
                        help="fail unless the complete wearer stress and all 18 RGB sites pass")
    parser.add_argument("--native-reference", metavar="CAPTURE", type=Path,
                        help="independent isolated --replay-native-scenes pass of the same motion")
    parser.add_argument("--production-reference", metavar="CAPTURE", type=Path,
                        help="installed production renderer running the same measured entry")
    parser.add_argument("--production-native-reference", metavar="CAPTURE", type=Path,
                        help="matching forced-native capture of the installed Phase 1 renderer for PERF3")
    parser.add_argument("--refresh-hz", choices=(72, 90), default=72, type=int,
                        help="requested physical panel mode for the scan count and Warp deadline")
    parser.add_argument("--perf3-thermals", nargs=4, type=Path,
                        metavar=("CONTROL_SCAN", "CANDIDATE_SCAN", "CONTROL_NATIVE", "CANDIDATE_NATIVE"),
                        help="1 Hz TSVs for both paired workloads in the PERF3 profile")
    parser.add_argument("--perf3-wearer-entry", action="store_true",
                        help="score the PERF3 entry gates with the steady physical and forced-native captures")
    args=parser.parse_args()
    if args.perf3_wearer_entry and (args.refresh_hz not in (72, 90) or not args.require_wearer_entry):
        parser.error("--perf3-wearer-entry requires a 72 or 90 Hz profile and --require-wearer-entry")
    if args.perf3_wearer_entry != bool(args.perf3_thermals):
        parser.error("--perf3-wearer-entry requires --perf3-thermals and vice versa")
    if args.perf3_wearer_entry and not (args.production_reference and args.production_native_reference):
        parser.error("PERF3 requires both Phase 1 reference captures")
    if args.production_native_reference and not args.perf3_wearer_entry:
        parser.error("--production-native-reference requires --perf3-wearer-entry")
    if args.require_wearer_entry and not args.native_reference:
        parser.error("--require-wearer-entry needs a separate --native-reference capture")
    report,rows=reduce(args.capture, args.refresh_hz, args.perf3_wearer_entry)
    if args.production_reference:
        production = reduce(args.production_reference, args.refresh_hz, args.perf3_wearer_entry)[0]["segments"]["WearerEntryStress"]
        candidate = report["segments"]["WearerEntryStress"]
        if (production["native_probe"] or not production["gates"]["scene_present"]
                or not production["renderer_sha256"] or production["renderer_sha256"] == candidate["renderer_sha256"]
                or not production["trace_sha256"] or production["trace_sha256"] != candidate["trace_sha256"]
                or production["entry_geometry"] != candidate["entry_geometry"]):
            raise ValueError("incompatible production comparison capture")
        report["production_reference"] = production
    if args.native_reference:
        sample = reduce(args.native_reference, args.refresh_hz, args.perf3_wearer_entry)[0]["segments"]["WearerEntryStress"]
        active = report["segments"]["WearerEntryStress"]
        validate_native(active, sample)
        active["native_reference_gpu"] = sample["native_gpu"]
        active["native_reference_draws_max"] = sample["draws_max"]
        active["gates"]["draws"] &= sample["draws_max"] <= 100
        active["gates"]["scene_gpu"] = (sample["native_gpu"]["p95_ms"] <= 25 and
            (not active["native_frames"] or active["native_gpu"]["p95_ms"] <= 25))
        if args.perf3_wearer_entry:
            control_native = reduce(args.production_native_reference, args.refresh_hz, True)[0]["segments"]["WearerEntryStress"]
            validate_native(production, control_native)
            hands_a, hands_b = control_native["controller_coverage"], sample["controller_coverage"]
            report["forced_native_controller_frames"] = {"control": hands_a, "candidate": hands_b}
            # A renderer that silently loses the replay hands renders a different workload.
            active["gates"]["forced_native_controller_state"] = (
                both_hands_rendered(control_native) and both_hands_rendered(sample))
            paired = perf3_comparison(production, active, control_native, sample)
            # Retain standalone band percentiles as diagnostics. The combined scan
            # includes the producer and measures the cost paid at presentation.
            for key in ("warp_plus_band", "forced_native"):
                active["gates"][key + "_p95_improved"] = paired[key]["passed"]
            active["gates"]["warp_plus_band_p99_improved"] = (
                active["p99_ns"]["warp_plus_band"] < production["p99_ns"]["warp_plus_band"])
            active["gates"]["total_gpu_ms_per_s_improved"] = active["gpu_ms_per_s"] < production["gpu_ms_per_s"]
            # The PERF3 deadline above uses device nanoseconds before display rounding.
            active["phase1_timing_gates"] = {key: active["gates"].pop(key) for key in ("scene_gpu", "warp_band")}
            compare = runpy.run_path(str(Path(__file__).resolve().parents[2] / "lumen-bench/thermal-pair.py"))["compare"]
            scan_a, scan_b, native_a, native_b = args.perf3_thermals
            temperatures = {"scan": compare(scan_a, scan_b), "forced_native": compare(native_a, native_b)}
            required_probes = {"gpu-top-thermal", "gpu-bottom-thermal"}
            if any(set(row["probes"]) != required_probes for row in temperatures.values()):
                raise ValueError("PERF3 needs the two named GPU temperature probes")
            active["gates"]["matched_thermal"] = all(row["thermal_admitted"] for row in temperatures.values())
            report["perf3_thermal"] = temperatures
            report["perf3_gpu_p95"] = paired
            report["wearer_entry_profile"] = "L6.PERF3"
    if args.require_wearer_entry:
        entry = report["segments"].get("WearerEntryStress", {})
        comparison = json.loads(args.require_wearer_entry.read_bytes())["comparison"]
        sites = {(row["eye"], row["region"], row["channel"]) for row in comparison}
        expected = {(eye, region, channel) for eye in (0,1)
                    for region in ("left","center","right") for channel in "RGB"}
        mtf_ok = sites == expected and len(comparison) == 18 and all(
            row["passed"] and row["after"] >= row["before"] for row in comparison)
        if not entry:
            raise ValueError("missing WearerEntryStress segment")
        gates = entry["gates"]
        gates["rgb_mtf50"] = mtf_ok
        entry["mtf50_compared_sites"] = len(sites)
        report["passed"] = all(gates.values())
    args.summary.write_text(json.dumps(report,indent=2)+"\n")
    args.frames.write_bytes(gzip.compress(json.dumps(rows,separators=(",",":")).encode(),mtime=0))
    if args.require_wearer_entry:
        if not report["passed"]:
            raise SystemExit("WearerEntryStress failed: " + ", ".join(k for k,v in gates.items() if not v))
