#!/usr/bin/env python3
"""Measure each physical colour channel against its own exact calibrated polynomial."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from chart import PANEL, SOURCE, REGIONS, SLOPE, edge_crossing


def verify_focus_warp(meta, scan):
    if (scan["mode"] != "warp" or meta["mode"] != "warp"
            or int(scan["frame"]) != meta["frame"] or int(scan["source_frame"]) != meta["source_frame"]
            or not 0 <= meta["source_frame"] <= int(scan["completed_frame"]) < meta["frame"]
            or int(scan["tracked"]) != 1 or meta["source_latch_ns"] >= meta["latch_ns"]
            or int(scan["latch_ns"]) != meta["latch_ns"] or int(scan["source_latch_ns"]) != meta["source_latch_ns"]
            or int(scan["focus_original"]) != 1 or meta["focus_direct_eligible"] is not True
            or min(int(scan[k]) for k in ("focus_core_left_px", "focus_core_right_px")) <= 0
            or meta["source_positions"] != meta["positions"] or meta["source_rotations"] != meta["rotations"]
            or float(meta["angle_degrees"]) != 0 or int(scan["scene_revision"]) != int(scan["source_revision"])):
        raise ValueError("Expected matching static ATW readback and retired original-focus history in both eyes")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exact", type=Path)
    ap.add_argument("panel", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--baseline", type=Path, help="compare all 18 sites against a matching baseline report")
    ap.add_argument("--vr700-layout", type=Path,
                    help="front-facing chart surface from the VR700 Direct GetLayout response")
    ap.add_argument("--atw-focus-scan", type=Path,
                    help="matching DIRECT_ATW record for a static original-focus warp chart")
    args = ap.parse_args()
    if args.atw_focus_scan and not args.vr700_layout:
        ap.error("--atw-focus-scan requires --vr700-layout")
    capture_mode = "warp" if args.atw_focus_scan else "scene"
    channel_indices = (0, 1, 2)
    origins = [(-.0317, 0., 0.), (.0317, 0., 0.)]
    centre, size = (0., 0., -1.), (1.8, 1.0125)
    half_width, half_height = .0609, .068
    if args.vr700_layout:
        geometry = json.loads(args.vr700_layout.read_bytes())
        meta = json.loads(args.panel.with_suffix(".json").read_bytes())
        if args.atw_focus_scan:
            verify_focus_warp(meta, json.loads(args.atw_focus_scan.read_bytes()))
        if (meta["mode"] != capture_mode or meta["rotations"] != [[0, 0, 0, 1]] * 2
                or meta["viewports"] != [[0, 0, 1920, 1832], [0, 1832, 1920, 1832]]
                or geometry["logical_size"] != list(SOURCE)
                or geometry["right"] != [1, 0, 0] or geometry["down"] != [0, -1, 0]
                or geometry["curve_radius_m"] != 0):
            raise ValueError("Expected a matching unrotated full-resolution VR700 chart")
        channel_indices = {"BGRA8_SRGB": (2, 1, 0), "RGBA8_SRGB": (0, 1, 2)}[meta["format"]]
        origins, centre, size = meta["positions"], geometry["position_m"], geometry["size_m"]
        half_width = half_height = .0594416876  # qiyu_vr700_profile
    exact = np.memmap(args.exact, mode="r", dtype="<f4", shape=(*PANEL, 3, 2))
    panel = np.memmap(args.panel, mode="r", dtype="u1", shape=(*PANEL, 4))
    assert exact.nbytes == args.exact.stat().st_size and panel.nbytes == args.panel.stat().st_size
    result = {
        "method": "Each colour uses its own polynomial at physical pixel centres. The chart edge is sampled in 0.25 source-pixel intervals. MTF50 uses the normalized Fourier magnitude of the Hann-windowed ESF derivative. Signed edge50 is in source texels relative to the prescribed slanted edge.",
        "optical_map_sha256": hashlib.sha256(exact).hexdigest(),
        "eyes": [],
    }
    bins = np.linspace(-16, 16, 129)
    centers = (bins[1:] + bins[:-1]) * 0.5
    bin_width = centers[1] - centers[0]
    for eye in range(2):
        reports = {}
        for channel, label in enumerate(("R", "G", "B")):
            u, v = exact[eye, ..., channel, :].transpose(2, 0, 1)
            ox, oy, oz = origins[eye]
            distance_z = oz - centre[2]
            x = ((ox - centre[0] + (u - .5)*2*half_width*distance_z/.0578449) / size[0] + .5) * SOURCE[0]
            y = ((centre[1] - oy + (v - .5)*2*half_height*distance_z/.0578449) / size[1] + .5) * SOURCE[1]
            for name, center in REGIONS.items():
                bars = (abs(x - center) < 62) & (y >= 350) & (y < 430)
                distance = x - center - SLOPE * (y - 530)
                edge = (abs(distance) < 16) & (y >= 480) & (y < 580)

                def decode(values):
                    s = values.astype(float) / 255
                    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)

                lo, hi = np.percentile(decode(panel[eye, :, :, channel_indices[channel]][bars]), [5, 95])
                n, _ = np.histogram(distance[edge], bins)
                weights, _ = np.histogram(
                    distance[edge], bins, weights=decode(panel[eye, :, :, channel_indices[channel]][edge])
                )
                if np.any(n == 0):
                    raise ValueError(name + " empty ESF bin")
                esf = weights / n
                low, high = np.mean(esf[:12]), np.mean(esf[-12:])
                if high - low < 0.5:
                    raise ValueError(name + " edge absent")
                esf = (esf - low) / (high - low)
                edge50 = edge_crossing(centers, esf, 0.5)
                dy, dx = np.gradient(distance)
                jac = float(np.hypot(dx[edge], dy[edge]).mean())
                lsf = np.diff(esf) * np.hanning(len(esf) - 1)
                spectrum = np.abs(np.fft.rfft(lsf, n=2048))
                mtf = spectrum / spectrum[0]
                freq = np.fft.rfftfreq(2048, d=bin_width) * jac
                below = np.flatnonzero(mtf <= 0.5)
                if len(below) == 0:
                    raise ValueError(name + " no MTF50 crossing")
                i = below[0]
                f = freq[i - 1] + (0.5 - mtf[i - 1]) * (freq[i] - freq[i - 1]) / (mtf[i] - mtf[i - 1])
                reports.setdefault(name, {})[label] = {
                    "bars_michelson": float((hi - lo) / (hi + lo)),
                    "edge50_source_px": edge50,
                    "edge_width_panel_px": (
                        edge_crossing(centers, esf, 0.9) - edge_crossing(centers, esf, 0.1)
                    )
                    / jac,
                    "mtf50_cycles_per_panel_pixel": float(f),
                    "bars_pixels": int(bars.sum()),
                    "edge_pixels": int(edge.sum()),
                }
        for region in reports.values():
            center = region["G"]["edge50_source_px"]
            region["edge50_relative_to_green_source_px"] = {
                c: region[c]["edge50_source_px"] - center for c in ("R", "B")
            }
        result["eyes"].append(
            {
                "eye": eye,
                "raw_eye_rgba_sha256": hashlib.sha256(panel[eye]).hexdigest(),
                "regions": reports,
            }
        )
    result["capture_mode"] = capture_mode
    if args.atw_focus_scan:
        result["focus_warp"] = {"frame": meta["frame"], "source_frame": meta["source_frame"]}
        result["chart_geometry"] = {"eye_origins": origins, "centre": centre, "size": size}
    if args.baseline:
        baseline = json.loads(args.baseline.read_bytes())
        if baseline.get("capture_mode", "scene") != capture_mode:
            raise ValueError("compare native charts with native charts and focus warps with focus warps")
        if args.atw_focus_scan and baseline.get("chart_geometry") != result["chart_geometry"]:
            raise ValueError("focus warp baseline and candidate must use the same eye and chart positions")
        if baseline.get("optical_map_sha256") != result["optical_map_sha256"]:
            raise ValueError("measure the baseline and candidate with the same calibrated map")
        reference = baseline["eyes"]
        if [e["eye"] for e in reference] != [0, 1] or baseline["method"] != result["method"]:
            raise ValueError("incompatible baseline chart report")
        comparisons = []
        for eye, ref in zip(result["eyes"], reference):
            for name in REGIONS:
                for channel in "RGB":
                    metric = "mtf50_cycles_per_panel_pixel"
                    before = ref["regions"][name][channel][metric]
                    after = eye["regions"][name][channel][metric]
                    comparisons.append(dict(eye=eye["eye"], region=name, channel=channel,
                                            before=before, after=after, passed=after >= before))
        result["comparison"] = comparisons
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    if args.baseline and not all(c["passed"] for c in comparisons):
        raise SystemExit("MTF50 regression in one or more chart sites")


if __name__ == "__main__":
    main()
