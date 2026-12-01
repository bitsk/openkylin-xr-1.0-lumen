#!/usr/bin/env python3
"""Stage the Phase 4 colour, depth and projection-sampler tests in the shared build slot."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import struct
import subprocess
import sys


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    direct = Path(__file__).resolve().parents[1]
    run(sys.executable, direct / "phase3/check-dual-source.py", "--prepare",
        args.shell, args.mesh, out)
    run("patch", "-p1", "-i", direct / "phase4/depth-readback.patch", cwd=out)
    run(*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O2", "-Wall",
        "-Wextra", "-Werror", "-I", direct, out / "panel-readback.cpp",
        *shlex.split(os.environ.get("LDFLAGS", "-lvulkan")), "-o", out / "panel-readback")

    compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    shaders = args.shell.resolve() / "vultra-backend-direct/shaders"
    (out / "projected").mkdir()
    for source, dest, flags in [
        ("mesh.vert", "dual/core.vert", ["LAYER_DRAW", "PLANAR_DRAW", "OPAQUE_CORE"]),
        ("opaque_core.frag", "dual/core.frag", []),
        ("mesh.vert", "projected/raycast.vert", ["LAYER_DRAW", "PROJECTION_DRAW"]),
        ("layer.frag", "projected/raycast.frag", ["TEXTURE_INPUT", "PROJECTION_DRAW"]),
    ]:
        run(compiler, "-V", "--target-env", "vulkan1.1", *["-D" + f for f in flags],
            shaders / source, "-o", out / (dest + ".spv"))

    alpha = runpy.run_path(str(direct / "alpha-readback.py"))
    plane = alpha["plane"]
    case = alpha["fixtures"]()["two"].copy()
    case.update(shapes=[plane(0, .85, flags=4), plane(3, 1.15, flags=2),
                        plane(2, 1.55, flags=4)], alphas=[.5, .5, .25, 1])
    (out / "core-stack.texels").write_bytes(alpha["texture_bytes"](case))
    data = (out / "two.block").read_bytes()
    fmt = "<" + str(len(data) // 4) + "f"
    block = list(struct.unpack(fmt, data))
    block[28] = len(case["shapes"])
    for i, shape in enumerate(case["shapes"]):
        block[32 + 24*i:32 + 24*(i+1)] = [value for row in shape for value in row]
    (out / "core-stack.block").write_bytes(struct.pack(fmt, *block))

    script = out / "readback.sh"
    lines = [line.replace(" > ", " --anisotropy 16 > ") if line.startswith("./") else line
             for line in script.read_text().splitlines()]
    for mode, tree, suffix in [
        ("layers", "reference-shaders", "reference"), ("core-stack", "dual", "direct")
    ]:
        lines.append(f'./panel-readback {mode} {tree} calibration core-stack.texels '
                     f'core-{suffix}.rgba "$domain" core-stack.block - --anisotropy 16 '
                     f'> core-{suffix}.log 2>&1')
    for level in (1, 16):
        lines.append(f'./panel-readback projection-chart projected calibration chart.texels '
                     f'projection-{level}.rgba "$domain" chart.block - --anisotropy {level} '
                     f'> projection-{level}.log 2>&1')
    script.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
