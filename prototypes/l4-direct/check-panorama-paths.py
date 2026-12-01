#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure baseline/full and direct/partitioned panorama sampling on the same stereo input."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from PIL import Image

BASE = "b9e3f4b612218bbd370663744083f4dbf1a02564"
PROJECTIVE = "0f4faf573e4cfc76464ed15701aa22529497bbc8"


def run(*args, **opts):
    try:
        return subprocess.run(args, check=True, **opts)
    except subprocess.CalledProcessError as err:
        if err.stdout:
            print(err.stdout)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("shell", type=Path)
    p.add_argument("geometry", type=Path, help="directory of trim-indices --tiles a081 files")
    p.add_argument("panorama", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--filter", type=float, nargs="+", default=[16, 8, 4, 2, 1])
    p.add_argument("--single-ray", action="store_true")
    p.add_argument("--blend", type=float, nargs="+", default=[0.05, 0.5, 0.95])
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    geom = args.geometry.resolve()
    candidate = "2008fbd3afad5a4db78a2ab54baad03a22b37df6" if args.single_ray else PROJECTIVE
    rows = []
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as name:
        work = Path(name)
        fixture = "f2d346b81aaa188b45f765b1881891afb4290817:prototypes/l4-direct/panel-readback.cpp"
        (work / "panel-readback.cpp").write_bytes(run("git", "-C", here, "show", fixture, capture_output=True).stdout)
        run("patch", "--batch", "-p1", "-i", here / "panorama-readback.patch", cwd=work)
        exe = work / "panel-readback"
        run("c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-I", here,
            work / "panel-readback.cpp", "-lvulkan", "-o", exe)
        for rev, label in [(BASE, "baseline"), (candidate, "candidate")]:
            dest = work / label
            dest.mkdir()
            tree = rev + ":vultra-backend-direct/shaders"
            files = run("git", "-C", args.shell, "ls-tree", "--name-only", tree, capture_output=True, text=True)
            for entry in files.stdout.splitlines():
                (dest / entry).write_bytes(run("git", "-C", args.shell, "show", tree + "/" + entry, capture_output=True).stdout)
            modules = [("plane.vert", "raycast.vert"), ("plane.frag", "raycast.frag"),
                       ("mesh.vert", "sky.vert"), ("sky.frag", "sky.frag")]
            if label == "candidate" and args.single_ray:
                modules[:2] = [("mesh.vert", "raycast.vert"), ("raycast.frag", "raycast.frag")]
            if label == "baseline":
                modules = [("mesh.vert", "raycast.vert"), ("raycast.frag", "raycast.frag"),
                           ("mesh.vert", "sky.vert"), ("sky.frag", "sky.frag")]
            for source, output in modules:
                flags = ["-DHAS_PANORAMA=1"] if label == "candidate" and source != "mesh.vert" else []
                if source == "raycast.frag":
                    flags.append("-DHAS_TEXTURES=1")
                    if label == "candidate" and args.single_ray:
                        flags.append("-DSINGLE_WINDOW=1")
                run(os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V", "--target-env", "vulkan1.1",
                    *flags, dest / source, "-o", dest / (output + ".spv"), stdout=subprocess.DEVNULL)
        digest = hashlib.sha256(args.panorama.read_bytes()).hexdigest()
        if digest != "73ad1ce4490fb17505c5ed7c62986a6321de00cf0d736f2864903e418d7f96e8":
            raise ValueError("unexpected panorama asset digest")
        sources = work / "inputs.rgba"
        sources.write_bytes(gzip.decompress((here / "chart.rgba.gz").read_bytes()) +
                            Image.open(args.panorama).convert("RGBA").tobytes())
        for blend in args.blend:
            shape = work / "shape"
            shape.write_bytes((geom / "a081-files.sky-shape").read_bytes() + struct.pack("<f", blend))
            for label, level in [("baseline", 16)] + [("candidate", n) for n in args.filter]:
                draws = "full" if label == "baseline" else "tiles"
                image = work / "panel.rgba"
                result = run(exe, "panorama-fade", work / label, geom / "a081", sources, image,
                             "local", shape, geom / f"a081-files-{draws}.sky-draws", "16", str(level),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if "validation_errors=0 validation_warnings=0" not in result.stdout:
                    raise RuntimeError(result.stdout)
                measurements = dict(s.split("=", 1) for s in result.stdout.splitlines()
                                    if s.startswith(("gpu=", "panel_gpu_ns=")))
                panel = np.fromfile(image, np.uint8).reshape(2, 1832, 1920, 4)
                if label == "baseline":
                    reference = panel.astype(np.int16)
                delta = np.abs(reference - panel)
                rows.append({"path":label, "blend":blend, "panorama_anisotropy":level,
                             "gpu_ns":int(measurements["panel_gpu_ns"]), "max_eye_delta":[int(d.max()) for d in delta],
                             "eye_pixels_over_one":[int(np.any(d > 1, axis=2).sum()) for d in delta],
                             "eye_different_pixels":[int(np.any(d, axis=2).sum()) for d in delta],
                             "eye_sha256":[hashlib.sha256(eye).hexdigest() for eye in panel]})
    args.output.write_text(json.dumps({"gpu":measurements["gpu"], "baseline":BASE, "candidate":candidate,
                                       "single_ray":args.single_ray, "panorama_sha256":digest, "window_anisotropy":16,
                                       "validation":[0,0], "rows":rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
