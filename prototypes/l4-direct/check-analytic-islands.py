#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare complete RGB-corrected Vulkan panels before and after a static join."""
import argparse
import gzip
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import tarfile

import numpy as np
from PIL import Image


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def reference_colors():
    back = np.array([20, 128, 240]) / 255
    front = np.array([64, 128, 32]) / 255
    glass_back = np.array([0.8, 0.25, 0.45]) * 0.68 + back * 0.32
    layers = [back, glass_back, front + (1 - 128 / 255) * glass_back]
    return np.array([np.rint(255 * np.where(v <= 0.0031308, 12.92 * v,
                            1.055 * v ** (1 / 2.4) - 0.055)) for v in layers],
                    dtype=np.int16)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path, help="calibrated a081-0 vertex/index prefix")
    parser.add_argument("work", type=Path, help="disk directory for SPIR-V, fixtures and readbacks")
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(exist_ok=True, parents=True)
    shell = args.shell.resolve()
    shaders = shell / "vultra-backend-direct/shaders"
    validator = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    cargo_env = {**os.environ, "CARGO_HOME": str(Path(os.environ["LUMEN_BUILD_ROOT"]) / "cargo-home"),
                 "CARGO_TARGET_DIR": os.environ.get("CARGO_TARGET_DIR", str(work / "target")),
                 "RUSTFLAGS": "-D warnings", "LUMEN_ISLAND_FIXTURES": str(work)}
    run("cargo", "test", "--locked", "--offline", "-p", "vultra-backend-direct",
        "visibility_tests::export_island_readback_scenes", "--", "--ignored", "--exact",
        cwd=shell, env=cargo_env)
    run("c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
        Path(__file__).with_name("panel-readback.cpp"), "-lvulkan", "-o", work / "panel-readback")
    colors = [(64, 128, 32, 128), (20, 128, 240, 255)] + [(0, 0, 0, 0)] * 3
    textures = work / "input.rgba"
    textures.write_bytes(b"".join(bytes(c) * 64 * 64 for c in colors))
    expected = reference_colors()
    metrics = []
    selected = ("plane-center-horizontal", "cylinder-edge-horizontal")
    raw = {}

    def keep_panel(name, panel):
        data = io.BytesIO()
        Image.fromarray(panel.reshape(3664, 1920, 4)).save(data, format="PNG", compress_level=6)
        raw[name + ".png"] = data.getvalue()

    for pipeline, defines in [("nearest", []), ("ordered", ["-DORDERED_DEPTH=1"])]:
        spv = work / pipeline
        spv.mkdir(exist_ok=True)
        for stage, source, macros in [("vert", "mesh.vert", []),
                                      ("frag", "raycast.frag", ["-DHAS_TEXTURES=1", *defines])]:
            run(validator, "-V", "--target-env", "vulkan1.1", *macros, shaders / source,
                "-o", spv / f"raycast.{stage}.spv")
        for case in itertools.product(("plane", "cylinder"), ("center", "edge"),
                                      ("horizontal", "vertical")):
            name = "-".join(case)
            panels = []
            for state in ("split", "merged"):
                output = spv / f"{state}.rgba"
                result = run(work / "panel-readback", "layers", spv, args.mesh.resolve(),
                             textures, output, "local", work / f"{name}-{state}.bin", "-",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if "validation_errors=0 validation_warnings=0" not in result.stdout:
                    raise RuntimeError(result.stdout)
                panels.append(np.fromfile(output, np.uint8).reshape(2, 1832, 1920, 4))
            eyes = []
            for split, merged in zip(*panels):
                delta = np.count_nonzero(np.any(split != merged, axis=2))
                # Count a strided sample of the entire eye. All three independent
                # material combinations must occupy actual pixels in the capture.
                rgb = merged[::4, ::4, :3].astype(np.int16)
                counts = [int(np.count_nonzero(np.max(np.abs(rgb - color), axis=2) <= 1))
                          for color in expected]
                eyes.append({"differing_pixels": int(delta), "sha256": hashlib.sha256(merged).hexdigest(),
                             "reference_samples_back_glass_foreground": counts})
                if delta or min(counts) == 0:
                    raise AssertionError((pipeline, name, eyes))
            metrics.append({"pipeline": pipeline, "case": name, "eyes": eyes})
            if pipeline == "nearest" and name in selected:
                keep_panel(name + "-joined", panels[1])
            print(pipeline, name, "both eyes identical", flush=True)
    baseline = "e1c5eb1dc8fd2f4fd2cab7ec867fcec9129c1ae0"
    reference = work / "reference"
    reference.mkdir(exist_ok=True)
    path = "vultra-backend-direct/shaders"
    for name in run("git", "-C", shell, "ls-tree", "--name-only", baseline + ":" + path,
                    capture_output=True, text=True).stdout.splitlines():
        blob = run("git", "-C", shell, "show", f"{baseline}:{path}/{name}",
                   capture_output=True).stdout
        (reference / name).write_bytes(blob)
    for stage, name, flags in [("vert", "mesh.vert", []), ("frag", "raycast.frag", ["-DHAS_TEXTURES=1"])]:
        run(validator, "-V", "--target-env", "vulkan1.1", *flags, reference / name,
            "-o", reference / f"raycast.{stage}.spv")
    controls = []
    for name in selected:
        panels = []
        for state in ("split", "merged"):
            images = []
            for spv in (reference, work / "nearest"):
                output = spv / "independent.rgba"
                result = run(work / "panel-readback", "layers", spv, args.mesh.resolve(), textures,
                             output, "local", work / f"{name}-{state}-source-frames.bin", "-",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if "validation_errors=0 validation_warnings=0" not in result.stdout:
                    raise RuntimeError(result.stdout)
                images.append(np.fromfile(output, np.uint8).reshape(2, 1832, 1920, 4))
            if not np.array_equal(*images):
                raise AssertionError("ordinary SDF, rim or texture changed in " + name)
            panels.append(images[0])
            keep_panel(name + "-reference-" + state, images[0])
        delta = np.max(np.abs(panels[0].astype(np.int16) - panels[1]), axis=3)
        eyes = [{"different_pixels": int(np.count_nonzero(eye)), "max_channel_delta": int(eye.max())}
                for eye in delta]
        if any(eye["different_pixels"] == 0 for eye in eyes):
            raise AssertionError("control failed to reproduce the optical seam")
        controls.append({"case": name, "source_frame_baseline_split_vs_union": eyes,
                         "reference_split_and_union_panel_sha256": [hashlib.sha256(x).hexdigest() for x in panels],
                         "ordinary_sdf_full_rgba_difference": 0})
    with (work / "island-panels.tar.gz").open("wb") as out, gzip.GzipFile(
            fileobj=out, filename="", mode="wb", mtime=0) as compressed, tarfile.open(
            fileobj=compressed, mode="w|") as archive:
        for name, data in sorted(raw.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    (work / "readback.json").write_text(json.dumps({
        "panel_pixels": [1920, 3664], "validation_errors": 0, "validation_warnings": 0,
        "reference_rgb8": expected.tolist(), "cases": metrics, "reference_shell": baseline,
        "controls": controls}, indent=2) + "\n")


if __name__ == "__main__":
    main()
