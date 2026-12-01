#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the two production one-window/QSP1 shader paths on the full optical panel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    suite = Path(__file__).resolve().parents[1]
    shaders = args.shell.resolve() / "vultra-backend-direct/shaders"
    compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    rows = []
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as scratch:
        work = Path(scratch)
        cpp = work / "panel-readback.cpp"
        ref = "f2d346b81aaa188b45f765b1881891afb4290817:prototypes/l4-direct/panel-readback.cpp"
        cpp.write_bytes(subprocess.check_output(["git", "-C", suite, "show", ref]))
        subprocess.run(["patch", "-p1", "-i", suite / "panorama-readback.patch"], cwd=work, check=True)
        source = cpp.read_text().replace("Vec projected_bounds[12];", "Vec projected_bounds[12], projections[14], camera[7];")
        source = source.replace("std::memcpy(static_cast<char*>(u.map)+eye*stride", "block.camera[5][2]=float(eye);\n                std::memcpy(static_cast<char*>(u.map)+eye*stride")
        source = source.replace("&desc[fade ? 1 : 12]", "&desc[1]")
        cpp.write_text(source)
        executable = work / "readback"
        subprocess.run(["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-I", suite, cpp,
                        "-lvulkan", "-o", executable], check=True)
        variants = {"general": [], "single": ["-DSINGLE_WINDOW=1"]}
        modules = {}
        for name, flags in variants.items():
            directory = work / name
            directory.mkdir()
            for shader, out, defines in [("mesh.vert", "raycast.vert.spv", []),
                                         ("raycast.frag", "raycast.frag.spv", ["-DHAS_TEXTURES=1", "-DHAS_CAMERA=1", *flags])]:
                subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", *defines, shaders / shader,
                                "-o", directory / out], stdout=subprocess.DEVNULL, check=True)
            modules[name] = hashlib.sha256((directory / "raycast.frag.spv").read_bytes()).hexdigest()

        textures = np.zeros((5, 64, 64, 4), dtype=np.uint8)
        y, x = np.indices((64, 64))
        textures[0, :, :, 0] = 255 * (x % 8 < 4)
        textures[0, :, :, 1] = 255 * (y % 10 < 5)
        textures[1, :, :, :3] = np.stack((x * 4, y * 4, (x % 32 < 16) * 230), axis=-1)
        textures[1, :, :, 3] = 255
        for name, curvature, use_alpha in [("plane", 0, False), ("alpha-rounded", 0, True), ("alpha-cylinder", 1.8, True)]:
            alpha = np.where((x < 20) | (y > 50), 0, np.where(x < 45, 128, 255)) if use_alpha else np.full_like(x, 255)
            foreground = textures.copy()
            foreground[0, :, :, :3] = (foreground[0, :, :, :3].astype(np.uint16) * alpha[:, :, None]) // 255
            foreground[0, :, :, 3] = alpha
            foreground.tofile(work / "sources")
            scene = np.zeros((8 + 12*6 + 12 + 14 + 7, 4), dtype=np.float32)
            scene[7, 0] = 1
            scene[8:14] = [[-.03, .02, -1.3, curvature], [1, 0, 0, 1.6], [0, -1, 0, .9],
                           [64, 64, 3 if use_alpha else 0, 1/64], [0, 5 if use_alpha else 6, 0, 0], [1, 1, 1, 1]]
            scene[3] = [.35, .58, .75, .4]
            scene[6, 2] = .6
            scene[-7:] = [[11, 23, 16, 32], [.04, -.009, .002, -.0004], [.999, 0, .045, 0],
                          [0, -1, 0, 0], [.045, 0, -.999, 0], [32, 64, 0, 0], [.88, .95, 1, 0]]
            scene.tofile(work / "uniform")
            images = {}
            stats = {}
            for path in variants:
                result = subprocess.run([executable, "layers", work / path, args.mesh.resolve(), work / "sources",
                                         work / "panel", "local", work / "uniform", "-"], text=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
                if "validation_errors=0 validation_warnings=0" not in result.stdout:
                    raise ValueError(result.stdout)
                fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if line.startswith(("gpu=", "panel_gpu_ns=")))
                gpu = fields["gpu"]
                images[path] = np.fromfile(work / "panel", np.uint8).reshape(2, 1832, 1920, 4)
                stats[path] = {"eye_sha256": [hashlib.sha256(eye).hexdigest() for eye in images[path]],
                               "gpu_ns": int(fields["panel_gpu_ns"])}
            differences = np.abs(images["single"].astype(np.int16) - images["general"])
            rows.append({"fixture": name, "max_eye_delta": [int(eye.max()) for eye in differences],
                         "eye_different_pixels": [int(eye.any(axis=-1).sum()) for eye in differences], **stats})
        if len({tuple(row["general"]["eye_sha256"]) for row in rows}) != len(rows):
            raise ValueError("Foreground cases are indistinguishable")
    args.output.write_text(json.dumps({"gpu": gpu, "validation": [0, 0], "fragment_modules": modules,
                                       "rows": rows}, indent=2) + "\n")
    if any(any(row["eye_different_pixels"]) for row in rows):
        raise SystemExit("The two production shader paths produced different pixels")


if __name__ == "__main__":
    main()
