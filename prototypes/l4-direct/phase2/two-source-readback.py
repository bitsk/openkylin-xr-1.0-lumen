#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare full-panel Vulkan attachments with two and twelve statically named image slots."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path, help="two equal driver strips (.vertices/.indices)")
    parser.add_argument("output", type=Path)
    parser.add_argument("domain", choices=("local", "ubwc"))
    options = parser.parse_args()
    here = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("alpha_readback", here / "alpha-readback.py")
    alpha = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(alpha)
    suite = alpha.fixtures()
    glass = suite["glass"]
    cases = {k:suite[k] for k in ["glass", "two", "wayland-hole", "wayland-wire", "chromatic-edge"]}
    cases["coplanar"] = {**suite["two"], "shapes":[alpha.plane(1), alpha.plane(0)]}
    cases["crossing"] = {**suite["crossing"], "shapes":suite["crossing"]["shapes"][:2]}
    curve = alpha.plane(0, yaw=0.15)
    curve[0][3] = 1.7
    cases["cylinder"] = {**glass, "shapes":[glass["shapes"][0], curve, alpha.plane(1, 1.5)]}
    rows = []
    with tempfile.TemporaryDirectory(dir=options.output.resolve().parent) as folder:
        work = Path(folder)
        fixture = "f2d346b81aaa188b45f765b1881891afb4290817:prototypes/l4-direct/panel-readback.cpp"
        (work / "panel-readback.cpp").write_bytes(subprocess.check_output(["git", "-C", here, "show", fixture]))
        subprocess.run(["patch", "--batch", "-p1", "-i", here / "panorama-readback.patch"], cwd=work, check=True)
        executable = work / "panel-readback"
        subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2", "-I", here,
                        work / "panel-readback.cpp", "-lvulkan", "-o", executable], check=True)
        shaders = options.shell.resolve() / "vultra-backend-direct/shaders"
        compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
        modules = {}
        for order in ["ordered", "nearest"]:
            for kind, flags in [("full", ["-DHAS_PANORAMA=1"]), ("compact", ["-DTWO_SOURCES=1"])]:
                dst = work / (order + "-" + kind)
                dst.mkdir()
                flags = [*flags, "-DHAS_TEXTURES=1"] + (["-DORDERED_DEPTH=1"] if order == "ordered" else [])
                for source, output, defines in [("mesh.vert", "raycast.vert", []), ("raycast.frag", "raycast.frag", flags)]:
                    subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", *defines, shaders / source,
                                    "-o", dst / (output + ".spv")], check=True, stdout=subprocess.DEVNULL)
                modules[dst.name] = hashlib.sha256((dst / "raycast.frag.spv").read_bytes()).hexdigest()
        for name, case in cases.items():
            shapes = case["shapes"]
            block = [0.] * 28 + [len(shapes), 0., 0., 0.]
            block[12:16] = [0.3, 0.5, 0.7, 0.2]
            for shape in shapes:
                block.extend(v for row in shape for v in row)
            block.extend([0.] * (24 * (12-len(shapes)) + 48))
            data = bytearray(struct.pack("<" + str(len(block)) + "f", *block))
            if "transparent_source_shape" in case:
                struct.pack_into("<II", data, (32 + case["transparent_source_shape"]*24 + 18)*4,
                                 0xffffffff, 0xffffffff)
            (work / "block").write_bytes(data)
            (work / "texels").write_bytes(alpha.texture_bytes(case))
            order = "nearest" if name in ("crossing", "coplanar", "cylinder", "chromatic-edge") else "ordered"
            stats = {}
            for kind in ("full", "compact"):
                image = work / "panel.rgba"
                proc = subprocess.run([executable, "layers", work / (order + "-" + kind), options.mesh.resolve(),
                                       work / "texels", image, options.domain, work / "block", "-"],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if proc.returncode or "validation_errors=0 validation_warnings=0" not in proc.stdout:
                    raise RuntimeError(proc.stdout)
                times = dict(s.split("=", 1) for s in proc.stdout.splitlines() if s.startswith(("gpu=", "panel_gpu_ns=")))
                pixels = np.fromfile(image, np.uint8).reshape(2, 1832, 1920, 4)
                stats[kind] = {"eye_sha256":[hashlib.sha256(eye).hexdigest() for eye in pixels], "gpu_ns":int(times["panel_gpu_ns"])}
                if kind == "full":
                    reference = pixels
                else:
                    delta = np.abs(reference.astype(np.int16) - pixels)
            rows.append({"scene":name, "order":order, "window_slots":len({int(shape[4][0]) for shape in shapes if shape[4][0]>=0}),
                         "geometry_count":len(shapes), "max_eye_delta":[int(eye.max()) for eye in delta],
                         "eye_different_pixels":[int(np.any(eye,axis=2).sum()) for eye in delta], **stats})
    options.output.write_text(json.dumps({"gpu":times["gpu"], "domain":options.domain, "validation":[0,0],
                                         "fragment_modules":modules, "rows":rows}, indent=2) + "\n")

    if any(any(row["eye_different_pixels"]) for row in rows):
        raise SystemExit("Full and compact attachments differ")


if __name__ == "__main__":
    main()
