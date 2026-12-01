#!/usr/bin/env python3
"""Compare projective planar sampling and sky interpolation on the selected Vulkan ICD."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("shell", type=Path)
parser.add_argument("mesh", type=Path)
parser.add_argument("--preset", choices=["qingkong", "liuxia", "xingye"], default="qingkong")
parser.add_argument("--check-empty-sky", action="store_true",
                    help="Compare the zero-surface pipeline with generic procedural geometry")
args = parser.parse_args()
root = Path(__file__).resolve().parent
out = Path(os.environ["LUMEN_BUILD_ROOT"]) / "l4-plane-readback" / args.preset
out.mkdir(exist_ok=True, parents=True)
shaders = args.shell.resolve() / "vultra-backend-direct/shaders"
compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
subprocess.run(["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                root / "panel-readback.cpp", "-lvulkan", "-o", out / "panel-readback"], check=True)
(out / "chart.rgba").write_bytes(gzip.decompress((root / "chart.rgba.gz").read_bytes()))

def linear(channel):
    v = channel / 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

presets = {
    "qingkong": ([0x79b8ef, 0xebf2f7, 0xb7cbd7], [36.0, 155.0]),
    "liuxia": ([0x857899, 0xe8c4a1, 0x998f99], [7.0, 250.0]),
    "xingye": ([0x101a32, 0x28324b, 0x141b2a], [-24.0, 290.0]),
}
stops, solar = presets[args.preset]
lanes = [[linear((color >> shift) & 255) for shift in (16, 8, 0)] + [1.0] for color in stops]
lanes += [[0.0] * 4] * 3 + [[*solar, 0.32, 0.0]]
(out / "aether.bin").write_bytes(struct.pack("<28f", *(v for lane in lanes for v in lane)))

# Independently evaluate the same scattering model per fragment for the reference.
reference = (shaders / "raycast.frag").read_text()
interpolant = "float sky = sky_radiance[channel];"
assert reference.count(interpolant) == 1
reference = reference.replace("float sky_channel(", '#include "atmosphere.glsl"\nfloat sky_channel(')
reference = reference.replace(interpolant, "float sky = any(isnan(sky_radiance)) ? sky_radiance[channel] : atmosphere(normalize(ray))[channel];")
(out / "precise.frag").write_text(reference)
images = []
for name, vert, frag, flags in [
    ("reference", "mesh.vert", out / "precise.frag", ["-DHAS_TEXTURES=1", "-DSINGLE_WINDOW=1"]),
    ("projective", "plane.vert", "plane.frag", []),
]:
    for source, ext, defines in [(vert, "vert", []), (frag, "frag", flags)]:
        subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", "-I" + str(shaders), *defines, shaders / source,
                        "-o", out / f"raycast.{ext}.spv"], check=True)
    target = out / (name + ".rgba")
    with (out / (name + ".log")).open("w") as log:
        subprocess.run([out / "panel-readback", "direct", out, args.mesh.resolve(),
                        out / "chart.rgba", target, "local", "0", out / "aether.bin"],
                       stdout=log, stderr=log, check=True)
    images.append(np.memmap(target, mode="r", dtype=np.uint8, shape=(3664, 1920, 4)))
delta = np.abs(np.asarray(images[1][:, :, :3], dtype=np.int16) - images[0][:, :, :3])
record = {"preset": args.preset, "unit": "8-bit sRGB code values", "eyes": []}
for eye in np.split(delta, 2):
    record["eyes"].append({"pixels": int(eye.shape[0]*eye.shape[1]),
                           "mean_absolute_rgb": float(eye.mean()),
                           "p99_absolute_rgb": float(np.percentile(eye, 99)),
                           "maximum_absolute_rgb": int(eye.max()),
                           "pixels_differing_by_more_than_one": int(np.count_nonzero(eye.max(axis=2) > 1)),
                           "pixels_differing_by_more_than_two": int(np.count_nonzero(eye.max(axis=2) > 2))})
record["validation"] = {name: (out / (name + ".log")).read_text().splitlines()
                        for name in ("reference", "projective")}
# Independent cutoff check. The input is premultiplied black and the procedural
# sky exactly white. The two neighbouring alpha codes straddle the 0.995 cutoff.
white = struct.pack("<28f", *([1.0]*12 + [0.0]*12 + [90.0, 0.0, 0.0, 0.0]))
(out / "white.bin").write_bytes(white)
cutoff = {}
for label, vert, frag, flags in [
    ("general", "mesh.vert", "raycast.frag", ["-DHAS_TEXTURES=1", "-DSINGLE_WINDOW=1"]),
    ("projective", "plane.vert", "plane.frag", []),
]:
    for file, ext, defines in [(vert, "vert", []), (frag, "frag", flags)]:
        subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", *defines, shaders/file,
                        "-o", out/f"raycast.{ext}.spv"], check=True)
    cutoff[label] = []
    for a in (253, 254):
        source = out / "black.rgba"
        source.write_bytes(bytes([0, 0, 0, a])*(1600*900))
        target = out / "cutoff.rgba"
        log = subprocess.check_output([out/"panel-readback", "direct", out, args.mesh.resolve(),
                                       source, target, "local", "0", out/"white.bin"],
                                      stderr=subprocess.STDOUT, text=True)
        if "validation_errors=0 validation_warnings=0" not in log:
            raise ValueError("missing clean Vulkan validation summary")
        panel = np.memmap(target, dtype=np.uint8, mode="r", shape=(3664,1920,4))
        rgb = panel[[916,2748],960,:3].tolist()
        residual = 1.0-a/255.0 if a/255.0<0.995 else 0.0
        expected = round(255*(12.92*residual if residual<=0.0031308 else 1.055*residual**(1/2.4)-0.055))
        if rgb != [[expected]*3]*2:
            raise ValueError(f"{label} alpha {a} centre readback {rgb}, expected {expected}")
        cutoff[label].append({"source_alpha_unorm8":a, "expected":expected, "eyes_rgb":rgb})
record["opacity_cutoff"] = cutoff
if args.check_empty_sky:
    scene = out / "empty-scene.bin"
    scene.write_bytes((out/"aether.bin").read_bytes()+bytes(16+12*96+12*16))
    unused_images = out / "empty-source.rgba"
    unused_images.write_bytes(bytes(64*64*4*5))
    image_hashes = []
    for frag in ("raycast.frag", "sky.frag"):
        for file, ext in [("mesh.vert", "vert"), (frag, "frag")]:
            subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", shaders/file,
                            "-o", out/f"raycast.{ext}.spv"], check=True)
        panel = out / "empty-panel.rgba"
        log = subprocess.check_output([out/"panel-readback","layers",out,args.mesh.resolve(),
                                       unused_images,panel,"local",scene,"-"], text=True,stderr=subprocess.STDOUT)
        if "validation_errors=0 validation_warnings=0" not in log:
            raise ValueError("missing empty-region validation summary")
        image_hashes.append(hashlib.sha256(panel.read_bytes()).hexdigest())
    if image_hashes[0]!=image_hashes[1]:
        raise ValueError("empty-region pipeline differs from the procedural reference")
    record["empty_stereo_panel_sha256"] = image_hashes[0]
print(json.dumps(record, indent=2))
