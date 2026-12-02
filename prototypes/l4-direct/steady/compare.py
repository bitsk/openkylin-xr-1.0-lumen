#!/usr/bin/env python3
"""Compare complete capture summaries and verify their compressed-table checksums."""
import argparse
import csv
import json
from pathlib import Path

from analyze import checksum


def save(path, rows):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("captures", nargs="+")
    args = cli.parse_args()
    scenes, shaders = [], []
    for label in args.captures:
        data = json.loads((args.directory / (label + ".json")).read_text())
        if label != data["capture"]:
            raise ValueError("capture label mismatch")
        for name in ("frames_csv", "draws_csv", "display_csv"):
            info = data[name]
            if info is None:
                continue
            if checksum(args.directory / info["file"]) != info["sha256"]:
                raise ValueError(f"{label} has an incomplete {name}")
        for s in data["sections"]:
            key = {"capture": label, "section": s["id"], "scene": s["scene"], "rejected_scene_condition": s.get("scene_condition_rejected")}
            display = s["scanout"] or {}
            times = s["turnip_gpu_pass"]
            row = dict(
                key,
                direct_frames=s["frames"],
                traced_frames=times["n"],
                gpu_pass_p50_ms=times["p50_ms"],
                gpu_pass_p95_ms=times["p95_ms"],
                command_buffer_gpu_p50_ms=s["command_buffer_gpu"]["p50_ms"],
                command_buffer_gpu_p95_ms=s["command_buffer_gpu"]["p95_ms"],
                vblank_counter_steps=display.get("vblank_counter_increment"),
                measured_refresh_hz=display.get("counter_hz"),
                refreshes_minus_possible_completions=display.get("refreshes_minus_possible_completions"),
                refreshes_minus_certain_completions=display.get("refreshes_minus_certain_completions"),
            )
            for mode in ("scene", "warp", "untracked"):
                mode_data = s.get("atw", {}).get(mode, {})
                row[mode + "_frames"] = mode_data.get("frames")
                row[mode + "_pass_p95_ms"] = mode_data.get("gpu_pass", {}).get("p95_ms")
            scenes.append(row)
            for shader, dist in s["turnip_shader_sum_per_frame"].items():
                fnv = data["turnip_fs_to_spirv"].get(shader, [])
                sources = sorted({name for f in fnv for name in data["known_spirv_modules"].get(f, [])})
                shaders.append(
                    dict(
                        key,
                        turnip_fs=shader,
                        spirv_fnv64="|".join(fnv),
                        shader_modules="|".join(sources),
                        traced_frames=dist["n"],
                        draw_sum_p50_ms=dist["p50_ms"],
                        draw_sum_p95_ms=dist["p95_ms"],
                    )
                )
    save(args.directory / "scene-comparison.csv", scenes)
    if shaders:
        save(args.directory / "shader-comparison.csv", shaders)


if __name__ == "__main__":
    main()
