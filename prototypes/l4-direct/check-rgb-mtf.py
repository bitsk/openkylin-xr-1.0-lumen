#!/usr/bin/env python3
"""Measure each physical colour channel against its own exact calibrated polynomial."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from chart import PANEL, SOURCE, REGIONS, SLOPE, edge_crossing


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exact", type=Path)
    ap.add_argument("panel", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--baseline", type=Path, help="compare all 18 sites against a matching baseline report")
    args = ap.parse_args()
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
            x = ((u - 0.5) * (2 * 0.0609 / 0.0578449) + [-0.0317, 0.0317][eye]) * SOURCE[
                0
            ] / 1.8 + SOURCE[0] / 2
            y = (v - 0.5) * (2 * 0.068 / 0.0578449) * SOURCE[1] / 1.0125 + SOURCE[1] / 2
            for name, center in REGIONS.items():
                bars = (abs(x - center) < 62) & (y >= 350) & (y < 430)
                distance = x - center - SLOPE * (y - 530)
                edge = (abs(distance) < 16) & (y >= 480) & (y < 580)

                def decode(values):
                    s = values.astype(float) / 255
                    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)

                lo, hi = np.percentile(decode(panel[eye, :, :, channel][bars]), [5, 95])
                n, _ = np.histogram(distance[edge], bins)
                weights, _ = np.histogram(
                    distance[edge], bins, weights=decode(panel[eye, :, :, channel][edge])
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
    if args.baseline:
        baseline = json.loads(args.baseline.read_bytes())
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
