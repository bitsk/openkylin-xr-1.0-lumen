#!/usr/bin/env python3
"""Build the fixed stereo chart readback with pinned production shaders and a private native mesh."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DIRECT = HERE.parent
REF = "e19b8d0ce92b39eb05316a7bcb2c35bd095e5be0"
CROPPED = "897b05aaa876c5f1b922f208d5122c2e53b97110"
SINGLE = "7c80e931dd5237cc5cb8a7297a305ee6a54b336b"
SOURCES = (
    ("atw.vert", "background.vert", []),
    ("atw_background.frag", "background.frag", []),
    ("atw.vert", "focus.vert", ["-DFOCUS_OVERLAY"]),
    ("atw.frag", "focus.frag", []),
    ("atw.vert", "core.vert", ["-DFOCUS_OVERLAY", "-DFOCUS_ONLY"]),
    ("atw_focus.frag", "core.frag", []),
)


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def export(repo, rev, path):
    return subprocess.check_output(["git", "-C", repo, "show", rev + ":" + path])


def shaders(repo, rev, definitions, work, out):
    path = "vultra-backend-direct/shaders/"
    filenames = subprocess.check_output(["git", "-C", repo, "ls-tree", "--name-only", rev + ":" + path.rstrip("/")], text=True)
    work.mkdir()
    out.mkdir()
    for name in filenames.splitlines():
        (work / name).write_bytes(export(repo, rev, path + name))
    for source, name, flags in definitions:
        run(os.environ.get("GLSLANG_VALIDATOR", "glslangValidator"), "-V", "--target-env", "vulkan1.1",
            *flags, work / source, "-o", out / (name + ".spv"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("compositor", type=Path)
    p.add_argument("calibration", type=Path, help="Prefix of private native .indices/.vertices/.json inputs")
    p.add_argument("anyhow", type=Path, help="Host release libanyhow rlib from the locked build")
    p.add_argument("output", type=Path, help="Empty private output directory")
    p.add_argument("--single", action="store_true", help="Use the certified original/occluded focus branches in one draw per eye")
    p.add_argument("--aperture-elf", type=Path, help="Frozen experimental ELF to compare against the hole shaders")
    p.add_argument("--embedded-manifest", type=Path, help="Matching module offsets, sizes and SHA-256 values")
    a = p.parse_args()
    if bool(a.aperture_elf) != bool(a.embedded_manifest) or (a.aperture_elf and not a.single):
        p.error("an aperture comparison requires --single, --aperture-elf and --embedded-manifest")
    revision = SINGLE if a.single else CROPPED
    repo, kit, anyhow = a.compositor.resolve(), a.output.resolve(), a.anyhow.resolve()
    kit.mkdir(parents=True, exist_ok=True)
    if any(kit.iterdir()):
        p.error("output directory must be empty")
    cxx = shlex.split(os.environ.get("CXX", "c++"))
    with TemporaryDirectory(dir=kit) as temporary:
        work = Path(temporary)
        os.environ["CXX"] = "true"
        runpy.run_path(str(DIRECT / "phase3/check-dual-source.py"))["program"](DIRECT, work)
        run("patch", "-s", "-p1", "-i", HERE / "atw-readback.patch", cwd=work)
        run(*cxx, "-std=c++20", "-O2", "-I", DIRECT, work / "panel-readback.cpp", *shlex.split(os.environ.get("LDFLAGS", "-lvulkan")), "-o", kit / "readback")
        shaders(repo, REF, (("mesh.vert", "raycast.vert", ["-DLAYER_DRAW", "-DPLANAR_DRAW"]),
                            ("layer.frag", "raycast.frag", ["-DPLANAR_DRAW", "-DTEXTURE_INPUT"])),
                work / "reference", kit / "reference")
        shaders(repo, revision, SOURCES, work / "warp", kit / "warp")
        (work / "atw_optics.rs").write_bytes(export(repo, revision, "vultra-backend-direct/src/atw_optics.rs"))
        shutil.copyfile(HERE / "atw-lut.rs", work / "lut.rs")
        run("rustc", "--edition=2024", "-O", "-L", "dependency=" + str(anyhow.parent),
            "--extern", "anyhow=" + str(anyhow), work / "lut.rs", "-o", work / "lut-gen")
        meta = json.loads(Path(str(a.calibration) + ".json").read_text())
        (kit / "calibration.json").write_text(json.dumps({k: meta[k] for k in ("index_offsets", "index_counts")}) + "\n")
        for ext in ("indices", "vertices"):
            shutil.copyfile(str(a.calibration) + "." + ext, kit / ("calibration." + ext))
        run(work / "lut-gen", *map(str, meta["index_offsets"] + meta["index_counts"]), cwd=kit)
    shape = runpy.run_path(str(DIRECT / "alpha-readback.py"))["plane"](0, width=1.8, flags=2)
    shape[2][3] = 1.0125
    shape[3] = [1600., 900., 0., 1/900]
    shape[4][1] = 2
    block = [0.] * 28 + [1., 0., 0., 0.] + [v for row in shape for v in row]
    block.extend([0.] * (4 + 28 * 11 + 48))
    (kit / "chart.block").write_bytes(struct.pack("<416f", *block))
    (kit / "chart.texels").write_bytes(gzip.decompress((DIRECT / "chart.rgba.gz").read_bytes()))
    shutil.copyfile(HERE / "run-atw-optics.sh", kit / "run.sh")
    shutil.copyfile(HERE / "run-atw-hole.sh", kit / "run-hole.sh")
    if a.single:
        (kit / "single-draw").touch()
    if a.aperture_elf:
        blob = a.aperture_elf.read_bytes()
        manifest = json.loads(a.embedded_manifest.read_text())
        if hashlib.sha256(blob).hexdigest() != manifest["elf_sha256"]:
            raise ValueError("renderer SHA-256 differs from the manifest")
        out = kit / "aperture"
        out.mkdir()
        for stem, target in (("atw-mesh", "background.vert"), ("atw-background", "background.frag"),
                             ("atw-focus-mesh", "focus.vert"), ("atw-colour", "focus.frag"),
                             ("atw-focus-only", "core.vert"), ("atw-focus-colour", "core.frag")):
            record = manifest["modules"][stem + ".spv"]
            offset = record["elf_offset"]
            size = record.get("bytes", record.get("size"))
            spv = blob[offset:offset + size]
            if len(spv) != size or hashlib.sha256(spv).hexdigest() != record["sha256"]:
                raise ValueError("embedded module mismatch: " + stem)
            (out / (target + ".spv")).write_bytes(spv)
        shutil.copyfile(HERE / "run-atw-aperture.sh", kit / "run-aperture.sh")


if __name__ == "__main__":
    main()
