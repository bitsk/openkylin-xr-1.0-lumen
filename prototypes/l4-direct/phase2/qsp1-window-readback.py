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
    parser.add_argument("--camera-lod-reference", metavar="GIT_REV", help="compare a previous camera sampler with the current one on the same sky/window path")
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
        source = source.replace("auto surfaceSampler = dev->createSamplerUnique(si);", """auto surfaceSampler = dev->createSamplerUnique(si);
        auto cameraSi=si;
        cameraSi.anisotropyEnable=VK_FALSE;
        cameraSi.mipmapMode=SamplerMipmapMode::eNearest;
        auto cameraSampler=dev->createSamplerUnique(cameraSi);""")
        source = source.replace("if(layers) {\n                for(unsigned i=0;i<4;", "auto camera_desc=descriptor(*cameraSampler,*image_for(1,true).view);\n            if(layers) {\n                for(unsigned i=0;i<4;")
        source = source.replace("&desc[fade ? 1 : 12]", "&camera_desc")
        cpp.write_text(source)
        executable = work / "readback"
        subprocess.run(["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-I", suite, cpp,
                        "-lvulkan", "-o", executable], check=True)
        base = shaders
        if args.camera_lod_reference:
            base = work / "reference"
            base.mkdir()
            for current in shaders.iterdir():
                name = current.name
                ref = f"{args.camera_lod_reference}:vultra-backend-direct/shaders/{name}"
                (base / name).write_bytes(subprocess.check_output(["git", "-C", args.shell, "show", ref]))
        stages = {"window": "raycast.frag"}
        if args.camera_lod_reference:
            stages["sky"] = "sky.frag"
        modules = {}
        for label, fs in stages.items():
            for variant, inputs in [("general", base), ("single", shaders)]:
                directory = work / (label + "-" + variant)
                directory.mkdir()
                flags = ["-DHAS_CAMERA=1"]
                if label == "window":
                    flags.append("-DHAS_TEXTURES=1")
                    if args.camera_lod_reference or variant == "single":
                        flags.append("-DSINGLE_WINDOW=1")
                for name, out, defines in [("mesh.vert", "raycast.vert.spv", []), (fs, "raycast.frag.spv", flags)]:
                    subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", *defines, inputs / name,
                                    "-o", directory / out], stdout=subprocess.DEVNULL, check=True)
                modules[directory.name] = hashlib.sha256((directory / "raycast.frag.spv").read_bytes()).hexdigest()

        textures = np.zeros((5, 64, 64, 4), dtype=np.uint8)
        y, x = np.indices((64, 64))
        textures[0, :, :, 0] = 255 * (x % 8 < 4)
        textures[0, :, :, 1] = 255 * (y % 10 < 5)
        textures[1, :, :, :3] = np.stack((x * 4, y * 4, (x % 32 < 16) * 230), axis=-1)
        textures[1, :, :, 3] = 255
        cases = [("plane", 0, False), ("alpha-rounded", 0, True), ("alpha-cylinder", 1.8, True)]
        if args.camera_lod_reference:
            cases.extend([("sky-ramp", 0, False), ("sky-bands", 0, False), ("sky-chirp", 0, False)])
        for name, curvature, use_alpha in cases:
            alpha = np.where((x < 20) | (y > 50), 0, np.where(x < 45, 128, 255)) if use_alpha else np.full_like(x, 255)
            foreground = textures.copy()
            foreground[0, :, :, :3] = (foreground[0, :, :, :3].astype(np.uint16) * alpha[:, :, None]) // 255
            foreground[0, :, :, 3] = alpha
            if name == "sky-bands":
                foreground[1, :, :, 0] = (y % 4 < 2) * 255
                foreground[1, :, :, 2] = (x < 32) * 255
            elif name == "sky-chirp":
                foreground[1, :, :, :3] = np.stack((((x*y//8)%2)*255, ((x+y)%4<2)*255, ((2*x-y)%4<2)*255), axis=-1)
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
            label = "sky" if name.startswith("sky-") else "window"
            for path in ("general", "single"):
                result = subprocess.run([executable, "layers", work / (label + "-" + path), args.mesh.resolve(), work / "sources",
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
