#!/usr/bin/env python3
"""Compare full and clipped background passes from the calibrated Adreno readback."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("readbacks", type=Path)
    cli.add_argument("exact", type=Path)
    cli.add_argument("kit", type=Path)
    cli.add_argument("binary", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--comparison", choices=("hole", "aperture"), default="hole")
    cli.add_argument("--shader-dir", type=Path)
    cli.add_argument("--revision", help="Git revision when source attribution is confirmed")
    a = cli.parse_args()
    names = ("full", "hole") if a.comparison == "hole" else ("old", "new")
    revision = a.revision or ("2b526aa7aaceedf3f900d8879de88f41c0c8a29c" if a.comparison == "hole" else None)
    shared = runpy.run_path(str(Path(__file__).with_name("atw-optics.py")))
    shape = shared["PANEL"]
    exact = np.memmap(a.exact, dtype="<f4", mode="r", shape=(*shape, 3, 2))
    result = {"device": "MIX A081 Adreno 650, Turnip", "source_change": revision, "comparison": a.comparison, "variants": list(names),
              "embedded_renderer": shared["embedded_renderer"](a.binary, a.shader_dir or a.kit / ("warp" if (a.kit / "warp").is_dir() else "single-spv")),
              "focus_scissor_eye_local_xywh": [500, 490, 920, 830],
              "background_step": 4, "index_generator": "Unmodified FocusMesh::bounds and FocusMesh::background bodies from the pinned compositor change, run with private native mesh and a recording index buffer.",
              "indexes_per_eye": [{"clipped_indices": (a.kit / f"hole{i}.indices").stat().st_size // 4,
                                   "indices_sha256": shared["digest"](a.kit / f"hole{i}.indices")} for i in (0,1)],
              "validation": {}, "poses": {}}
    for name in ["reference"] + [f"{pose}-{kind}" for pose in ("unity", "yaw") for kind in names]:
        log = (a.readbacks / (name + ".log")).read_text()
        match = re.search(r"validation_errors=(\d+) validation_warnings=(\d+)", log)
        if "Turnip Adreno (TM) 650" not in log or not match:
            raise ValueError(name)
        result["validation"][name] = [int(match[1]), int(match[2])]
    with TemporaryDirectory(dir=a.kit) as tmp:
        rotated = np.memmap(Path(tmp) / "yaw", mode="w+", shape=exact.shape, dtype="<f4")
        shared["rotated_coordinates"](exact, rotated)
        for pose, coords in (("unity", exact), ("yaw", rotated)):
            panels = [np.memmap(a.readbacks / f"{pose}-{kind}.rgba", mode="r", dtype="u1", shape=(*shape, 4)) for kind in names]
            eyes = []
            for i in range(2):
                delta = np.abs(panels[0][i].astype(np.int16) - panels[1][i])
                measurements = [shared["measured_mtf"](coords[i], panel[i], i) for panel in panels]
                eyes.append({"max_abs_rgba_codes": delta.max((0, 1)).tolist(),
                             "different_pixels": int(np.count_nonzero(delta.max(axis=-1))),
                             "pixels_above_one_code": int(np.count_nonzero(delta.max(axis=-1) > 1)),
                             "pixels": int(delta.shape[0] * delta.shape[1]),
                             "mtf50_cycles_per_panel_pixel_reference": measurements[0],
                             "mtf50_cycles_per_panel_pixel_candidate": measurements[1]})
            result["poses"][pose] = {"yaw_degrees": 0 if pose == "unity" else .5, "eyes": eyes,
                                      "reference_panel_sha256": hashlib.sha256(panels[0]).hexdigest(),
                                      "candidate_panel_sha256": hashlib.sha256(panels[1]).hexdigest()}
    a.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
