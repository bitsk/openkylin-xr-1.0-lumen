#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extend the GTK optical readback with a magenta sky-only negative control."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SHADERS = "vultra-backend-direct/shaders"
REV = "2959096eba85f166facc8c02ebd242f775842ded"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compositor", type=Path)
    parser.add_argument("gtk_kit", type=Path, help="output of prepare-gtk-optics.py")
    parser.add_argument("exporter", type=Path, help="native Direct lib test binary with export_gtk_optical_occlusion")
    parser.add_argument("output", type=Path)
    parser.add_argument("--certified-interiors", action="store_true",
                        help="also validate the calibrated colour-replacement draw inside each window")
    parser.add_argument("--constant-field", action="store_true",
                        help="validate certified constant GTK colours and run a visible negative control")
    args = parser.parse_args()
    if args.constant_field:
        args.certified_interiors = True
    kit = args.output.resolve()
    kit.mkdir(parents=True, exist_ok=True)
    if any(kit.iterdir()):
        parser.error("output directory must be empty")
    for name in ("calibration.indices", "calibration.vertices", "gtk.texels", "overlap.block"):
        shutil.copyfile(args.gtk_kit / name, kit / name)
    shutil.copytree(args.gtk_kit / "planar", kit / "scene")
    controls = dict(os.environ, GTK_OPTICS_KIT=str(kit), GTK_OPTICS_SKY="1")
    if args.certified_interiors:
        controls["GTK_OPTICS_CORE"] = "1"
    if args.constant_field:
        controls["GTK_OPTICS_CONSTANT"] = "1"
    run(args.exporter.resolve(), "visibility_tests::export_gtk_optical_occlusion", "--exact", "--ignored",
        env=controls)
    if args.constant_field and not all((kit / f"constant{eye}.block").is_file() for eye in (0, 1)):
        raise ValueError("exporter did not produce both eye-specific constant-colour uniform blocks")
    commands = list(struct.iter_unpack("<8I", (kit / "cropped.draws").read_bytes()))
    if any(not any(command[:2] == (eye, 2) for command in commands) for eye in (0, 1)):
        raise ValueError("the native exporter did not include certified sky draws for both eyes")
    if args.certified_interiors and {c[1] for c in commands} != {0, 1, 2, 3, 4}:
        raise ValueError("missing certified foreground or underlay draw")
    block = list(struct.unpack("<416f", (kit / "overlap.block").read_bytes()))
    block[:12] = [.20, .38, .72, 1., .49, .69, .83, 1., .09, .12, .21, 1.]
    block[24:26] = [32., 22.]
    (kit / "scene.block").write_bytes(struct.pack("<416f", *block))
    if args.certified_interiors:
        for i in range(2):
            block[32+i*28+17] = 4.0
        (kit / "planar.block").write_bytes(struct.pack("<416f", *block))
    with TemporaryDirectory(dir=kit.parent) as work:
        work = Path(work)
        runpy.run_path(str(HERE.parent / "phase3/check-dual-source.py"))["program"](HERE.parent, work)
        patches = ["gtk-optics.patch", "sky-optics.patch"]
        if args.certified_interiors:
            patches.append("opaque-core-optics.patch")
        if args.constant_field:
            patches.append("constant-field-optics.patch")
        for patch in patches:
            run("patch", "-p1", "-i", HERE / patch, cwd=work)
        cxx = shlex.split(os.environ.get("CXX", "c++"))
        run(*cxx, "-O2", "-std=c++20", "-I", HERE.parent, work / "panel-readback.cpp",
            *shlex.split(os.environ.get("LDFLAGS", "-lvulkan")), "-o", kit / "readback")
        compare_src, compare = ("opaque-core-compare.cpp", "compare") if args.certified_interiors else ("sky-optics-compare.cpp", "sky-compare")
        run(*cxx, "-O2", "-std=c++20", HERE / compare_src, "-o", kit / compare)
        repo = args.compositor.resolve()
        for name in subprocess.check_output(["git", "-C", repo, "ls-tree", "--name-only", REV+":"+SHADERS],
                                            text=True).splitlines():
            (work / name).write_bytes(subprocess.check_output(["git", "-C", repo,
                                                               "show", REV+":"+SHADERS+"/"+name]))
        for suffix, source, flags in (("vert", "mesh.vert", ["-DSKY_ONLY"]), ("frag", "sky.frag", [])):
            run(os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"),
                "-V", "--target-env", "vulkan1.1", *flags, work / source,
                "-o", kit / "scene" / ("sky."+suffix+".spv"))
        if args.certified_interiors:
            core_rev = "8596bde22f3b1aef157d666110264836b7b6d3e9"
            for name in subprocess.check_output(["git", "-C", repo, "ls-tree", "--name-only", core_rev+":"+SHADERS],
                                                text=True).splitlines():
                (work / name).write_bytes(subprocess.check_output(["git", "-C", repo,
                                                                   "show", core_rev+":"+SHADERS+"/"+name]))
            (kit / "scene").rename(kit / "bordered")
            shutil.copytree(kit / "bordered", kit / "planar")
            variants = [
                ("bordered/core.vert.spv", "mesh.vert", ["OPAQUE_CORE", "LAYER_DRAW"]),
                ("bordered/core.frag.spv", "opaque_core.frag", ["GENERIC_UV"]),
                ("planar/core.vert.spv", "mesh.vert", ["OPAQUE_CORE", "PLANAR_DRAW", "LAYER_DRAW"]),
                ("planar/core.frag.spv", "opaque_core.frag", []),
                ("planar/raycast.vert.spv", "mesh.vert", ["PLANAR_DRAW", "LAYER_DRAW"]),
                ("planar/raycast.frag.spv", "layer.frag", ["PLANAR_DRAW", "TEXTURE_INPUT"]),
            ]
            for target, source, flags in variants:
                run(os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V", "--target-env", "vulkan1.1",
                    *["-D"+flag for flag in flags], work / source, "-o", kit / target)
        if args.constant_field:
            rev = "4e9db8cc8440a74f7eaae56d40c53b9a49a625e6"
            for name in subprocess.check_output(["git", "-C", repo, "ls-tree", "--name-only", rev+":"+SHADERS],
                                                text=True).splitlines():
                (work / name).write_bytes(subprocess.check_output(["git", "-C", repo,
                                                                   "show", rev+":"+SHADERS+"/"+name]))
            for shape, mode in (("bordered", "FLAT_WINDOW"), ("planar", "PLANAR_DRAW")):
                shutil.copytree(kit / shape, kit / ("ref-" + shape))
                for target, source, flags in (
                    ("raycast.frag.spv", "layer.frag", [mode, "TEXTURE_INPUT"]),
                    ("core.frag.spv", "opaque_core.frag", ["GENERIC_UV"] if shape == "bordered" else [])
                ):
                    run(os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V", "--target-env", "vulkan1.1",
                        "-DCONSTANT_COLOUR", *["-D"+flag for flag in flags], work / source,
                        "-o", kit / shape / target)
    runner = "opaque-core-run.sh" if args.certified_interiors else "sky-optics-run.sh"
    if args.constant_field:
        runner = "constant-field-run.sh"
    shutil.copyfile(HERE / runner, kit / "run.sh")
    (kit / "run.sh").chmod(0o755)


if __name__ == "__main__":
    main()
