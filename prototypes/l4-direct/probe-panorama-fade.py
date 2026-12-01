#!/usr/bin/env python3
"""Time the resident panorama at a fixed blend and compare exact stereo attachment bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

import numpy as np
from PIL import Image

REVISION = "b9e3f4b612218bbd370663744083f4dbf1a02564"
QINGKONG = "73ad1ce4490fb17505c5ed7c62986a6321de00cf0d736f2864903e418d7f96e8"


def run(*cmd, **options):
    return subprocess.run(cmd, check=True, **options)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("shell", type=Path)
    a.add_argument("geometry", type=Path, help="output of check-single-window-sky.py")
    a.add_argument("panorama", type=Path, help="qingkong-360.png")
    a.add_argument("work", type=Path, help="disk output directory")
    a.add_argument("--suite", choices=("dispatch", "specialization"), required=True)
    a.add_argument("--blend", type=float, nargs="+", default=[0.5])
    a.add_argument("--repeats", type=int, default=3)
    opt = a.parse_args()
    here = Path(__file__).resolve().parent
    out = opt.work.resolve()
    out.mkdir(parents=True, exist_ok=True)
    geom = opt.geometry.resolve()
    if hashlib.sha256(opt.panorama.read_bytes()).hexdigest() != QINGKONG:
        raise ValueError("Qingkong panorama digest differs")
    if opt.repeats < 1 or not all(0 < x <= 1 for x in opt.blend):
        raise ValueError("expected positive repeats and blend in (0,1]")
    fixture = "f2d346b81aaa188b45f765b1881891afb4290817:prototypes/l4-direct/panel-readback.cpp"
    (out / "panel-readback.cpp").write_bytes(run("git", "-C", here, "show", fixture, capture_output=True).stdout)
    run("patch", "--batch", "-p1", "-i", here / "panorama-readback.patch", cwd=out)
    run("c++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2", "-I", here,
        out / "panel-readback.cpp", "-lvulkan", "-o", out / "panel-fade")
    source = out / "source"
    source.mkdir(exist_ok=True)
    tree = REVISION + ":vultra-backend-direct/shaders"
    names = run("git", "-C", opt.shell, "ls-tree", "--name-only", tree,
                capture_output=True, text=True).stdout.splitlines()
    for name in names:
        (source / name).write_bytes(run("git", "-C", opt.shell, "show",
                                        tree + "/" + name, capture_output=True).stdout)
    frag = (source / "raycast.frag").read_text()
    literal = frag.replace("sample_source(int(scene.settings.z), uv,", "textureGrad(sources[1], uv,")
    if literal == frag:
        raise ValueError("could not locate panorama sampler call")
    (source / "literal.frag").write_text(literal)
    begin = literal.index("    const float opacity_cutoff = 0.995;", literal.index("float trace_channel("))
    end = literal.index("\n}", begin)
    (source / "pano-only.frag").write_text(literal[:begin] + "    return sky_channel(channel,ray,dx,dy);" + literal[end:])
    if opt.suite == "specialization":
        configs = [("generic", "full"), ("single", "full"), ("literal", "full"), ("literal", "tiles")]
    else:
        configs = [("generic", "full"), ("generic", "tiles"), ("generic-literal", "full"), ("generic-literal", "tiles")]
    compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    for name in dict(configs):
        dst = out / name
        dst.mkdir(exist_ok=True)
        fs = "literal.frag" if "literal" in name else "raycast.frag"
        macros = ["-DHAS_TEXTURES=1"]
        if name in ("single", "literal"):
            macros.append("-DSINGLE_WINDOW=1")
        for entry, shader, flags in [("raycast.vert", "mesh.vert", []), ("raycast.frag", fs, macros),
                                     ("sky.vert", "mesh.vert", []), ("sky.frag", "pano-only.frag", ["-DHAS_TEXTURES=1"])]:
            run(compiler, "-V", "--target-env", "vulkan1.1", *flags, source / shader,
                "-o", dst / (entry + ".spv"), stdout=subprocess.DEVNULL)
    (out / "inputs.rgba").write_bytes((geom / "chart.rgba").read_bytes() + Image.open(opt.panorama).convert("RGBA").tobytes())
    rows = []
    for blend in opt.blend:
        block = out / "shape"
        block.write_bytes((geom / "a081-files.sky-shape").read_bytes() + struct.pack("<f", blend))
        reference = None
        for index in range(opt.repeats):
            for name, draw in (configs if index % 2 == 0 else reversed(configs)):
                image = out / (name + "-" + draw + ".rgba")
                result = run(out / "panel-fade", "panorama-fade", out / name, geom / "a081",
                             out / "inputs.rgba", image, "local", block,
                             geom / f"a081-files-{draw}.sky-draws",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if "validation_errors=0 validation_warnings=0" not in result.stdout:
                    raise RuntimeError(result.stdout)
                gpu = next(line[4:] for line in result.stdout.splitlines() if line.startswith("gpu="))
                stamp = next(line[13:] for line in result.stdout.splitlines() if line.startswith("panel_gpu_ns="))
                panel = np.fromfile(image, np.uint8).reshape(2, 1832, 1920, 4)
                if reference is None:
                    reference = panel.copy()
                delta = np.abs(reference.astype(np.int16) - panel)
                rows.append({"blend": blend, "variant": f"{name}-{draw}", "pass": index,
                             "gpu_ms": int(stamp) / 1e6,
                             "differing_eye_pixels": [int(np.any(d, axis=2).sum()) for d in delta],
                             "max_delta": [int(d.max()) for d in delta],
                             "eye_sha256": [hashlib.sha256(eye).hexdigest() for eye in panel]})
    (out / "result.json").write_text(json.dumps({"gpu":gpu, "validation":[0, 0], "rows":rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
