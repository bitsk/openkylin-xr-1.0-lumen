#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the fixed source and measure the same regions in actual panel readbacks."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PANEL = (2, 1832, 1920)
SOURCE = (1600, 900)
REGIONS = {"left": 160, "center": 800, "right": 1440}
SLOPE = 0.125


def fixture(path):
    width, height = SOURCE
    gray = np.full((height, width), 128, dtype=np.uint8)
    x, y = np.meshgrid(np.arange(width) + 0.5, np.arange(height) + 0.5)
    for center in REGIONS.values():
        available = np.abs(x - center) < 76
        bars = available & (y >= 340) & (y < 440)
        gray[bars] = (x[bars].astype(int) % 2) * 255
        edge = available & (y >= 470) & (y < 590)
        gray[edge] = (x[edge] > center + SLOPE * (y[edge] - 530)) * 255
    rgba = Image.fromarray(gray).convert("RGBA")
    draw = ImageDraw.Draw(rgba)
    font = ImageFont.load_default()
    for center in REGIONS.values():
        for y in range(220, 310, 13):
            draw.text((center - 76, y), "tty0 | I1l 0x7FE mMW", font=font, fill="white",
                      stroke_width=0)
    raw = rgba.tobytes()
    path.write_bytes(raw)
    print(json.dumps({"size": SOURCE, "format": "R8G8B8A8_SRGB", "sha256": hashlib.sha256(raw).hexdigest()}))


def edge_crossing(position, values, level):
    candidates = np.nonzero((values[:-1] < level) & (values[1:] >= level))[0]
    if len(candidates) != 1:
        raise ValueError(f"expected one {level} edge crossing, found {len(candidates)}")
    left = candidates[0]
    fraction = (level - values[left]) / (values[left+1] - values[left])
    return float(position[left] + fraction * (position[left+1] - position[left]))


def measure(exact_file, panel_file):
    uv = np.memmap(exact_file, mode="r", dtype="<f4", shape=(*PANEL, 3, 2))
    pixels = np.memmap(panel_file, mode="r", dtype=np.uint8, shape=(*PANEL, 4))
    if uv.nbytes != exact_file.stat().st_size or pixels.nbytes != panel_file.stat().st_size:
        raise ValueError("unexpected polynomial or panel file size")
    size = np.array(SOURCE)
    tangent = np.array([0.0609, 0.068]) / 0.0578449
    plane_metres = np.array([1.8, 1.0125])
    measures = {}
    for eye in range(2):
        g = uv[eye, :, :, 1]
        origin_x = (-1 if eye == 0 else 1) * 0.0317
        source = ((g - 0.5) * 2 * tangent + [origin_x, 0]) * size / plane_metres + 0.5 * size
        x, y = source[..., 0], source[..., 1]
        per_eye = {}
        for name, center in REGIONS.items():
            bars = (np.abs(x-center) < 62) & (y >= 350) & (y < 430)
            distance = x - center - SLOPE*(y - 530)
            edge = (np.abs(distance) < 16) & (y >= 480) & (y < 580)
            rgb = np.array(pixels[eye][bars | edge, :3], dtype=float) / 255
            linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055)/1.055)**2.4)
            luminance = linear @ [0.2126, 0.7152, 0.0722]
            edge_pixels = edge[bars | edge]
            dark, bright = np.percentile(luminance[~edge_pixels], (5, 95))
            bins = np.linspace(-16, 16, 129)
            n, _ = np.histogram(distance[edge], bins)
            if np.any(n == 0):
                raise ValueError("empty slanted-edge bin")
            esf, _ = np.histogram(distance[edge], bins, weights=luminance[edge_pixels])
            esf /= n
            low, high = np.mean(esf[:12]), np.mean(esf[-12:])
            if high - low < 0.5:
                raise ValueError(f"slanted edge absent in {name}, {low=}, {high=}")
            centers = (bins[1:] + bins[:-1])*0.5
            normalized = (esf-low)/(high-low)
            # The normal distance in physical panel pixels at the chart edge.
            dy, dx = np.gradient(distance)
            jacobian = float(np.mean(np.hypot(dx[edge], dy[edge])))
            width = (edge_crossing(centers, normalized, .9) - edge_crossing(centers, normalized, .1)) / jacobian
            per_eye[name] = {"bars_p05": float(dark), "bars_p95": float(bright),
                             "bars_michelson_p05_p95": float((bright-dark)/(bright+dark)),
                             "edge_10_90_panel_pixels": width, "bars_panel_pixels": int(bars.sum()),
                             "edge_panel_pixels": int(edge.sum())}
        measures[("left", "right")[eye]] = per_eye
    return {"readback_sha256": hashlib.sha256(panel_file.read_bytes()).hexdigest(),
            "eye_measurements": measures}


def chromatic(exact_file):
    uv = np.memmap(exact_file, mode="r", dtype="<f4", shape=(*PANEL, 3, 2))
    if uv.nbytes != exact_file.stat().st_size:
        raise ValueError("unexpected polynomial file size")
    report = {}
    size = np.array([1532, 1604])
    for eye in range(2):
        exact = uv[eye]
        g = exact[..., 1, :]
        radius = np.max(np.abs((g - .5)*2), axis=-1)
        visible = np.all((exact >= 0) & (exact <= 1), axis=(2, 3))
        eye_rows = {}
        for region, mask in {"center": radius < .2, "edge": radius >= .8}.items():
            select = visible & mask
            rows = {}
            for idx, channel in [(0, "red"), (2, "blue")]:
                diff = (exact[..., idx, :][select] - g[select]) * size
                distance = np.hypot(diff[:, 0], diff[:, 1])
                p50, p95, p99 = np.percentile(distance, [50, 95, 99])
                rows[channel] = {"p50_px": float(p50), "p95_px": float(p95), "p99_px": float(p99),
                                 "max_px": float(distance.max())}
            eye_rows[region] = {"common_visible_panel_pixels": int(select.sum()), "channels": rows}
        report[("left", "right")[eye]] = eye_rows
    return {"method": "exact RGB polynomial versus green UV on physical panel pixel centers",
            "units": "equivalent 1532x1604 source eye texels, not physical panel pixels",
            "regions": "Chebyshev radius from source UV center; center <0.2, edge >=0.8; all RGB in [0,1]",
            "eyes": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    sub.add_parser("generate").add_argument("rgba", type=Path)
    sub.add_parser("chromatic").add_argument("exact", type=Path)
    readback = sub.add_parser("readback")
    readback.add_argument("exact", type=Path)
    readback.add_argument("rgba", type=Path)
    args = parser.parse_args()
    if args.op == "generate":
        fixture(args.rgba)
    else:
        result = chromatic(args.exact) if args.op == "chromatic" else measure(args.exact, args.rgba)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
