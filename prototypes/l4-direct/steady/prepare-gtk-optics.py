#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a two-eye GPU readback kit from a private calibration mesh and pinned shaders."""
import argparse
import math
import os
from pathlib import Path
import runpy
import shlex
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DIRECT = HERE.parent
GENERIC_REV = "e19b8d0ce92b39eb05316a7bcb2c35bd095e5be0"
PLANAR_REV = "833c4b9e77137b9596feb041524aa24e5d42c8ba"


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def gtk_texels(target):
    """Use a private, headless GTK3 display. Only the two rendered texel planes leave it."""
    import time

    with TemporaryDirectory() as runtime:
        os.environ.update(XDG_RUNTIME_DIR=runtime, GDK_BACKEND="broadway", BROADWAY_DISPLAY=":31", NO_AT_BRIDGE="1")
        daemon = subprocess.Popen(["broadwayd", "--unixsocket=" + runtime + "/http.sock", ":31"],
                                  stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if daemon.poll() is not None:
                    raise RuntimeError("headless Broadway server exited")
                if list(Path(runtime).glob("broadway*.socket")):
                    break
                time.sleep(0.01)
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk
            import cairo

            with target.open("wb") as output:
                for index, title in enumerate(("Stage test notes", "Stage test reader")):
                    window = Gtk.OffscreenWindow()
                    window.set_default_size(420, 300)
                    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
                    box.set_border_width(18)
                    window.add(box)
                    box.add(Gtk.Label(label=title))
                    box.add(Gtk.Button(label="Focused window" if index == 0 else "Background window"))
                    box.add(Gtk.Label(label="Original GTK pixels\nFine text and edges"))
                    bar = Gtk.ProgressBar()
                    bar.set_fraction(0.68 if index == 0 else 0.38)
                    box.add(bar)
                    window.show_all()
                    while Gtk.events_pending():
                        Gtk.main_iteration_do(False)
                    canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, 420, 300)
                    context = cairo.Context(canvas)
                    context.set_source_rgb(*((0.18, 0.21, 0.27) if index == 0 else (0.37, 0.25, 0.16)))
                    context.paint()
                    window.draw(context)
                    canvas.flush()
                    src = memoryview(canvas.get_data()).cast("B")
                    pixels = bytearray(420 * 300 * 4)
                    for y in range(300):
                        for x in range(420):
                            alpha = min(255, 32 + min(x, 419 - x, y, 299 - y) * 24)
                            if index == 0 and 34 < x < 80 and 114 < y < 184:
                                alpha = 0 if 45 < x < 67 and 127 < y < 169 else 70
                            offset = (y * 420 + x) * 4
                            b, g, r = src[offset:offset + 3]
                            if index == 0 and 9 <= y < 12 and 15 <= x < 405:
                                r, g, b = 93, 147, 198
                            pixels[offset:offset + 4] = bytes(((r * alpha + 127) // 255,
                                (g * alpha + 127) // 255, (b * alpha + 127) // 255, alpha))
                    output.write(pixels)
                    window.destroy()
        finally:
            daemon.terminate()
            daemon.wait()


def shaders(repo, revision, target, temporary, flags):
    target.mkdir()
    temporary.mkdir()
    path = "vultra-backend-direct/shaders"
    names = subprocess.check_output(["git", "-C", repo, "ls-tree", "--name-only", revision + ":" + path],
                                    text=True).splitlines()
    for name in names:
        data = subprocess.check_output(["git", "-C", repo, "show", revision + ":" + path + "/" + name])
        (temporary / name).write_bytes(data)
    compiler = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    for stage, source, defines in (("vert", "mesh.vert", ["LAYER_DRAW"]),
                                    ("frag", "layer.frag", ["TEXTURE_INPUT", *flags])):
        run(compiler, "-V", "--target-env", "vulkan1.1", *["-D" + x for x in defines],
            temporary / source, "-o", target / ("raycast." + stage + ".spv"))


def scenes(kit):
    front = (0, 1.02, 0.08, 1.12, 0.8, 0.11)
    rear = (1, 1.36, -0.32, 1.38, 0.98, -0.13)
    for name, shapes in (("overlap", [front, rear]), ("front", [front]), ("rear", [rear])):
        block = [0.0] * 416  # Scene UBO prefix through projected_bounds, std140.
        block[12:16] = [0.32, 0.53, 0.74, 0.88]
        block[24:28] = [0.54, 0.3, 0.88, 0.4]
        block[28] = len(shapes)
        for i, (slot, depth, x, width, height, yaw) in enumerate(shapes):
            lanes = [[x, 0, -depth, 0], [math.cos(yaw), 0, -math.sin(yaw), width],
                     [0, -1, 0, height], [420, 300, 22, 1 / 300],
                     [slot, 5, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0]]
            block[32 + 28 * i:32 + 28 * (i + 1)] = [v for lane in lanes for v in lane]
        (kit / (name + ".block")).write_bytes(struct.pack("<416f", *block))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compositor", type=Path)
    parser.add_argument("mesh", type=Path, help="prefix of private .indices/.vertices calibration files")
    parser.add_argument("output", type=Path, help="empty directory on the active build device")
    parser.add_argument("--gtk-python", default=sys.executable, help="Python with GTK3/PyGObject/Cairo")
    parser.add_argument("--crop-exporter", type=Path,
                        help="native vultra-backend-direct release test executable from the occlusion revision")
    args = parser.parse_args()
    kit = args.output.resolve()
    kit.mkdir(parents=True, exist_ok=True)
    if any(kit.iterdir()):
        parser.error("output directory must be empty")
    cxx = shlex.split(os.environ.get("CXX", "c++"))
    ldflags = shlex.split(os.environ.get("LDFLAGS", "-lvulkan"))
    with TemporaryDirectory(dir=kit.parent) as work:
        work = Path(work)
        # Phase 3 builds the real dual-source, single-attachment readback renderer.
        runpy.run_path(str(DIRECT / "phase3/check-dual-source.py"))["program"](DIRECT, work)
        run("patch", "-p1", "-i", HERE / "gtk-optics.patch", cwd=work)
        run(*cxx, "-std=c++20", "-O2", "-I", DIRECT, work / "panel-readback.cpp",
            *ldflags, "-o", kit / "readback")
        run(*cxx, "-std=c++20", "-O2", HERE / "gtk-optics-compare.cpp", "-o", kit / "gtk-compare")
        for name, revision, flags in (("generic", GENERIC_REV, []), ("planar", PLANAR_REV, ["FLAT_WINDOW"])):
            shaders(args.compositor.resolve(), revision, kit / name, work / (name + "-src"), flags)
    run(args.gtk_python, __file__, "--capture", kit / "gtk.texels")
    scenes(kit)
    for suffix in (".indices", ".vertices"):
        shutil.copyfile(str(args.mesh) + suffix, kit / ("calibration" + suffix))
    if args.crop_exporter:
        env = dict(os.environ, GTK_OPTICS_KIT=str(kit))
        run(args.crop_exporter.resolve(), "visibility_tests::export_gtk_optical_occlusion", "--ignored",
            "--exact", "--nocapture", env=env)
        for name in ("cropped.indices", "cropped.draws"):
            if not (kit / name).is_file():
                raise RuntimeError("the exporter did not produce " + name)
    shutil.copyfile(HERE / "gtk-optics-run.sh", kit / "run.sh")
    (kit / "run.sh").chmod(0o755)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--capture":
        gtk_texels(Path(sys.argv[2]))
    else:
        main()
