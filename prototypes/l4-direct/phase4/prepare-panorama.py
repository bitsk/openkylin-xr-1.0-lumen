#!/usr/bin/env python3
"""Prepare the full stereo angular-chart comparison for host or target execution."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("mesh", type=Path, help="prefix of the untrimmed stereo .vertices/.indices")
    parser.add_argument("panorama", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir()
    direct = Path(__file__).resolve().parents[1]
    revision = "f2d346b81aaa188b45f765b1881891afb4290817"
    fixture = out / "panel-readback.cpp"
    fixture.write_bytes(subprocess.check_output(
        ["git", "-C", direct, "show", revision + ":prototypes/l4-direct/panel-readback.cpp"]))
    subprocess.run(["patch", "-p1", "-i", direct / "panorama-readback.patch"], cwd=out, check=True)
    fixture.write_text(fixture.read_text().replace("push(both, 0, 64)", "push(both, 0, 80)"))
    subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O2", "-Wall",
                    "-Wextra", "-Werror", "-I", direct, fixture,
                    *shlex.split(os.environ.get("LDFLAGS", "-lvulkan")), "-o", out / "panel-readback"], check=True)
    tree = "vultra-backend-direct/shaders"
    reference = "0f4faf573e4cfc76464ed15701aa22529497bbc8:" + tree
    sources = out / "reference-src"
    sources.mkdir()
    for name in subprocess.check_output(["git", "-C", args.shell, "ls-tree", "--name-only", reference],
                                        text=True).splitlines():
        (sources / name).write_bytes(subprocess.check_output(["git", "-C", args.shell,
                                                              "show", reference + "/" + name]))
    compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    for label, source in [("reference", sources), ("direct", args.shell.resolve() / tree)]:
        dest = out / label
        dest.mkdir()
        for name, stage in [("mesh.vert", "vert"), ("sky.frag", "frag")]:
            shader = dest / ("sky." + stage + ".spv")
            subprocess.run([compiler, "-V", "--target-env", "vulkan1.1", "-DHAS_PANORAMA",
                            source / name, "-o", shader], check=True)
            shutil.copyfile(shader, dest / ("raycast." + stage + ".spv"))

    if hashlib.sha256(args.panorama.read_bytes()).hexdigest() != (
            "73ad1ce4490fb17505c5ed7c62986a6321de00cf0d736f2864903e418d7f96e8"):
        raise ValueError("unexpected Qingkong panorama digest")
    with Image.open(args.panorama) as pano:
        (out / "sources.rgba").write_bytes(gzip.decompress((direct / "chart.rgba.gz").read_bytes())
                                            + pano.convert("RGBA").tobytes())
    for suffix in (".vertices", ".indices"):
        shutil.copyfile(str(args.mesh) + suffix, out / ("calibration" + suffix))
    count = (out / "calibration.indices").stat().st_size // 8
    (out / "draws").write_bytes(struct.pack("<16I", 0, 0, 0, 1920, 1832, 0, count, 0,
                                             1, 0, 1832, 1920, 1832, count, count, 0))
    shape = [0., 0., -1., 0., 1., 0., 0., 1.8, 0., -1., 0., 1.0125] + [0.] * 28
    commands = ["set -eu"]
    for weight in (0.05, 0.5, 0.95, 1.0):
        (out / f"shape-{weight}").write_bytes(struct.pack("<41f", *shape, weight))
        for label in ("reference", "direct"):
            commands.append(f"./panel-readback panorama-fade {label} calibration sources.rgba "
                            f"{label}-{weight}.rgba local shape-{weight} draws 16 16 > {label}-{weight}.log 2>&1")
    (out / "readback.sh").write_text("\n".join(commands) + "\n")


if __name__ == "__main__":
    main()
