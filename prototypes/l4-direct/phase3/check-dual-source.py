#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the real panel shaders and hardware RGB blend against the archived compositor."""
import argparse
from contextlib import nullcontext
import gzip
import importlib.util
import json
import os
from pathlib import Path
import shlex
import struct
import subprocess
from tempfile import TemporaryDirectory

import numpy as np


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def program(here, output):
    p = output / "panel-readback.cpp"
    src = (here / p.name).read_text()
    src = src.replace("enum class RenderKind { Spatial, Mesh, Direct, Sky };",
                      "enum class RenderKind { Spatial, Mesh, Direct, Sky, Glass };")
    src = src.replace('const bool layers = mode == "layers";',
                      'const bool chart = mode == "multidraw-chart";\n'
                      '    const bool dual = chart || mode == "multidraw";\n'
                      '    const bool layers = dual || mode == "layers";')
    src = src.replace('const uint32_t sw = layers ? 64 : SW, sh = layers ? 64 : SH;',
                      'const uint32_t sw = layers && !chart ? 64 : SW, sh = layers && !chart ? 64 : SH;')
    src = src.replace('const unsigned nimages = layers ? 5 : 1;',
                      'const unsigned nimages = layers && !chart ? 5 : 1;')
    src = src.replace('const auto fmt=layers && i<3 ? Format::eR8G8B8A8Unorm : color;',
                      'const auto fmt=layers && !chart && i<3 ? Format::eR8G8B8A8Unorm : color;')
    src = src.replace('            if(layers) {\n                for(unsigned i=0;',
                      '            if(layers && !chart) {\n                for(unsigned i=0;')
    src = src.replace('        auto feat = phys.getFeatures();', '''        auto feat = phys.getFeatures();
        if (dual && !feat.dualSrcBlend) throw runtime_error("dualSrcBlend unavailable");''')
    src = src.replace('const auto name = kind == RenderKind::Sky ? "sky" :',
                      'const auto name = kind == RenderKind::Glass ? "glass" : kind == RenderKind::Sky ? "sky" :')
    src = src.replace('            PipelineColorBlendStateCreateInfo bs', '''            if (dual) {
                ba.blendEnable = VK_TRUE;
                ba.srcColorBlendFactor = BlendFactor::eOne;
                ba.dstColorBlendFactor = BlendFactor::eOneMinusSrc1Color;
                ba.colorBlendOp = BlendOp::eAdd;
                ba.srcAlphaBlendFactor = BlendFactor::eOne;
                ba.dstAlphaBlendFactor = BlendFactor::eZero;
                ba.alphaBlendOp = BlendOp::eAdd;
            }
            PipelineColorBlendStateCreateInfo bs''')
    src = src.replace('DescriptorType::eCombinedImageSampler, 26)', 'DescriptorType::eCombinedImageSampler, dual ? 338 : 26)')
    src = src.replace('DescriptorType::eUniformBuffer, 2)};', 'DescriptorType::eUniformBuffer, dual ? 26 : 2)};')
    src = src.replace('DescriptorPoolCreateInfo({}, 3, sizes)', 'DescriptorPoolCreateInfo({}, dual ? 26 : 3, sizes)')
    src = src.replace('PushConstantRange push(both, 0, 64);\n            auto pl', 'PushConstantRange push(both, 0, dual ? 80 : 64);\n            auto pl')
    src = src.replace('            UniquePipeline skyPipe;', '''            UniquePipeline glassPipe;
            if (dual) glassPipe = createPipeline(*pl, RenderKind::Glass);
            UniquePipeline skyPipe;''')
    src = src.replace('            for(unsigned eye=0;eye<2;++eye) {\n                for(int i=0;i<int(block.settings[0]);++i)',
                      '''            std::array<std::vector<DescriptorSet>,2> layerSets;
            for(unsigned eye=0;eye<2;++eye) {
                for(int i=0;i<int(block.settings[0]);++i)''')
    src = src.replace('                if(measure_counts) {\n                    DescriptorBufferInfo target', '''                if (dual) {
                    for (int i=0;i<int(block.settings[0]);++i) {
                        auto layer = setFor(*dl);
                        layerSets[eye].push_back(layer);
                        auto selected = desc;
                        if (block.shapes[i].material[0] >= 0)
                            selected[0] = desc.at(static_cast<size_t>(block.shapes[i].material[0]));
                        std::array<WriteDescriptorSet,2> writes{
                            WriteDescriptorSet(layer,0,0,1,DescriptorType::eUniformBuffer,nullptr,&buf),
                            WriteDescriptorSet(layer,1,0,13,DescriptorType::eCombinedImageSampler,selected.data())};
                        dev->updateDescriptorSets(writes,{});
                    }
                }
                if(measure_counts) {
                    DescriptorBufferInfo target''')
    src = src.replace('                drawEyeMesh(eye, *pipe, *skyPipe);', '''                if (dual) {
                    for (int rank=0;rank<int(block.settings[0]);++rank) {
                        for (int i=0;i<int(block.settings[0]);++i) {
                            c.bindPipeline(PipelineBindPoint::eGraphics,
                                block.shapes[i].material[0]<0 ? *glassPipe : *pipe);
                            c.bindDescriptorSets(PipelineBindPoint::eGraphics,*pl,0,layerSets[eye][i],{});
                            const std::array<int,4> draw{i,rank,0,0};
                            c.pushConstants(*pl,both,64,16,draw.data());
                            drawEyeMesh(eye);
                        }
                    }
                } else drawEyeMesh(eye, *pipe, *skyPipe);''')
    src = src.replace('if (dual) glassPipe', 'if (dual && !chart) glassPipe')
    p.write_text(src)
    exe = output / "panel-readback"
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    linker = shlex.split(os.environ.get("LDFLAGS", "-lvulkan"))
    run(*compiler, "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-I", here, p, *linker, "-o", exe)
    return exe


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("shell", type=Path)
    ap.add_argument("mesh", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--prepare", action="store_true", help="stage a readback kit for another Vulkan device")
    ap.add_argument("--ubwc", action="store_true", help="import a Qualcomm-compressed DMA-BUF")
    args = ap.parse_args()
    here = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("alpha", here / "alpha-readback.py")
    alpha = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(alpha)
    validator = os.environ.get("GLSLANG_VALIDATOR", "glslangValidator")
    tree = "vultra-backend-direct/shaders"
    if args.prepare:
        args.output.mkdir()
    workspace = nullcontext(args.output.resolve()) if args.prepare else TemporaryDirectory(
        dir=args.output.resolve().parent)
    with workspace as tmp:
        out = Path(tmp)
        exe = program(here, out)
        ref, layered = out / "reference", args.shell.resolve() / tree
        ref.mkdir()
        for name in subprocess.check_output(
                ["git", "-C", args.shell, "ls-tree", "--name-only", f"f21f19f:{tree}"], text=True).splitlines():
            (ref / name).write_bytes(subprocess.check_output(["git", "-C", args.shell, "show", f"f21f19f:{tree}/{name}"]))
        for tag, sources, pairs in [
            ("reference-shaders", ref, [("mesh.vert", "raycast.vert", []),
                ("raycast.frag", "raycast.frag", ["-DHAS_TEXTURES"])]),
            ("reference-chart", ref, [("plane.vert", "raycast.vert", []),
                ("plane.frag", "raycast.frag", [])]),
            ("dual-chart", layered, [("mesh.vert", "raycast.vert", ["-DLAYER_DRAW", "-DPLANAR_DRAW"]),
                ("layer.frag", "raycast.frag", ["-DPLANAR_DRAW", "-DTEXTURE_INPUT"])]),
            ("dual", layered, [("mesh.vert", "raycast.vert", ["-DLAYER_DRAW"]),
                ("mesh.vert", "glass.vert", ["-DLAYER_DRAW"]),
                ("layer.frag", "raycast.frag", ["-DCHECK_RANK", "-DTEXTURE_INPUT"]),
                ("layer.frag", "glass.frag", ["-DCHECK_RANK"])]),
        ]:
            dest = out / tag
            dest.mkdir()
            for src, name, flags in pairs:
                run(validator, "-V", "--target-env", "vulkan1.1", *flags, sources/src,
                    "-o", dest/(name+".spv"), stdout=subprocess.DEVNULL)
        cases = {}
        for name in ("two", "glass", "crossing", "chromatic-edge", "chart"):
            if name == "chart":
                shapes = [alpha.plane(0, width=1.8, flags=2)]
                shapes[0][2][3] = 1.0125
                shapes[0][3] = [1600., 900., 0., 1/900]
                shapes[0][4][1] = 2  # Opaque sRGB image view.
                texture = gzip.decompress((here/"chart.rgba.gz").read_bytes())
                modes = [("reference-chart", "direct"), ("dual-chart", "multidraw-chart")]
            else:
                case = alpha.fixtures()[name]
                shapes = case["shapes"][:3]
                texture = alpha.texture_bytes(case)
                modes = [("reference-shaders", "layers"), ("dual", "multidraw")]
            block = [0.] * 28 + [len(shapes), 0., 0., 0.]
            block[12:16] = [0.3, 0.5, 0.7, 0.2]
            for shape in shapes:
                block.extend(v for row in shape for v in row)
            block.extend([0.] * (24*(12-len(shapes))+48))
            (out/f"{name}.block").write_bytes(struct.pack(f"<{len(block)}f", *block))
            (out/f"{name}.texels").write_bytes(texture)
            cases[name] = modes
        if args.prepare:
            for suffix in (".vertices", ".indices"):
                (out/f"calibration{suffix}").write_bytes(Path(str(args.mesh)+suffix).read_bytes())
            lines = ["#!/bin/sh", "set -eu", "domain=${1:?local or ubwc}"]
            for name, modes in cases.items():
                for tag, mode in modes:
                    extra = "" if mode == "direct" else f" {name}.block -"
                    lines.append(f'./panel-readback {mode} {tag} calibration {name}.texels '
                                 f'{name}-{tag}.rgba "$domain"{extra} > {name}-{tag}.log 2>&1')
            (out/"readback.sh").write_text("\n".join(lines)+"\n")
            return
        results = []
        for name, modes in cases.items():
            timing = []
            outputs = []
            for tag, mode in modes:
                pos = out / f"{name}-{tag}.rgba"
                command = [exe, mode, out/tag, args.mesh.resolve(), out/f"{name}.texels", pos,
                           "ubwc" if args.ubwc else "local"]
                if mode != "direct":
                    command.extend((out/f"{name}.block", "-"))
                call = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if call.returncode or "validation_errors=0 validation_warnings=0" not in call.stdout:
                    raise RuntimeError(call.stdout)
                timing.append(int(next(x.split("=", 1)[1] for x in call.stdout.splitlines()
                                       if x.startswith("panel_gpu_ns="))))
                outputs.append(pos)
            result = compare(name, timing, outputs)
            if name == "chart":
                result["mtf50"] = []
                for panel in outputs:
                    summary = panel.with_suffix(".json")
                    run("python3", here/"check-rgb-mtf.py", str(args.mesh)+".exact", panel, summary)
                    metrics = json.loads(summary.read_text())
                    result["mtf50"].append([
                        eye["regions"]["center"]["G"]["mtf50_cycles_per_panel_pixel"]
                        for eye in metrics["eyes"]])
            results.append(result)
        output = {"validation": [0, 0], "scenes":results,
                  "scope":"Offscreen sRGB attachment from dual-source and archived single-write blending, both with calibration mesh."}
        args.output.write_text(json.dumps(output,indent=2)+"\n")


def compare(name, timings, outputs):
    old, new = [np.fromfile(path, np.uint8).reshape(2, 1832, 1920, 4) for path in outputs]
    diff = np.abs(old.astype(np.int16)-new)
    return dict(case=name, gpu_ns=timings,
                per_eye_max_code_delta=[int(e.max()) for e in diff],
                per_eye_pixels_over_one=[int(np.any(e>1,axis=2).sum()) for e in diff])


if __name__ == "__main__":
    main()
