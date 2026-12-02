#!/usr/bin/env python3
"""Quantify calibrated stereo ATW readbacks, independent RGB edges and history substitution."""
import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

PANEL = (2, 1832, 1920)
TAN_X = 0.0609 / 0.0578449
TAN_Y = 0.068 / 0.0578449
YAW_DEGREES = 0.5
CHART_METRES = (1.8, 1.0125)
MODES = ("reference", "history", "focus")


def digest(path):
    with path.open("rb") as fh:
        sha = hashlib.sha256()
        for block in iter(lambda: fh.read(1 << 20), b""):
            sha.update(block)
        return sha.hexdigest()


def embedded_renderer(path, shader_dir):
    if path is None:
        return None
    binary = path.read_bytes()
    shaders = sorted(shader_dir.glob("*.spv"))
    if not shaders or any(shader.read_bytes() not in binary for shader in shaders):
        raise ValueError("shader corpus differs from frozen renderer")
    return {"sha256": hashlib.sha256(binary).hexdigest(), "matching_shader_modules": len(shaders)}


def rotated_coordinates(exact, out):
    theta = np.deg2rad(YAW_DEGREES)
    sin, cos = np.sin(theta), np.cos(theta)
    for eye in range(2):
        for row in range(0, PANEL[1], 32):
            sl = (eye, slice(row, row + 32))
            x = (exact[sl][..., 0] - .5) * (2 * TAN_X)
            up = (.5 - exact[sl][..., 1]) * (2 * TAN_Y)
            depth = sin * x + cos
            out[sl][..., 0] = .5 + (cos * x - sin) / (2 * TAN_X * depth)
            out[sl][..., 1] = .5 - up / (2 * TAN_Y * depth)


def region_masks(uv, eye):
    x = .5 + ((uv[..., 0] - .5) * (2 * TAN_X) + (-.0317, .0317)[eye]) / CHART_METRES[0]
    y = .5 + (uv[..., 1] - .5) * (2 * TAN_Y) / CHART_METRES[1]
    inside = np.all((x > .02) & (x < .98) & (y > .02) & (y < .98), axis=-1)
    core = np.zeros(PANEL[1:], dtype=bool)
    core[700:1132, 736:1184] = True
    return {"full_eye": np.ones_like(inside), "chart_interior": inside, "core_rect": core}


def differences(a, b, mask):
    diff = np.abs(a[mask, :3].astype(np.int16) - b[mask, :3].astype(np.int16))
    worst = diff.max(axis=1)
    return {
        "pixels": int(worst.size),
        "max_code_rgb": diff.max(axis=0).tolist(),
        "p99_worst_code": float(np.percentile(worst, 99)),
        "pixels_above_one_code": int(np.count_nonzero(worst > 1)),
        "pixels_exact_rgb": int(np.count_nonzero(worst == 0)),
    }


def measured_mtf(coords, panel, eye):
    # Match check-rgb-mtf.py's ESF, Hann window and frequency convention. The
    # independent 10/90 edge-width crossings are unnecessary for Fourier MTF50.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from chart import REGIONS, SLOPE
    sys.path.pop(0)
    bins = np.linspace(-16, 16, 129)
    out = {}
    for channel, label in enumerate("RGB"):
        uv = coords[..., channel, :]
        x = ((uv[..., 0] - .5) * (2 * TAN_X) + (-.0317, .0317)[eye]) * 1600 / 1.8 + 800
        y = (uv[..., 1] - .5) * (2 * TAN_Y) * 900 / 1.0125 + 450
        for region, centre in REGIONS.items():
            distance = x - centre - SLOPE * (y - 530)
            edge = (abs(distance) < 16) & (y >= 480) & (y < 580)
            codes = panel[..., channel][edge].astype(float) / 255
            linear = np.where(codes <= .04045, codes / 12.92, ((codes + .055) / 1.055) ** 2.4)
            n = np.histogram(distance[edge], bins)[0]
            if np.any(n == 0):
                raise ValueError("empty slanted-edge bin")
            esf = np.histogram(distance[edge], bins, weights=linear)[0] / n
            low, high = np.mean(esf[:12]), np.mean(esf[-12:])
            if high - low < .5:
                raise ValueError("slanted edge absent")
            esf = (esf - low) / (high - low)
            dx, dy = np.gradient(distance)
            jac = np.hypot(dx[edge], dy[edge]).mean()
            spectrum = np.abs(np.fft.rfft(np.diff(esf) * np.hanning(esf.size - 1), n=2048))
            mtf = spectrum / spectrum[0]
            freq = np.fft.rfftfreq(2048, d=bins[1] - bins[0]) * jac
            i = np.flatnonzero(mtf <= .5)[0]
            crossing = freq[i - 1] + (.5 - mtf[i - 1]) * (freq[i] - freq[i - 1]) / (mtf[i] - mtf[i - 1])
            out.setdefault(region, {})[label] = float(crossing)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("readbacks", type=Path)
    ap.add_argument("exact", type=Path)
    ap.add_argument("scratch", type=Path, help="NVMe directory for derived coordinates")
    ap.add_argument("shader_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--variant", choices=("split", "core", "single"), required=True)
    ap.add_argument("--binary", type=Path, help="Optional frozen ARM64 renderer embedding the selected shaders")
    args = ap.parse_args()
    exact = np.memmap(args.exact, mode="r", dtype="<f4", shape=(*PANEL, 3, 2))
    samples = [f"{p}-{m}" for p in ("unity", "yaw") for m in MODES] + ["sentinel_history", "sentinel_focus"]
    if args.variant == "single":
        samples.extend(("masked_history", "masked_sentinel"))
    panels, evidence = {}, {}
    for sample in samples:
        path = args.readbacks / (sample + ".rgba")
        panels[sample] = np.memmap(path, mode="r", dtype="u1", shape=(*PANEL, 4))
        assert panels[sample].nbytes == path.stat().st_size
        log = (args.readbacks / (sample + ".log")).read_text()
        m = re.search(r"validation_errors=(\d+) validation_warnings=(\d+)", log)
        if not m or "Turnip Adreno (TM) 650" not in log:
            raise ValueError(f"missing device or validation result for {sample}")
        evidence[sample] = {"rgba_sha256": digest(path), "validation_errors": int(m[1]), "validation_warnings": int(m[2])}
    result = {
        "hardware": "MIX Adreno 650, Turnip Vulkan offscreen RGBA8",
        "variant": args.variant,
        "embedded_renderer": embedded_renderer(args.binary, args.shader_dir),
        "source_texture": "1600x900 fixed RGB slanted edges, single-texel bars and text",
        "shader_sha256": {x.name: digest(x) for x in sorted(args.shader_dir.glob("*.spv"))},
        "pose": "Known mathematical yaw input to calibrated device GPU, 0 or +0.5 degrees",
        "independent_reference": "Original full-mesh direct scene redrawn on the same GPU at each reference orientation.",
        "focus_geometry": "Full native mesh chart overlay. The core variant issues a second opaque scissor draw. The single variant samples the same opaque rectangle or retains background pixels inside one slot-23 draw per eye. The fixed diagnostic rectangles do not measure production visibility selection or through-lens MTF.",
        "readbacks": evidence,
        "scenes": {},
        "comparison_unit": "8-bit RGB codes; per-pixel maximum uses three separate channels",
        "focus_source_probe": "Replace history with solid RGB (12,76,157), hold original focus image and 0.5 degree yaw fixed.",
    }
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        tmp = Path(tmp)
        rotated_path = tmp / "yaw.exact"
        rotated = np.memmap(rotated_path, mode="w+", dtype="<f4", shape=exact.shape)
        rotated_coordinates(exact, rotated)
        rotated.flush()
        for pose, coords in (("unity", exact), ("yaw", rotated)):
            report = {}
            for mode in MODES:
                sample = pose + "-" + mode
                report[mode] = {"mtf50_cycles_per_panel_pixel": [measured_mtf(coords[eye], panels[sample][eye], eye) for eye in range(2)]}
                eyes = []
                for eye in range(2):
                    masks = region_masks(coords[eye], eye)
                    eyes.append({r: differences(panels[sample][eye], panels[pose + "-reference"][eye], mask) for r, mask in masks.items()})
                report[mode]["versus_reference_by_eye"] = eyes
            result["scenes"][pose] = report
        substitutions = []
        for eye in range(2):
            masks = region_masks(rotated[eye], eye)
            substitutions.append({
                name: {r: differences(panels["sentinel_focus"][eye], panels[other][eye], mask) for r, mask in masks.items()}
                for name, other in (("versus_focus_with_real_history", "yaw-focus"), ("versus_solid_history", "sentinel_history"))
            })
        result["history_substitution_by_eye"] = substitutions
        if args.variant == "single":
            result["occluded_rect_kept_background"] = [
                {m: differences(panels[m][eye], panels[expected][eye], region_masks(rotated[eye], eye)["core_rect"])
                 for m, expected in (("masked_history", "yaw-history"), ("masked_sentinel", "sentinel_history"))}
                for eye in range(2)
            ]
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
