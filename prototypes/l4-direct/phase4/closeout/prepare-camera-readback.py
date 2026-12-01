"""Prepare a stereo readback with a synthetic camera and a premultiplied test window."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    parser.add_argument("phase4_optics_kit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir()
    here = Path(__file__).resolve().parent
    source = out / "panel-readback.cpp"
    source.write_bytes((args.phase4_optics_kit / source.name).read_bytes())
    subprocess.run(["patch", "-p1", "-i", here / "synthetic-camera.patch"], cwd=out, check=True)
    subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-O2",
                    "-I", here.parents[1], source, *shlex.split(os.environ.get("LDFLAGS", "-lvulkan")),
                    "-o", out / "panel"], check=True)
    shaders = args.shell / "vultra-backend-direct/shaders"
    planar = ["-DTEXTURE_INPUT=1", "-DPLANAR_DRAW=1", "-DWINDOW_BACKDROP=1"]
    for src, dst, flags in (
        ("mesh.vert", "raycast.vert", ["-DLAYER_DRAW=1", *planar]),
        ("layer.frag", "raycast.frag", planar),
        ("mesh.vert", "sky.vert", []),
        ("sky.frag", "sky.frag", []),
    ):
        subprocess.run([os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V",
                        "--target-env", "vulkan1.1", "-DHAS_CAMERA=1", *flags, shaders / src,
                        "-o", out / (dst + ".spv")], check=True)

    # std140 Scene with a single planar AR24 window and synthetic stereo calibration.
    scene = np.zeros((8 + 12*6 + 12 + 14 + 7, 4), dtype="<f4")
    scene[7, 0] = 1
    scene[8:14] = [[0, 0, -1.3, 0], [1, 0, 0, .33], [0, -1, 0, .22],
                   [64, 64, 4, 1/64], [0, 4, 0, 0], [1, 1, 1, 1]]
    scene[-7:] = [[11, 23, 16, 32], [.04, -.009, .002, -.0004], [.999, 0, .045, 0],
                  [0, -1, 0, 0], [.045, 0, -.999, 0], [32, 64, 0, 0], [.88, .95, 1, 0]]
    scene.tofile(out / "scene")
    textures = np.zeros((5, 64, 64, 4), dtype="u1")
    y, x = np.indices((64, 64))
    textures[1] = np.stack((x*4, y*4, (x % 32 < 16)*230, np.full_like(x, 255)), axis=-1)
    textures.tofile(out / "camera-only-surfaces")
    alpha = np.where(x < 14, 0, np.where(x < 40, 128, 255))
    textures[0] = np.stack(((x % 8 < 4)*alpha, (y % 10 < 5)*alpha, (x % 3 == 0)*alpha, alpha), axis=-1)
    textures.tofile(out / "surfaces")


if __name__ == "__main__":
    main()
