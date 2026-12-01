#!/usr/bin/env python3
"""Compare projective planar sampling and sky interpolation on the selected Vulkan ICD."""
import argparse
import gzip
import json
import os
from pathlib import Path
import struct
import subprocess

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("shell", type=Path)
parser.add_argument("mesh", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent
out = Path(os.environ["LUMEN_BUILD_ROOT"]) / "l4-plane-readback"
out.mkdir(exist_ok=True)
shaders = args.shell.resolve() / "vultra-backend-direct/shaders"
compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
subprocess.run(["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                root / "panel-readback.cpp", "-lvulkan", "-o", out / "panel-readback"], check=True)
(out / "chart.rgba").write_bytes(gzip.decompress((root / "chart.rgba.gz").read_bytes()))

def linear(channel):
    v = channel / 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

# The Qingkong sky stops and solar altitude/azimuth in the production preset.
stops = [0x79b8ef, 0xebf2f7, 0xb7cbd7]
lanes = [[linear((color >> shift) & 255) for shift in (16, 8, 0)] + [1.0] for color in stops]
lanes += [[0.0] * 4] * 3 + [[36.0, 155.0, 0.32, 0.0]]
(out / "aether.bin").write_bytes(struct.pack("<28f", *(v for lane in lanes for v in lane)))

images = []
for name, vert, frag, flags in [
    ("reference", "mesh.vert", "raycast.frag", ["-DHAS_TEXTURES=1", "-DSINGLE_WINDOW=1"]),
    ("projective", "plane.vert", "plane.frag", []),
]:
    for source, ext, defines in [(vert, "vert", []), (frag, "frag", flags)]:
        subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", *defines, shaders / source,
                        "-o", out / f"raycast.{ext}.spv"], check=True)
    target = out / (name + ".rgba")
    with (out / (name + ".log")).open("w") as log:
        subprocess.run([out / "panel-readback", "direct", out, args.mesh.resolve(),
                        out / "chart.rgba", target, "local", "0", out / "aether.bin"],
                       stdout=log, stderr=log, check=True)
    images.append(np.memmap(target, mode="r", dtype=np.uint8, shape=(3664, 1920, 4)))
delta = np.abs(np.asarray(images[1][:, :, :3], dtype=np.int16) - images[0][:, :, :3])
record = {"unit": "8-bit sRGB code values", "eyes": []}
for eye in np.split(delta, 2):
    record["eyes"].append({"pixels": int(eye.shape[0]*eye.shape[1]),
                           "mean_absolute_rgb": float(eye.mean()),
                           "p99_absolute_rgb": float(np.percentile(eye, 99)),
                           "maximum_absolute_rgb": int(eye.max()),
                           "pixels_differing_by_more_than_one": int(np.count_nonzero(eye.max(axis=2) > 1))})
record["validation"] = {name: (out / (name + ".log")).read_text().splitlines()
                        for name in ("reference", "projective")}
print(json.dumps(record, indent=2))
