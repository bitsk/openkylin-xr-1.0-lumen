#!/usr/bin/env python3
"""Summarize sampled scan intervals, real presents, uploads and cognitive slice load."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from analyze import Direct, numbers, checksum


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("captures", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("labels", nargs="+")
    a = ap.parse_args()
    scans, transitions, captures = [], [], {}
    for label in a.labels:
        d = json.loads((a.results / (label + ".json")).read_text())
        source = a.captures / ("merged" if label == "merged_before_flat_fix" else label)
        log = source / "direct.log"
        direct = Direct(log)
        series = list(direct.frames.values())
        first, last = series[0], series[-1]
        counter_names = ("sky_upload_bytes", "panel_upload_bytes", "copy_regions")
        cpu = d["cpu_fault_injection"]
        fault = None
        if "cpu_before" in cpu and "cpu_after" in cpu:
            fault = {
                "slice": "xr-cognitive.slice",
                "load": "four runnable CPU workers",
                "bridge_unit_workload": "supervised xr-agxrui-bridge agent protocol client",
                "quota_us_per_period": cpu["quota_us_per_period"],
                "counter_changes": {k: cpu["cpu_after"][k] - v for k, v in cpu["cpu_before"].items()},
                "widget_surfaces_after_recovery": cpu["widget_surfaces_after_recovery"],
                "recovered_scene_requires_docked_ack": any(s["scene"] == "recovered" for s in d["sections"]),
            }
            kernel_receipt = source / "slice-kill.json"
            if kernel_receipt.is_file():
                receipt = json.loads(kernel_receipt.read_text())
                if receipt["trigger"] != "cgroup.kill" or receipt["unit"] != fault["slice"]:
                    raise ValueError("unexpected kernel kill target")
                members = receipt["pre_kill_member_counts"]
                if not set(members).issubset({"lumen-steady-bridge.service", "lumen-steady-load.service"}):
                    raise ValueError("unrecognized member units")
                fault.update(operation="kernel cgroup.kill on the whole cognitive slice",
                             input_receipt_sha256=checksum(kernel_receipt),
                             pre_kill_member_counts=members, cpu_max=receipt["cpu_max"],
                             after_populated=receipt["after_populated"],
                             exit_observation_us=receipt["exit_observation_us"])
            else:
                fault.update(operation="SIGKILL to two service units within the slice",
                             units_signalled_SIGKILL=["lumen-steady-load.service", "lumen-steady-bridge.service"])
        capture = {
            "input_direct_sha256": d["input_sha256"]["direct.log"],
            "first_frame": first["frame_id"], "last_frame": last["frame_id"],
            "first_frame_cumulative_uploads": {k: first[k] for k in counter_names},
            "last_frame_cumulative_uploads": {k: last[k] for k in counter_names},
            "fault": fault,
        }
        client_log = source / "projection.log"
        if client_log.is_file():
            lines = client_log.read_text().splitlines()
            end = next((numbers(line) for line in lines if line.startswith("submitted_projection_frames=")), None)
            valid = next((re.fullmatch(r"validation_errors=(\d+) validation_warnings=(\d+) workload=(stereo_depth_alpha)", line) for line in lines if line.startswith("validation_errors=")), None)
            if valid and end:
                capture["openxr_client"] = {
                    "input_sha256": checksum(client_log),
                    "workload": valid[3],
                    "validation_errors": int(valid[1]),
                    "validation_warnings": int(valid[2]),
                    **{k: end[k] for k in ("submitted_projection_frames", "swapchains", "application_shaders", "application_semaphores", "application_image_allocations")},
                }
        opens = {}
        pending_certificates, certificates = [], {}
        with log.open() as f:
            for line in f:
                if line.startswith(("DIRECT_ATW_CERT ", "DIRECT_ATW_OCCLUDER ")):
                    fields = numbers(line)
                    kind = line.split(maxsplit=1)[0].removeprefix("DIRECT_ATW_").lower()
                    reason = re.search(r" reason=([a-z_]+)(?: |$)", line)
                    keep = ("eye", "native_px", "hidden_px", "focus_bounds_px", "solid_bits", "empty_bits", "transparent_px")
                    signature = (kind, reason[1] if reason else None, tuple((k, fields[k]) for k in keep if k in fields))
                    pending_certificates.append(signature)
                elif line.startswith("DIRECT_ATW ") and pending_certificates:
                    certificates[numbers(line)["frame"]] = pending_certificates
                    pending_certificates = []
                elif line.startswith("DIRECT_OPENXR "):
                    row = numbers(line)
                    opens[row["frame_id"]] = row["projection_layers"]
        for s in d["sections"]:
            blank = s.get("scanout") or {}
            key = dict(capture=label, section=s["id"], scene=s["scene"], rejected_scene_condition=s.get("scene_condition_rejected"))
            cert = Counter(k for i, records in certificates.items() if s["first_frame"] <= i <= s["last_frame"] for k in records)
            if cert:
                capture.setdefault("focus_certificate_samples", {})[str(s["id"]) + "_" + s["scene"]] = [
                    {"type": k[0], "reason": k[1], **dict(k[2]), "samples": n} for k, n in cert.items()
                ]
            before = direct.frames.get(s["first_frame"] - 1)
            after = direct.frames.get(s["last_frame"])
            scan = dict(key,
                rendered_frames=s["frames"], vblank_intervals=blank.get("vblank_counter_increment"),
                present_lower=blank.get("present_completions_wholly_in_window"),
                present_upper=blank.get("present_completions_possibly_in_window"),
                missed_lower=blank.get("refreshes_minus_possible_completions"),
                missed_upper=blank.get("refreshes_minus_certain_completions"),
                gpu_pass_p50_ms=s["turnip_gpu_pass"]["p50_ms"], gpu_pass_p95_ms=s["turnip_gpu_pass"]["p95_ms"],
                openxr_positive_layer_records=sum(v > 0 for i, v in opens.items() if s["first_frame"] <= i <= s["last_frame"]) if opens else None)
            for k in counter_names:
                scan[k] = after[k] - before[k] if before and after else None
            scans.append(scan)
            t = s.get("transition_600ms")
            if t is not None:
                windows = t.get("gtk_draws_by_window")
                transitions.append(dict(key, observed=t["observed"], frames=t.get("frames"),
                    gtk0=windows[0] if windows else None, gtk1=windows[1] if windows else None,
                    panel_bytes=t.get("panel_upload_bytes"), sky_bytes=t.get("sky_upload_bytes"),
                    panel_regions=t.get("panel_copy_regions"), turnip_copies=t.get("turnip_copies_to_image")))
        captures[label] = capture
    (a.results / "operational-summary.json").write_text(json.dumps({
        "measurement": "Per-scene uploads include first frame deltas. Lifetime counters include startup. Present bounds come from completion polls and actual hardware vblank readings; boundary uncertainty can yield a signed deficit of -1.",
        "fault_scope": "Cgroup CPU throttling and agent-bridge child death are observed in benchmark runs carrying CPU samples. The DSH inference worker has no separate kill test in these captures. The kill interval includes the wait for docked acknowledgement and settling.",
        "captures": captures,
    }, indent=2) + "\n")
    write_csv(a.results / "presentation-uploads.csv", scans)
    write_csv(a.results / "transition-uploads.csv", transitions)


if __name__ == "__main__":
    main()
