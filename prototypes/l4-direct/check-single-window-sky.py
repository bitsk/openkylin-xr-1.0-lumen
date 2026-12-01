#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the complete colour attachment for full-eye and disjoint sky/window draws."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess

import numpy as np


def run(*cmd, **kwargs):
    return subprocess.run(cmd, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path, help="calibrated a081-0 mesh prefix")
    parser.add_argument("work", type=Path, help="disk output directory under LUMEN_BUILD_ROOT")
    args = parser.parse_args()
    out = args.work.resolve()
    out.mkdir(exist_ok=True, parents=True)
    here = Path(__file__).resolve().parent
    shell = args.shell.resolve()
    env = {**os.environ, "CARGO_HOME": str(Path(os.environ["LUMEN_BUILD_ROOT"]) / "cargo-home"),
           "CARGO_TARGET_DIR": os.environ.get("CARGO_TARGET_DIR", str(out / "target")),
           "RUSTFLAGS": "-D warnings"}
    mesh = out / "a081"
    run("cargo", "run", "-p", "vultra-backend-direct", "--example", "trim-indices", "--release",
        "--offline", "--locked", "--", args.mesh.resolve(), mesh, "--tiles", env=env, cwd=shell)
    run("c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", here / "panel-readback.cpp",
        "-lvulkan", "-o", out / "panel-readback")
    for source, binary in [("plane.vert", "raycast.vert"), ("plane.frag", "raycast.frag"),
                           ("mesh.vert", "sky.vert"), ("sky.frag", "sky.frag")]:
        run(env.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V", "--target-env", "vulkan1.1",
            shell / "vultra-backend-direct/shaders" / source, "-o", out / (binary + ".spv"))
    chart = out / "chart.rgba"
    with gzip.open(here / "chart.rgba.gz", "rb") as source:
        chart.write_bytes(source.read())
    cases = []
    for name in ("files", "files-eye-height", "near"):
        panels = {}
        draws = {}
        for run_type in ("sky", "full", "tiles"):
            draw_list = out / f"a081-{name}-{run_type}.sky-draws"
            if run_type == "sky":
                sky = np.fromfile(out / f"a081-{name}-full.sky-draws", "<u4").reshape(-1, 8)
                sky[:, 7] = 0
                sky.tofile(draw_list)
            draws[run_type] = np.fromfile(draw_list, "<u4").reshape(-1, 8)
            panel = out / f"{name}-{run_type}.rgba"
            capture = run(out / "panel-readback", "window-sky", out, mesh, chart, panel, "local",
                          out / f"a081-{name}.sky-shape", draw_list,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if "validation_errors=0 validation_warnings=0" not in capture.stdout:
                raise RuntimeError(capture.stdout)
            panels[run_type] = np.fromfile(panel, np.uint8).reshape(2, 1832, 1920, 4)
        delta = np.any(panels["full"] != panels["tiles"], axis=3)
        chart_pixels = np.any(panels["full"] != panels["sky"], axis=3)
        if np.any(delta):
            raise RuntimeError(f"{name}: tile partition changed {int(delta.sum())} panel pixels")
        eyes = []
        for i, changed in enumerate(chart_pixels):
            commands = draws["tiles"][draws["tiles"][:, 0] == i]
            window = commands[commands[:, 7] == 1]
            # The partition must own every eye pixel exactly once, including
            # the calibrated black area outside all of the three optical domains.
            owners = np.zeros((1832, 1920), np.uint8)
            for _, x, y, w, h, _, _, _ in commands.astype(np.int64):
                y -= 1832 * i
                owners[y:y+h, x:x+w] += 1
            if not np.all(owners == 1):
                raise RuntimeError(f"{name}: overlapping or incomplete eye scissor coverage")
            eyes.append({"rgba_sha256": hashlib.sha256(panels["full"][i]).hexdigest(),
                         "different_rgba_bytes": 0, "chart_changed_pixel_count": int(changed.sum()),
                         "window_scissor_pixels": int((window[:, 3] * window[:, 4]).sum())})
        cases.append({"case": name, "eyes": eyes,
                      "draws": {k: len(draws[k]) for k in ("full", "tiles")},
                      "indices": {k: int(draws[k][:, 6].sum()) for k in ("full", "tiles")}})
        print(name, eyes)
    (out / "window-sky.json").write_text(json.dumps({
        "source": subprocess.check_output(["git", "-C", shell, "rev-parse", "HEAD"], text=True).strip(),
        "device": capture.stdout.split("gpu=")[-1].strip(), "eye_extent": [1920,1832],
        "scope": "RGBF window geometry on the calibrated MIX mesh. Identity head rotation, eye heights 0 m and 1.4 m are specified test poses. The third case crosses the eye plane. Realized chart pixel coverage counts differences against the same sky without the window.",
        "validation_errors": 0, "validation_warnings": 0, "cases": cases}, indent=2) + "\n")


if __name__ == "__main__":
    main()
