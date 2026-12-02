#!/usr/bin/env python3
"""Generate the concise MIX acceptance index from completed, checksummed measurements."""
import argparse
import csv
import gzip
from collections import Counter, defaultdict
from statistics import median
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def performance(data):
    return {k: data[k] for k in ("n", "p50_ms", "p95_ms")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    a = parser.parse_args()
    root = a.results
    ops = load(root / "operational-summary.json")["captures"]
    out = {
        "device": "MIX A081, Turnip Adreno 650",
        "primary_captures": {k: v for k, v in {
            "direct_scene": "lockedscene", "asynchronous_90_hz": "locked90",
            "asynchronous_72_hz": "locked72", "stereo_depth_alpha": "lockedmixed",
            "whole_slice_kill_90_hz": "lockedkill90", "whole_slice_kill_72_hz": "lockedkill72",
            "visible_model_timing": "releaseavatars", "visible_model_readback": "releasepixels",
        }.items() if v in ops},
        "renderer_input_index": "renderer-inputs.json",
        "capture_qualifications": load(root / "capture-notes.json"),
        "full_source_frequency": "Native scene images plus complete, published band sequences divided by the scene sampling duration. Vblank counts use the hardware display counter. Warp presentations and source-image publication are counted separately.",
        "direct_gpu_profile": {},
        "desktop_and_fault_scans": {},
        "mixed_depth_alpha": {},
        "visible_companion": {},
    }
    profile = next(x for x in load(root / "profile.json")["sections"] if x["scene"] == "two_idle")
    out["direct_gpu_profile"] = {
        "source": "profile.json", "single_pass_two_windows": profile["turnip_gpu_pass"],
        "attributed_gpu_classes": profile["shader_family_sum_per_frame"],
        "detailed_draws": "profile-draws.csv.gz",
    }
    if (root / "solidcore.json").is_file():
        newer = next(row for row in load(root / "solidcore.json")["sections"] if row["scene"] == "two_idle")
        out["direct_gpu_profile"]["solidcore"] = {
            "source": "solidcore.json", "single_pass_two_windows": newer["turnip_gpu_pass"],
            "attributed_gpu_classes": newer["shader_family_sum_per_frame"],
            "detailed_draws": "solidcore-draws.csv.gz",
        }
    if (root / "lockedscene-draws.csv.gz").is_file():
        locked = load(root / "lockedscene.json")
        section = next(s for s in locked["sections"] if s["scene"] == "two_idle")
        counts = Counter()
        with gzip.open(root / "lockedscene-draws.csv.gz", "rt") as stream:
            for draw in csv.DictReader(stream):
                if int(draw["section"]) == section["id"]:
                    counts[draw["spirv_modules"] or "unidentified"] += len(draw["gpu_draw_ns"].split("|"))
        out["direct_gpu_profile"]["locked"] = {
            "source": "lockedscene.json", "single_pass_two_windows": section["turnip_gpu_pass"],
            "attributed_gpu_classes": section["shader_family_sum_per_frame"],
            "hardware_draw_intervals_by_fragment_module": dict(sorted(counts.items())),
            "interpretation": "No intervals in this section used a dedicated body, halo or flat-core shader. Untextured pipelines service several types of surfaces. A zero for the dedicated pipeline does not measure the incremental cost of a visible model.",
            "detailed_draws": "lockedscene-draws.csv.gz",
        }
    if (root / "fieldpair-frames.csv.gz").is_file():
        times = defaultdict(list)
        with gzip.open(root / "fieldpair-frames.csv.gz", "rt") as stream:
            for row in csv.DictReader(stream):
                if row["scene"].startswith("field_") and row["turnip_pass_ns"]:
                    times[row["scene"]].append(int(row["turnip_pass_ns"]) / 1e6)
        out["field_sampling_control"] = {
            "source": "fieldpair.json", "pooled_sections": {
                k: {"n": len(v), "p50_ms": median(v)} for k, v in times.items()},
        }
    for path in sorted(root.glob("*-atw-work.json")):
        w = load(path)
        label = w["capture"]
        if label not in ops:
            continue
        d = load(root / (label + ".json"))
        groups = (
            ["two_plus_openxr_depth_alpha"] if any(s["scene"] == "two_plus_openxr_depth_alpha" for s in d["sections"])
            else ["readable_two_spaced", "two_idle", "halo_without_widget", "working", "saturated", "kill_to_recovery", "recovered"]
        )
        if label == "profile":
            continue
        rows = []
        for s, work in zip(d["sections"], w["sections"], strict=True):
            assert s["scene"] == work["scene"] and s["id"] == work["section"]
            if s["scene"] not in groups:
                continue
            display = s["scanout"] or {}
            rows.append({
                "scene": s["scene"], "gpu_all_passes": performance(s["turnip_gpu_pass"]),
                "vblank_intervals": display.get("vblank_counter_increment"),
                "new_presents_lower": display.get("present_completions_wholly_in_window"),
                "new_presents_upper": display.get("present_completions_possibly_in_window"),
                "warp_scans": work["warp_presentations"], "warp_only_scans": work["warp_only_scans"],
                "clear_or_untracked_scans": work["clear_or_untracked_scans"],
                "new_full_native_scenes": work["native_full_scene_passes"],
                "complete_band_scenes": work["complete_band_images"],
                "new_source_images_hz": work["complete_source_images_per_second"],
                "scene_native_gpu": work["native_full_scene_gpu"],
                "scene_bands_summed_gpu": work["complete_banded_scene_summed_gpu"],
                "scene_first_to_last_band_latch": work["complete_banded_scene_first_to_last_scan_latch"],
                "warp_gpu": work["all_presentation_warp_gpu"],
            })
        dest = out["mixed_depth_alpha"] if len(groups) == 1 else out["desktop_and_fault_scans"]
        dest[label] = {
            "evidence": path.name, "whole_run_pass_count_histogram": d["all_matched_frame_pass_counts"],
            "validation": d["validation_messages_at_exit"], "rows": rows,
            "whole_run_uploads": ops[label]["last_frame_cumulative_uploads"],
        }
        if ops[label].get("openxr_client"):
            dest[label]["client"] = ops[label]["openxr_client"]
        if ops[label].get("fault"):
            dest[label]["fault"] = ops[label]["fault"]
        transitions = {}
        for s in d["sections"]:
            t = s.get("transition_600ms")
            if t:
                transitions[s["scene"]] = {key: t.get(key) for key in ("observed", "frames", "gtk_draws_by_window", "sky_upload_bytes", "panel_upload_bytes", "panel_copy_regions", "turnip_copies_to_image")}
        if transitions:
            dest[label]["transition_600ms"] = transitions
    if "focustext" in ops:
        focus_run = load(root / "focustext.json")
        usable = next(s for s in focus_run["sections"] if s["scene"] == "readable_two_spaced")
        out["focused_desktop"] = {
            "source": "focustext.json",
            "usable_separated_scene": usable["scene"], "gpu_all_passes": usable["turnip_gpu_pass"],
            "scanout": usable["scanout"], "sampled_certificates": ops["focustext"]["focus_certificate_samples"],
        }
    for name in ("abcontrol", "proofnew", "analytic1", "analytic2", "releaseavatars"):
        if not (root / (name + ".json")).is_file():
            continue
        d = load(root / (name + ".json"))
        out["visible_companion"][name] = {
            "evidence": name + ".json",
            "skin_p50_ms_minus_bracketing_absent": d["controlled_companion_visibility"]["observed_delta_vs_pooled_absent_ms"],
            "task_halo_only_delta_ms": d["halo_without_widget_minus_two_idle_median_ms"],
            "interpretation": "Global counts do not prove visible geometry; no positive body-cost acceptance for this run."
                              if name == "abcontrol" else "Interpret source/pixel checks with the sampled branch and same-eye controls.",
        }
    release_pixels = root / "companion-release-pixels.json"
    renderer_index = root / "renderer-inputs.json"
    if release_pixels.exists() and renderer_index.exists() and "releaseavatars" in out["visible_companion"]:
        d = load(renderer_index)
        timing_elf = d["captures"]["releaseavatars"]["renderer_artifact"]
        if timing_elf and d["renderer_artifacts"][timing_elf]["elf_sha256"] == load(release_pixels)["diagnostic_elf_sha256"]:
            out["visible_companion"]["releaseavatars"]["stereo_pixels_over_eight_codes"] = {
                x["model"]: x["changed_pixels_over_eight"] for x in load(release_pixels)["samples"]
            }
            out["visible_companion"]["releaseavatars"]["matching_stereo_readbacks"] = release_pixels.name
            out["visible_companion"]["releaseavatars"]["interpretation"] = "Each visible model has positive stereo pixel evidence from the same diagnostic executable."
    out["companion_pixel_evidence"] = [p.name for p in sorted(root.glob("companion*pixel*.json"))]
    optic = load(root / "atw-optics-cropped.json")
    out["atw_optics"] = {
        "evidence": "atw-optics-cropped.json",
        "source_revision": "897b05aaa876c5f1b922f208d5122c2e53b97110",
        "matched_production_elf": optic["embedded_renderer"],
        "poses": {},
    }
    for pose, scene in optic["scenes"].items():
        focus = scene["focus"]
        base, observed = (scene[k]["mtf50_cycles_per_panel_pixel"] for k in ("reference", "focus"))
        changes = [100 * (observed[i][r][c] / base[i][r][c] - 1) for i in (0, 1) for r in ("left", "center", "right") for c in "RGB"]
        out["atw_optics"]["poses"][pose] = {
            "max_abs_codes_per_eye": {region: [max(eye[region]["max_code_rgb"]) for eye in focus["versus_reference_by_eye"]] for region in ("full_eye", "chart_interior", "core_rect")},
            "focus_mtf50_percent_change_range": [min(changes), max(changes)],
        }
    if (root / "atw-optics-single.json").is_file():
        measured = load(root / "atw-optics-single.json")
        out["atw_optics"]["single_draw"] = {
            "evidence": "atw-optics-single.json", "matched_production_elf": measured["embedded_renderer"],
            "occluded_rect_kept_background": measured["occluded_rect_kept_background"],
            "focus_mtf50_equal_to_reference": {pose: values["focus"]["mtf50_cycles_per_panel_pixel"] == values["reference"]["mtf50_cycles_per_panel_pixel"] for pose, values in measured["scenes"].items()},
        }
    for revision in ("hole", "aperture", "aperture-exact"):
        file = root / ("atw-optics-" + revision + ".json")
        if file.is_file():
            sample = load(file)
            out["atw_optics"][revision] = {
                "evidence": file.name, "matched_production_elf": sample["embedded_renderer"],
                "poses": {k: [{"max_code_rgba": max(e["max_abs_rgba_codes"]), "pixels_above_one": e["pixels_above_one_code"]} for e in v["eyes"]] for k, v in sample["poses"].items()},
            }
    (root / "measured-results.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
