#!/usr/bin/env python3
"""Reduce one private KMS/Turnip capture to anonymous section, frame and GPU draw data."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from draw_table import compact

NS = 1_000_000_000
SAFE = re.compile(r"^[a-z][a-z0-9_]{0,48}$")
SHADER = re.compile(r"^[a-f0-9]{40,64}$")
MS = 1_000_000


def ms(value):
    return None if value is None else round(value / MS, 6)


def distribution(values):
    values = sorted(v for v in values if v is not None)
    return {
        "n": len(values),
        "p50_ms": ms(median(values)) if values else None,
        "p95_ms": ms(values[math.ceil(len(values) * 0.95) - 1]) if values else None,
    }


def histogram(counts, fields):
    return [dict(zip(fields, k), count=v) for k, v in sorted(counts.items())]


def numbers(line):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)(?=\s|$)", line)}


def trace_frames(file):
    """Read a JSON array incrementally, retaining one trace frame and a bounded read buffer."""
    decoder = json.JSONDecoder()
    buf, started = "", False
    while True:
        buf = buf.lstrip()
        if not buf:
            buf = file.read(131072)
            if not buf:
                raise ValueError("incomplete Turnip JSON array")
            continue
        if not started:
            if buf[0] != "[":
                raise ValueError("expected Turnip JSON array")
            started, buf = True, buf[1:]
            continue
        if buf[0] == ",":
            buf = buf[1:]
            continue
        if buf[0] == "]":
            if buf[1:].strip() or file.read().strip():
                raise ValueError("trailing Turnip data")
            return
        try:
            frame, end = decoder.raw_decode(buf)
        except json.JSONDecodeError:
            addition = file.read(131072)
            if not addition:
                raise ValueError("truncated Turnip frame")
            buf += addition
            continue
        yield frame
        buf = buf[end:]


def json_lines(path):
    with path.open() as source:
        return [json.loads(line) for line in source if line.startswith("{")]


def signature(path):
    h = 14695981039346656037
    for x in path.read_bytes():
        h = ((h ^ x) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def shader_files(paths):
    out = defaultdict(set)
    for path in paths:
        for f in path.glob("*.spv"):
            if re.fullmatch(r"[a-z][a-z0-9-]*", f.stem):
                out[signature(f)].add(f.stem)
    return out


def family(names):
    """A pipeline class can contain several surfaces or multiple client types."""
    if not names:
        return "unidentified_shader"
    categories = set()
    for name in names:
        if name.startswith("atw"):
            c = "asynchronous_warp"
        elif "backdrop" in name or "fused" in name or "with-sky" in name:
            c = "fused_background_and_surfaces"
        elif "sky" in name:
            c = "sky_or_camera_background"
        elif name.startswith("body-"):
            c = "companion_body_or_halo"
        elif "opaque" in name or name == "flat-core":
            c = "opaque_surface"
        elif "glass" in name:
            c = "untextured_surfaces_including_companion"
        elif "window" in name or "planar" in name or "band" in name:
            c = "textured_surfaces"
        elif "projection" in name:
            c = "projection"
        else:
            c = "other_shader"
        categories.add(c)
    return next(iter(categories)) if len(categories) == 1 else "ambiguous_shader_family"


class Direct:
    def __init__(self, path):
        self.frames, self.timing, self.camera, self.atw, self.presents = {}, {}, {}, {}, {}
        self.counters, self.vblank_events, self.audit, self.images = [], [], defaultdict(list), Counter()
        self.swapchains, self.validation, self.cleanup = [], None, None
        self.validation_ids, self.audit_manifest_warnings = Counter(), 0
        modules, pipelines = {}, {}
        next_pipeline = 0
        self.companions, pending_companion = {}, None
        self.bands = {}
        for line in path.open():
            tag = line.partition(" ")[0]
            if tag == "DIRECT_FRAME":
                d = numbers(line)
                if d["frame_id"] in self.frames:
                    raise ValueError("duplicate Direct frame")
                self.frames[d["frame_id"]] = d
                if pending_companion is not None:
                    self.companions[d["frame_id"]] = pending_companion
                    pending_companion = None
            elif tag == "COMPANION_CHECK":
                m = re.fullmatch(
                    r"COMPANION_CHECK hidden=([01]) requested=(?:Some\((Crystal|Bird|Porcelain|Dot|Capsule)\)|None) emitted=(?:Some\((Crystal|Bird|Porcelain|Dot|Capsule)\)|None) halo=(true|false) incoming=(true|false)\s*",
                    line,
                )
                if not m or pending_companion is not None:
                    raise ValueError("unexpected companion emission sample")
                pending_companion = (int(m[1]), m[2] or "None", m[3] or "None", m[4] == "true")
            elif tag == "DIRECT_ATW_BAND":
                b = numbers(line)
                self.bands[b["scan"]] = b
            elif tag == "DIRECT_QSP1":
                d = numbers(line)
                self.camera[d["frame_id"]] = d
            elif tag == "A081_COMP_TIMING":
                d = numbers(line)
                self.timing[d["frame"]] = d
            elif tag == "DIRECT_ATW":
                d = numbers(line)
                mode = re.search(r" mode=(scene|warp|untracked) ", line)
                if not mode:
                    raise ValueError("unknown ATW mode")
                self.atw[d["frame"]] = dict(d, mode=mode[1])
            elif tag == "COMP_DISPLAY_COUNTER":
                d = numbers(line)
                if d["count"] > 0:
                    self.counters.append((d["observed_ns"], d["count"]))
            elif tag == "COMP_PRESENT_OBSERVED":
                d = numbers(line)
                if d["id"] in self.presents and self.presents[d["id"]] != d:
                    raise ValueError("conflicting presentation timestamps")
                self.presents[d["id"]] = d
            elif tag == "COMP_VBLANK_EVENT":
                self.vblank_events.append(numbers(line)["host_observed_ns"])
            elif tag == "DIRECT_VALIDATION":
                self.validation = numbers(line)
            elif tag == "VULKAN_VALIDATION:":
                # Publish only stable identifiers; free-form layer messages may contain private paths.
                ids = re.findall(r"\bVUID-[a-zA-Z0-9]+-[a-zA-Z0-9_]+-[0-9]{5}\b", line)
                self.validation_ids.update(set(ids))
                if "image_audit" in line and "disable_environment" in line:
                    self.audit_manifest_warnings += 1
            elif tag == "IMAGE_AUDIT":
                d = numbers(line)
                if line.startswith("IMAGE_AUDIT image ") and d["result"] == 0:
                    self.images[(d["width"], d["height"], d["format"], d["usage"])] += 1
                if line.startswith("IMAGE_AUDIT swapchain ") and d["result"] == 0:
                    self.swapchains.append(
                        {k: d[k] for k in ["height", "width", "format", "usage", "layers", "min_images"]}
                    )
            elif tag == "XR_DESKTOP_CLEANUP=1":
                d = json.loads(line.partition(" ")[2])
                self.cleanup = {k: d[k] for k in ["capture_count", "component_count", "window_count"]}
            elif tag == "DRAW_AUDIT":
                _, event, rest = line.rstrip().split(" ", 2)
                v = dict(entry.split("=", 1) for entry in rest.split())
                if event == "shader":
                    if not re.fullmatch("[a-f0-9]{16}", v["spirv"]):
                        raise ValueError("invalid module signature")
                    modules[v["module"]] = v["spirv"]
                elif event == "pipeline":
                    next_pipeline += 1
                    pipelines[v["handle"]] = (next_pipeline, modules[v["fs"]])
                elif event == "draw":
                    # Replace the device handle with its pipeline creation ordinal.
                    p, fnv = pipelines[v["pipeline"]]
                    audit = self.audit[int(v["pass"])]
                    if int(v["draw"]) != len(audit):
                        raise ValueError("non-contiguous command recording")
                    audit.append(
                        {
                            "pipeline_ordinal": p,
                            "spirv_fnv64": fnv,
                            **{k: int(v[k]) for k in ["count", "x", "y", "w", "h"]},
                        }
                    )
        self.counters.sort()

    def scanout(self, start, end):
        samples = [(ns, v) for ns, v in self.counters if start <= ns <= end]
        if len(samples) < 2:
            return None
        if any(a[1] > b[1] for a, b in zip(samples, samples[1:])):
            raise ValueError("decreasing display counter in a measurement window")
        (lo, first), (hi, last) = samples[0], samples[-1]
        spans = list(self.presents.values())
        # Count all presentation-completion brackets that can overlap this exact counter window.
        possible = sum(d["lower_ns"] < hi and d["upper_ns"] > lo for d in spans)
        inside = sum(lo < d["lower_ns"] <= d["upper_ns"] <= hi for d in spans)
        steps = last - first
        return {
            "duration_ms": ms(hi - lo),
            "vblank_counter_increment": steps,
            "counter_hz": round(steps * NS / (hi - lo), 3) if hi > lo else None,
            "present_completions_wholly_in_window": inside,
            "present_completions_possibly_in_window": possible,
            "refreshes_minus_possible_completions": steps - possible,
            "refreshes_minus_certain_completions": steps - inside,
            "host_observed_vblank_events": sum(lo < t <= hi for t in self.vblank_events),
        }


IB_STAGES = ("binning_ib", "draw_ib_gmem", "draw_ib_sysmem")


def ib_durations(events):
    starts, totals = {}, {}
    for e in events:
        kind, _, stage = e["event"].partition("_")
        if stage not in IB_STAGES:
            continue
        tick = int(e["time_ns"])
        if kind == "start":
            if stage in starts:
                raise ValueError("nested indirect-buffer intervals")
            starts[stage] = tick
        elif kind == "end":
            if stage not in starts or tick < starts[stage]:
                raise ValueError("unpaired indirect-buffer timestamps")
            totals[stage] = totals.get(stage, 0) + tick - starts.pop(stage)
    if starts:
        raise ValueError("incomplete indirect-buffer timestamps")
    return totals


def render_spans(events):
    passes, active = [], None
    for e in events:
        name = e["event"]
        if name == "start_render_pass":
            if active is not None:
                raise ValueError("nested render passes")
            active = {"start": e, "draws": []}
        elif name == "start_draw" and active is not None:
            if "draw" in active:
                raise ValueError("nested trace draws")
            active["draw"] = e
        elif name == "end_draw" and active is not None:
            st = active.pop("draw")
            params = st["params"]
            shader = params["fs_sha1"]
            if shader and not SHADER.fullmatch(shader):
                raise ValueError("unexpected Turnip shader identifier")
            ns = int(e["time_ns"]) - int(st["time_ns"])
            if ns < 0:
                raise ValueError("negative draw interval")
            active["draws"].append((int(params["count"]), shader, ns))
        elif name == "end_render_pass":
            if active is None or "draw" in active:
                raise ValueError("incomplete draw or pass")
            active["end"] = e
            passes.append(active)
            active = None
    if active is not None:
        raise ValueError("incomplete render pass")
    return passes


def match_audit(commands, draws, submitted):
    if not commands or submitted != len(commands):
        return None
    # Turnip can replay a GPU draw for each GMEM bin. Qualify only complete command-ordinal
    # sequences whose index counts match every interval. Never divide a pass among surfaces.
    if len(draws) % len(commands) or not draws:
        return None
    if any(count != commands[i % len(commands)]["count"] for i, (count, _, _) in enumerate(draws)):
        return None
    return commands


def read_sections(path):
    sections, control = [], {}
    for data in json_lines(path):
        if "scene" not in data:
            if "cpu_before" in data:
                for prefix in ["cpu_before", "cpu_after"]:
                    control[prefix] = {
                        k: int(v) for k, v in re.findall(r"^(\w+) (\d+)$", data[prefix], re.M)
                    }
                control["quota_us_per_period"] = list(map(int, data["quota"].split()))
                control["widget_surfaces_after_recovery"] = int(data["widgets"])
            continue
        if not SAFE.fullmatch(data["scene"]):
            raise ValueError("unsafe scene label")
        s = {k: int(data[k]) for k in ["start", "end", "begin_ns", "end_ns"]}
        s.update(name=data["scene"], index=len(sections) + 1)
        sections.append(s)
    # The kill lies after the saturation end marker and before the recovery
    # sample. Include this entire interval without inventing a kill timestamp.
    expanded = []
    for s in sections:
        if expanded and expanded[-1]["name"] == "saturated" and s["name"] == "recovered":
            before = expanded[-1]
            if before["end"] < s["start"] and before["end_ns"] < s["begin_ns"]:
                expanded.append(
                    {
                        "name": "kill_to_recovery",
                        "start": before["end"],
                        "end": s["start"],
                        "begin_ns": before["end_ns"],
                        "end_ns": s["begin_ns"],
                    }
                )
        expanded.append(s)
    for nr, s in enumerate(expanded, 1):
        s["index"] = nr
    return expanded, control


def read_trace(path, direct, selected):
    frames, draws, aliases = {}, [], defaultdict(set)
    serial, matched_audit, missed_audit = 0, 0, 0
    configs = Counter()
    all_pass_counts = Counter()
    with gzip.open(path, "rt") as f:
        for trace in trace_frames(f):
            frame = int(trace["frame"]) + 1
            events = [e for batch in trace["batches"] for e in batch["events"]]
            passes = render_spans(events)
            if frame in direct.frames:
                all_pass_counts[len(passes)] += 1
            total = 0
            for p in passes:
                serial += 1
                first, last = p["start"], p["end"]
                params = first["params"]
                ns = int(last["time_ns"]) - int(first["time_ns"])
                if ns < 0:
                    raise ValueError("negative pass interval")
                total += ns
                shader_cfg = (
                    int(params["width"]),
                    int(params["height"]),
                    params["ubwc"],
                    int(params["attachment_count"]),
                    int(params["loadCPP"]),
                    int(params["storeCPP"]),
                    str(last["params"].get("tiledRender", "")),
                )
                if frame in direct.frames:
                    configs[shader_cfg] += 1
                joined = match_audit(
                    direct.audit.get(serial), p["draws"], int(last["params"]["drawCount"])
                )
                if serial in direct.audit:
                    if joined:
                        matched_audit += 1
                    else:
                        missed_audit += 1
                for ordinal, (count, sha, duration) in enumerate(p["draws"]):
                    c = joined[ordinal % len(joined)] if joined else {}
                    if c and sha:
                        aliases[sha].add(c["spirv_fnv64"])
                    if frame not in selected:
                        continue
                    draws.append(
                        {
                            "frame": frame,
                            "section": selected[frame],
                            "pass_serial": serial,
                            "gpu_ordinal": ordinal,
                            "cmd_ordinal": ordinal % len(joined) if joined else None,
                            "indices": count,
                            "fs_shader": sha,
                            "gpu_draw_ns": duration,
                            "pipeline_ordinal": c.get("pipeline_ordinal"),
                            "spirv_fnv64": c.get("spirv_fnv64"),
                            **{k: c.get(k) for k in ("x", "y", "w", "h")},
                        }
                    )
            if frame in direct.frames:
                if frame in frames:
                    raise ValueError("duplicate matched Turnip frame")
                frames[frame] = {
                    "passes": len(passes),
                    "turnip_gpu_ns": total,
                    "ib": ib_durations(events),
                    "has_draw_timestamps": all(
                        p["draws"] or int(p["end"]["params"]["drawCount"]) == 0 for p in passes
                    ),
                    "copy_to_image": sum(e["event"] == "start_copy_buffer_to_image" for e in events),
                }
    return frames, draws, aliases, configs, all_pass_counts, matched_audit, missed_audit


def transitions(section, direct, traces, apps):
    ids = range(section["start"] + 1, section["end"] + 1)
    starts = [i for i in ids if direct.frames[i]["transition_ms"] == 0]
    if len(starts) != 1:
        return {"observed": False, "transition_resets": len(starts)}
    first = starts[0]
    t = direct.frames[first]["latch_ns"]
    captured = [i for i in ids if t <= direct.frames[i]["latch_ns"] < t + 600 * MS]
    if first - 1 not in direct.frames or direct.frames[section["end"]]["latch_ns"] < t + 600 * MS:
        return {"observed": False, "reason": "missing transition boundary"}
    zero = direct.frames[first - 1]
    final = direct.frames[captured[-1]]
    ready = any(e["event"] == "ready" and e["ns"] <= t for e in apps) and all(
        any(e["event"] == "draw" and e["window"] == w and e["ns"] < t for e in apps) for w in (0, 1)
    )
    return {
        "observed": True,
        "first_frame": first,
        "last_frame": captured[-1],
        "frames": len(captured),
        "gpu_pass": distribution(traces[i]["turnip_gpu_ns"] for i in captured if i in traces),
        "gtk_draws_by_window": [
            sum(e["event"] == "draw" and e["window"] == w and t <= e["ns"] < t + 600 * MS for e in apps)
            for w in (0, 1)
        ]
        if ready
        else None,
        "gtk_portal_schemes": [
            int(e["scheme"])
            for e in apps
            if e["event"] == "portal" and section["begin_ns"] <= e["ns"] < section["end_ns"]
        ]
        if ready
        else None,
        "sky_upload_bytes": final["sky_upload_bytes"] - zero["sky_upload_bytes"],
        "panel_upload_bytes": final["panel_upload_bytes"] - zero["panel_upload_bytes"],
        "panel_copy_regions": final["copy_regions"] - zero["copy_regions"],
        "turnip_copies_to_image": sum(traces[i]["copy_to_image"] for i in captured)
        if all(i in traces for i in captured)
        else None,
    }


def write_csv(path, rows):
    with path.open("wb") as file, gzip.GzipFile(fileobj=file, filename="", mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf8", newline="") as text:
            writer = csv.DictWriter(text, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


def checksum(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
        return h.hexdigest()


def write_display_evidence(output, label, direct, sections, report):
    # One origin for all public clocks. Present IDs and counter differences are session-local.
    origin = direct.frames[min(direct.frames)]["latch_ns"]
    baseline = direct.counters[0][1] if direct.counters else 0
    samples = []
    for tick, count in direct.counters:
        samples.append(("counter", tick - origin, None, count - baseline, None))
    for p in direct.presents.values():
        lower = p["lower_ns"] - origin if p["lower_ns"] else None
        samples.append(("present", p["upper_ns"] - origin, p["id"], None, lower))
    for tick in direct.vblank_events:
        samples.append(("host_vblank", tick - origin, None, None, None))
    samples.sort(key=lambda row: row[1])
    columns = ("event", "relative_ns", "present_id", "counter_delta", "present_lower_relative_ns")
    path = output / f"{label}-display.csv.gz"
    if samples:
        write_csv(path, [dict(zip(columns, row)) for row in samples])
        report["display_csv"] = {"rows": len(samples), "file": path.name, "sha256": checksum(path)}
    else:
        report["display_csv"] = None
    for raw, public in zip(sections, report["sections"]):
        if raw["index"] != public["id"] or raw["name"] != public["scene"]:
            raise ValueError("display evidence section mismatch")
        public["window_begin_relative_ns"] = raw["begin_ns"] - origin
        public["window_end_relative_ns"] = raw["end_ns"] - origin


def companion_visibility(direct, sections):
    controls = [s for s in sections if s["name"].startswith("control_")]
    if not controls:
        return None
    proof = []
    for s in controls:
        signatures = Counter()
        for i in range(s["start"] + 1, s["end"] + 1):
            f = direct.frames[i]
            signatures[(f["visible"], f["draws"], f["submitted_indices"])] += 1
        sample = Counter(
            direct.companions[i] for i in range(s["start"] + 1, s["end"] + 1) if i in direct.companions
        )
        proof.append(
            {
                "section": s["index"],
                "scene": s["name"],
                "emission_samples": histogram(sample, ["hidden", "requested", "emitted", "halo"]),
                "submission_signatures": histogram(
                    signatures, ["visible_surfaces", "draws", "submitted_indices"]
                ),
            }
        )
    return {
        "geometry_visibility": "Sampled renderer emission is reported when available. Eye-pixel evidence is separate; global draw counts alone cannot establish visible geometry.",
        "skin_delta_acceptance": "Check emitted model and pixels for each request before accepting the scene timing as a visible-body cost.",
        "observed_submission_signatures": proof,
    }


def analyze(args):
    cap = args.capture
    if not (cap / "READY").is_file():
        raise ValueError("capture has no READY marker")
    if not SAFE.fullmatch(args.label):
        raise ValueError("unsafe run label")
    direct = Direct(cap / "direct.log")
    sections, cpu = read_sections(cap / "sections.jsonl")
    apps = json_lines(cap / "app.log")
    selected = {}
    for s in sections:
        for i in range(s["start"] + 1, s["end"] + 1):
            if i in selected or i not in direct.frames:
                raise ValueError("overlapping sections or missing Direct frame")
            selected[i] = s["index"]
    trace, draws, aliases, configs, counts, matched, missed = read_trace(
        cap / "turnip.jsonl.gz", direct, selected
    )
    modules = shader_files(args.spv_dir)
    for other in args.shader_map:
        data = json.loads(other.read_text())
        for key, vals in data["turnip_fs_to_spirv"].items():
            aliases[key].update(vals)
        for key, vals in data["known_spirv_modules"].items():
            modules[key].update(vals)
    # Only include digests seen by the driver. Classify by source only on a unique match.
    totals = defaultdict(Counter)
    source_totals = defaultdict(Counter)
    for row in draws:
        fs = row["fs_shader"]
        candidates = aliases.get(fs, set())
        fnv = row["spirv_fnv64"] or (next(iter(candidates)) if len(candidates) == 1 else None)
        names = modules.get(fnv, set())
        row["spirv_modules"] = "|".join(sorted(names))
        row["shader_family"] = family(names)
        totals[row["frame"]][row["shader_family"]] += row["gpu_draw_ns"]
        source_totals[row["frame"]][fs] += row["gpu_draw_ns"]
    categories = sorted({k for x in totals.values() for k in x})
    frames = []
    by_scene = defaultdict(list)
    atw_modes = Counter()
    counter_origins = {}
    for i in sorted(selected):
        sec = selected[i]
        d = direct.frames[i]
        a = direct.atw.get(i, {})
        t = direct.timing.get(i, {})
        tr = trace.get(i, {})
        p = direct.presents.get(i, {})
        mode = a.get("mode")
        if mode:
            atw_modes[mode] += 1
        relative_counter = None
        if a.get("counter_valid") == 1 and a.get("vblank", 0) > 0:
            relative_counter = a["vblank"] - counter_origins.setdefault(sec, a["vblank"])
        # Only release frame-relative time and pose status from the device-local clock.
        r = {
            "frame": i,
            "section": sec,
            "scene": sections[sec - 1]["name"],
            "relative_latch_ns": d["latch_ns"] - sections[sec - 1]["begin_ns"],
            "gpu_passes": tr.get("passes"),
            "turnip_pass_ns": tr.get("turnip_gpu_ns"),
            **{stage + "_ns": tr.get("ib", {}).get(stage) for stage in IB_STAGES},
            "draw_timestamps_available": tr.get("has_draw_timestamps"),
            "command_buffer_gpu_ns": t.get("gpu_duration_ns")
            if t.get("gpu_duration_valid") == 1
            else None,
            "present_observed": int(bool(p)),
            "present_bracket_ns": p["upper_ns"] - p["lower_ns"] if p else None,
            "source_mode": mode,
            "source_frame": a.get("source_frame"),
            "source_pose_age_ns": a["latch_ns"] - a["source_latch_ns"]
            if a.get("source_latch_ns", 0) > 0
            else None,
            "tracked": a.get("tracked"),
            "focus_original": a.get("focus_original"),
            "sensor_sample_age_at_latch_ns": a["latch_ns"] - a["sensor_sample_ns"]
            if a.get("sensor_sample_ns", 0) > 0
            else None,
            "tracker_packet_count": a.get("tracker_packets"),
            "relative_observed_vblank": relative_counter,
            "qsp1_fresh": direct.camera.get(i, {}).get("fresh"),
            "transition_ms": d.get("transition_ms"),
            "sky_bytes_total": d.get("sky_upload_bytes"),
            "panel_bytes_total": d.get("panel_upload_bytes"),
            "panel_regions_total": d.get("copy_regions"),
            "copy_buffer_to_image_events": tr.get("copy_to_image"),
            "submitted_draws": d.get("draws"),
            "ranked_draws": d.get("ordered_draws"),
            "indices": d.get("submitted_indices"),
            "reported_surface_px_l": d.get("surface_px_l"),
            "reported_surface_px_r": d.get("surface_px_r"),
            "reported_sky_px_l": d.get("sky_px_l"),
            "reported_sky_px_r": d.get("sky_px_r"),
            "occluded_l": d.get("occluded_l"),
            "occluded_r": d.get("occluded_r"),
        }
        frames.append(r)
        by_scene[r["scene"]].append(r)
    reports = []
    for s in sections:
        rows = [r for r in frames if r["section"] == s["index"]]
        ids = [r["frame"] for r in rows]
        shaders = sorted({key for i in ids for key in source_totals[i]})
        out = {
            "id": s["index"],
            "scene": s["name"],
            "first_frame": ids[0],
            "last_frame": ids[-1],
            "frames": len(ids),
            "turnip_gpu_pass": distribution(r["turnip_pass_ns"] for r in rows),
            "command_buffer_gpu": distribution(r["command_buffer_gpu_ns"] for r in rows),
            "ib_gpu_per_frame_when_observed": {
                stage: distribution(r[stage + "_ns"] for r in rows) for stage in IB_STAGES
            },
            "frames_with_command_draw_timestamps": sum(
                r["draw_timestamps_available"] is True for r in rows
            ),
            "scanout": direct.scanout(s["begin_ns"], s["end_ns"]),
            "shader_family_sum_per_frame": {
                k: distribution(
                    totals[i][k] for i in ids if i in trace and trace[i]["has_draw_timestamps"]
                )
                for k in categories
            },
            "turnip_shader_sum_per_frame": {
                k: distribution(
                    source_totals[i][k] for i in ids if i in trace and trace[i]["has_draw_timestamps"]
                )
                for k in shaders
            },
            "qsp1_logged_frames": sum(r["qsp1_fresh"] is not None for r in rows),
            "qsp1_fresh_frames": sum(r["qsp1_fresh"] == 1 for r in rows),
        }
        band_records = [direct.bands[i] for i in ids if i in direct.bands]
        if band_records:
            out["atw_bands"] = {
                "band_updates": len(band_records),
                "source_images_published": sum(b["published"] for b in band_records),
                "declared_band_counts": dict(Counter(b["total"] for b in band_records)),
                "warp_with_band_gpu": distribution(
                    trace[i]["turnip_gpu_ns"] for i in ids if i in direct.bands and i in trace
                ),
            }
        if s["name"].startswith("transition_"):
            out["transition_600ms"] = transitions(s, direct, trace, apps)
        if atw_modes:
            out["atw"] = {}
            for name in sorted(atw_modes):
                rr = [r for r in rows if r["source_mode"] == name]
                if rr:
                    out["atw"][name] = {
                        "frames": len(rr),
                        "gpu_pass": distribution(r["turnip_pass_ns"] for r in rr),
                        "source_pose_age": distribution(r["source_pose_age_ns"] for r in rr),
                        "sensor_sample_age_at_latch": distribution(
                            r["sensor_sample_age_at_latch_ns"] for r in rr
                        ),
                        "tracker_packet_counter_advances": sum(
                            b["tracker_packet_count"] > a["tracker_packet_count"]
                            for a, b in zip(rr, rr[1:])
                            if a["tracker_packet_count"] is not None
                            and b["tracker_packet_count"] is not None
                        ),
                        "tracked_frames": sum(r["tracked"] == 1 for r in rr),
                        "original_focus_frames": sum(r["focus_original"] == 1 for r in rr),
                    }
        reports.append(out)

    def delta(a, b):
        x = [r["turnip_pass_ns"] for r in by_scene[a] if r["turnip_pass_ns"] is not None]
        y = [r["turnip_pass_ns"] for r in by_scene[b] if r["turnip_pass_ns"] is not None]
        return ms(median(x) - median(y)) if x and y else None

    deltas = {
        k: delta("two_" + k, "two_light_only")
        for k in ("light_only", "optical_crystal_core", "origami_sky_bird", "porcelain_spirit")
    }
    seen_fns = {alias for fs in {r["fs_shader"] for r in draws} for alias in aliases.get(fs, ())}
    visibility = companion_visibility(direct, sections)
    if visibility is not None:
        visibility["observed_delta_vs_pooled_absent_ms"] = {
            k: delta("control_" + k, "control_absent")
            for k in ("light_only", "optical_crystal_core", "origami_sky_bird", "porcelain_spirit")
        }
    notes = json.loads(Path(__file__).with_name("capture-notes.json").read_text()).get(args.label, {})
    for section in reports:
        qualification = notes.get("sections", {}).get(section["scene"])
        if qualification:
            section["scene_condition_rejected"] = qualification
    data = {
        "capture": args.label,
        "renderer_input_record": {"index": "renderer-inputs.json", "capture": args.label},
        "input_sha256": {
            k: checksum(cap / k)
            for k in ["direct.log", "turnip.jsonl.gz", "app.log", "sections.jsonl", "monitor.log"]
        },
        "direct_frames": len(direct.frames),
        "all_direct_frames_with_turnip": len(trace),
        "all_matched_frame_pass_counts": {str(k): v for k, v in sorted(counts.items())},
        "all_matched_pass_configs": histogram(
            configs, ["width", "height", "ubwc", "attachments", "load_cpp", "store_cpp", "tiled"]
        ),
        "image_allocation_audit_observed": bool(direct.images),
        "successful_image_creation_records": sum(direct.images.values()),
        "swapchains": direct.swapchains or None,
        "additional_color_image_allocations": histogram(
            Counter({k: v for k, v in direct.images.items() if k[3] & 16}),
            ["width", "height", "format", "usage"],
        )
        if direct.images
        else None,
        "depth_image_allocations": histogram(
            Counter({k: v for k, v in direct.images.items() if k[3] & 32}),
            ["width", "height", "format", "usage"],
        )
        if direct.images
        else None,
        "validation_ids": dict(sorted(direct.validation_ids.items())),
        "diagnostic_layer_manifest_warnings": direct.audit_manifest_warnings,
        "validation_messages_at_exit": direct.validation,
        "wm_resources_at_exit": direct.cleanup,
        "cpu_fault_injection": cpu,
        "portal_dbus_schemes": list(
            map(int, re.findall(r"color-scheme.*?<uint32 (\d+)>", (cap / "monitor.log").read_text()))
        ),
        "sampled_render_passes_with_audit": len(direct.audit),
        "audit_passes_with_draw_join": matched,
        "audit_passes_without_draw_join": missed,
        "turnip_fs_to_spirv": {
            k: sorted(aliases[k]) for k in sorted({r["fs_shader"] for r in draws}) if k and aliases[k]
        },
        "known_spirv_modules": {k: sorted(modules[k]) for k in sorted(seen_fns) if modules[k]},
        "body_skin_gpu_pass_median_delta_vs_pooled_light_only_ms": deltas,
        "body_skin_delta_scope": "Scene timing conditioned on requested skin. Verify geometry emission and eye readback before accepting a visible-body performance threshold.",
        "controlled_companion_visibility": visibility,
        "halo_without_widget_minus_two_idle_median_ms": delta("halo_without_widget", "two_idle"),
        "working_including_widget_minus_two_idle_median_ms": delta("working", "two_idle"),
        "atw_section_frames_by_mode": dict(atw_modes),
        "sections": reports,
    }
    if "qualification" in notes:
        data["capture_qualification"] = notes["qualification"]
    args.output.mkdir(parents=True, exist_ok=True)
    for suffix, tab in [("frames", frames), ("draws", draws)]:
        if not tab:
            data[suffix + "_csv"] = None
            continue
        path = args.output / f"{args.label}-{suffix}.csv.gz"
        output_rows = list(compact(tab)) if suffix == "draws" else tab
        write_csv(path, output_rows)
        data[suffix + "_csv"] = {"rows": len(output_rows), "file": path.name, "sha256": checksum(path)}
        if suffix == "draws":
            data["draws_csv"]["gpu_intervals"] = len(tab)
    write_display_evidence(args.output, args.label, direct, sections, data)
    (args.output / f"{args.label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--label", required=True)
    p.add_argument(
        "--spv-dir",
        action="append",
        type=Path,
        default=[],
        help="directory of exact compiled SPIR-V modules, repeatable",
    )
    p.add_argument(
        "--shader-map",
        action="append",
        type=Path,
        default=[],
        help="other analyzed capture from the same driver for FS digest joins",
    )
    args = p.parse_args()
    res = analyze(args)
    print(
        f"{res['capture']}: {res['all_direct_frames_with_turnip']}/{res['direct_frames']} traced frames, {len(res['sections'])} sections, {(res.get('draws_csv') or {}).get('gpu_intervals',0)} GPU draw intervals"
    )


if __name__ == "__main__":
    main()
