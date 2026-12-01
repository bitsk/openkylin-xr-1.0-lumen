#!/usr/bin/env python3
"""Build and replay RGB-ray source-over fixtures on a selected Vulkan device."""
import argparse
import ctypes
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess


def plane(slot, depth=1, x=0, width=1.95, yaw=0, flags=0, alpha=1):
    return [
        [x, 0, -depth, 0],
        [math.cos(yaw), 0, -math.sin(yaw), width],
        [0, -1, 0, 1.8],
        [64, 64, 0, 1 / 64],
        [slot, flags | (4 if 0 <= slot < 3 else 0), 0, 0],
        [1, 1, 1, alpha],
    ]


def fixtures():
    front, second, third, fourth = [plane(i, 1 + i * 0.23, width=1.9 + i * 0.25) for i in range(4)]
    # Texture bytes encode linear, premultiplied source colour in an sRGB image.
    base = [
        [0.8, 0.12, 0.05],
        [0.05, 0.7, 0.25],
        [0.23, 0.06, 0.85],
        [0.7, 0.75, 0.07],
        [0.12, 0.35, 0.62],
    ]

    def case(shapes, alphas, pano=True, variant="ordered", patterned=False):
        return dict(
            shapes=shapes, alphas=alphas, colors=base, pano=pano, variant=variant, patterned=patterned
        )

    tests = {
        "opaque": case([plane(0, flags=2)], [1, 1, 1, 1], False, "single"),
        "glass": case([plane(-1, 0.7, width=2.4), front], [1, 1, 1, 1]),
        "two": case([front, second], [0.5, 0.5, 1, 1]),
        "three": case([front, second, third], [0.5, 0.5, 0.5, 1]),
        "threshold": case([front, second, third], [254 / 255, 0.5, 0.5, 1]),
        "cumulative": case([front, second, third], [0.95, 0.95, 0.5, 1]),
        "four": case([front, second, third, fourth], [0.4, 0.5, 0.6, 1]),
        "crossing": case(
            [plane(0, yaw=0.38), plane(1, yaw=-0.38), third], [0.5, 0.5, 1, 1], True, "nearest"
        ),
        "chromatic-edge": case(
            [plane(0, x=-0.1, width=1.8), plane(1, x=-0.097, width=1.8)],
            [1, 1, 0.5, 0.5],
            True,
            "nearest",
        ),
        "stripe": case([front], [1, 1, 1, 1], False, "single", True),
        "wayland-wire": case(
            [plane(0, flags=1), plane(1, 1.2, flags=2)], [128 / 255, 1, 1, 1], False
        ),
        "coplanar": case([plane(2), plane(0), plane(1, 1.2)], [0.5, 1, 0.5, 1], True, "nearest"),
        "wayland-hole": case([plane(1, flags=1), plane(0, 1.2, flags=2)], [1, 0, 1, 1], False),
        "native-linear": case([plane(3), plane(1, 1.2, flags=2)], [1, 1, 1, 128 / 255], False),
    }
    tests["wayland-hole"]["transparent_source_shape"] = 0
    for key in ("wayland-wire", "native-linear"):
        tests[key]["colors"] = [[1, 0, 0], [0, 0, 1], [0, 1, 0], [1, 0, 0], base[4]]
    return tests


def srgb_byte(linear):
    s = 12.92 * linear if linear <= 0.0031308 else 1.055 * linear ** (1 / 2.4) - 0.055
    return int(round(255 * s))


def texture_bytes(case):
    output = bytearray()
    for i, rgb in enumerate(case["colors"]):
        a = round(255 * case["alphas"][i]) / 255 if i < 4 else 1
        for y in range(64):
            for x in range(64):
                gain = (1 if x % 8 < 4 else 0.06) if case["patterned"] and i == 0 else 1
                output.extend(
                    [
                        *(
                            round(srgb_byte(c * gain) * a) if i < 3 else srgb_byte(c * a * gain)
                            for c in rgb
                        ),
                        round(a * 255),
                    ]
                )
    return output


def instrument(source):
    # Count the invocation of the real source instruction and return its colour unchanged.
    glsl = """
int measured_channel;
uvec3 reads=uvec3(0), sequence=uvec3(0), panoramas=uvec3(0);
layout(set=0,binding=2,std430) buffer PixelCounts { uint values[]; } observed;
vec4 sampled(uint slot,vec4 result) {
    if (slot==12u) ++panoramas[measured_channel];
    else {
        sequence[measured_channel] |= (slot & 3u)<<(2u*min(reads[measured_channel],3u));
        ++reads[measured_channel];
    }
    return result;
}
"""
    pos = source.index("layout(location = 0) out vec4 out_color;")
    source = source[:pos] + glsl + source[pos:]
    found = 0
    for m in reversed(list(re.finditer(r"textureGrad\(sources\[(\d+)\],", source))):
        end = m.end()
        depth = 1
        while depth:
            depth += int(source[end] == "(") - int(source[end] == ")")
            end += 1
        source = (
            source[: m.start()]
            + "sampled("
            + m.group(1)
            + "u,"
            + source[m.start() : end]
            + ")"
            + source[end:]
        )
        found += 1
    if found != 14:
        raise ValueError(f"unexpected number of statically reachable window/panorama reads: {found}")
    source, n = re.subn(
        r"(float trace_channel\([^)]*\)\s*\{)", r"\1\n    measured_channel=channel;", source
    )
    if n != 1:
        raise ValueError("missing RGB trace entry")
    source = source.replace("void main() {", "void shade_pixel() {")
    return (
        source
        + """
void main() {
    shade_pixel();
    uint result=0u;
    for(int c=0;c<3;++c) {
        result |= ((sequence[c]&63u) | (reads[c]<<6u) | (min(panoramas[c],1u)<<9u))<<(10*c);
        if(reads[c]>3u || panoramas[c]>1u) result|=0x80000000u;
    }
    observed.values[uint(gl_FragCoord.y)*1920u+uint(gl_FragCoord.x)]=result;
}
"""
    )


def prepare(source, output, compiler):
    root = Path(__file__).resolve().parent
    shaders = source / "vultra-backend-direct/shaders"
    output.mkdir(exist_ok=True, parents=True)
    for variant, flags in {
        "ordered": ["-DORDERED_DEPTH=1"],
        "nearest": [],
        "single": ["-DSINGLE_WINDOW=1"],
    }.items():
        for metered in (False, True):
            name = variant + ("-count" if metered else "-production")
            dest = output / name
            dest.mkdir(exist_ok=True)
            frag = shaders / "raycast.frag"
            if metered:
                src = dest / "observed.frag"
                src.write_text(instrument(frag.read_text()))
                frag = src
            for file, kind, defines in [
                (shaders / "mesh.vert", "vert", []),
                (frag, "frag", ["-DHAS_TEXTURES=1", *flags]),
            ]:
                subprocess.run(
                    [
                        compiler,
                        "-V",
                        "--target-env",
                        "vulkan1.1",
                        "-I" + str(shaders),
                        *defines,
                        file,
                        "-o",
                        dest / f"raycast.{kind}.spv",
                    ],
                    check=True,
                )
    reference = output / "ray-inputs"
    reference.mkdir(exist_ok=True)
    shutil.copyfile(output / "nearest-production/raycast.vert.spv", reference / "raycast.vert.spv")
    subprocess.run(
        [
            compiler,
            "-V",
            "--target-env",
            "vulkan1.1",
            root / "rgb-ray-inputs.frag",
            "-o",
            reference / "raycast.frag.spv",
        ],
        check=True,
    )
    for case, config in fixtures().items():
        dst = output / case
        dst.mkdir(exist_ok=True)
        data = [0.0] * 28 + [len(config["shapes"]), float(config["pano"]), 12, 0]
        data[12:16] = [0.3, 0.5, 0.7, 0.2]
        for shape in config["shapes"]:
            data.extend(value for row in shape for value in row)
        data.extend([0.0] * (24 * (12 - len(config["shapes"])) + 12 * 4))
        block = bytearray(struct.pack(f"<{len(data)}f", *data))
        if "transparent_source_shape" in config:
            i = config["transparent_source_shape"]
            struct.pack_into("<II", block, (32 + 24 * i + 18) * 4, 0xFFFFFFFF, 0xFFFFFFFF)
        (dst / "block.bin").write_bytes(block)
        (dst / "textures.rgba").write_bytes(texture_bytes(config))
    (output / "manifest.json").write_text(json.dumps(fixtures(), indent=2) + "\n")
    shutil.copyfile(root / "alpha-readback.py", output / "alpha-readback.py")


def run(root, mesh, domain, binary, dest):
    dest.mkdir(parents=True)
    cases = json.loads((root / "manifest.json").read_text())
    for name, case in cases.items():
        job = dest / name
        job.mkdir()
        td = root / name
        # Named file storage only supplies fixture bytes. The staging input to the
        # Vulkan process is an inherited shared memory FD, with a distinct imported
        # external VkImage for each UBWC input in the device run.
        fd = ctypes.CDLL(None, use_errno=True).memfd_create(b"rgba-source", 0)
        if fd < 0:
            raise OSError(ctypes.get_errno(), "memfd_create")
        try:
            with os.fdopen(os.dup(fd), "wb") as src:
                src.write((td / "textures.rgba").read_bytes())
            for metered in (False, True):
                version = "count" if metered else "production"
                shader = root / (case["variant"] + "-" + version)
                pixels = job / (version + ".rgba")
                counts = job / "counts.u32"
                with (job / (version + ".log")).open("w") as log:
                    subprocess.run(
                        [
                            binary,
                            "layers",
                            shader,
                            mesh,
                            "/proc/self/fd/" + str(fd),
                            pixels,
                            domain,
                            td / "block.bin",
                            counts if metered else "-",
                        ],
                        stdout=log,
                        stderr=log,
                        pass_fds=(fd,),
                        check=True,
                    )
                if (
                    "validation_errors=0 validation_warnings=0"
                    not in (job / (version + ".log")).read_text()
                ):
                    raise RuntimeError(name + " validation summary missing")
            for f in (job / "count.rgba", job / "production.rgba", job / "counts.u32"):
                with f.open("rb") as src, gzip.open(str(f) + ".gz", "wb", compresslevel=1) as dst:
                    shutil.copyfileobj(src, dst)
                f.unlink()
        finally:
            os.close(fd)
        print(name, flush=True)
    capture_rays(root, mesh, domain, binary, dest)


def capture_rays(root, mesh, domain, binary, dest):
    fixture = root / "chromatic-edge"
    rgba = dest / "ray-inputs.rgba"
    counts = dest / "ray-inputs.f32"
    with (dest / "ray-inputs.log").open("w") as log:
        subprocess.run(
            [
                binary,
                "layers",
                root / "ray-inputs",
                mesh,
                fixture / "textures.rgba",
                rgba,
                domain,
                fixture / "block.bin",
                counts,
            ],
            check=True,
            stdout=log,
            stderr=log,
        )
    with counts.open("rb") as source, gzip.open(
        str(counts) + ".gz", "wb", compresslevel=4
    ) as dest_file:
        shutil.copyfileobj(source, dest_file)
    counts.unlink()
    rgba.unlink()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    subs = ap.add_subparsers(dest="verb", required=True)
    p = subs.add_parser("prepare")
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("compiler")
    p = subs.add_parser("run")
    p.add_argument("folder", type=Path)
    p.add_argument("mesh")
    p.add_argument("domain", choices=["local", "ubwc"])
    p.add_argument("binary")
    p.add_argument("dest", type=Path)
    args = ap.parse_args()
    if args.verb == "prepare":
        prepare(args.source.resolve(), args.output.resolve(), args.compiler)
    else:
        run(args.folder.resolve(), args.mesh, args.domain, args.binary, args.dest)
