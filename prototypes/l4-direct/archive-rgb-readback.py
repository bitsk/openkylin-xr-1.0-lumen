#!/usr/bin/env python3
"""Archive exact stereo colour and descriptor-order words as lossless per-eye PNGs."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
from PIL import Image


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("report", type=Path)
    args.add_argument("alpha_results", type=Path)
    args.add_argument("mtf_results", type=Path)
    args.add_argument("output", type=Path)
    a = args.parse_args()
    report = json.loads(a.report.read_text())
    if report["failures"]:
        raise ValueError("cannot archive as qualified when pixel checks failed")
    w, h = 1920, 1832
    size = w * h * 4

    def entry(tar, name, data):
        info = tarfile.TarInfo(name)
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))

    with a.output.open("xb") as output, gzip.GzipFile(
        filename="", fileobj=output, mode="wb", mtime=0
    ) as compressed, tarfile.open(fileobj=compressed, mode="w|") as tar:

        def eyes(name, path, expected):
            with gzip.open(path, "rb") as src:
                for eye in range(2):
                    raw = src.read(size)
                    if len(raw) != size:
                        raise EOFError(path)
                    if expected and hashlib.sha256(raw).hexdigest() != expected[eye]:
                        raise ValueError("wrong eye pixel digest for " + name)
                    image = Image.frombytes("RGBA", (w, h), raw)
                    png = io.BytesIO()
                    image.save(png, format="PNG", compress_level=7)
                    entry(tar, name + ("/left.png" if eye == 0 else "/right.png"), png.getvalue())
                if src.read(1):
                    raise ValueError("trailing panel bytes")

        for name, result in report["cases"].items():
            eyes(
                name + "/rgba",
                a.alpha_results / name / "production.rgba.gz",
                [e["rgba_sha256"] for e in result["eyes"]],
            )
            eyes(name + "/sample-words", a.alpha_results / name / "counts.u32.gz", None)
        for name in ("l3", "generic", "plane"):
            eyes("chart/" + name, a.mtf_results / (name + ".rgba.gz"), None)
        entry(tar, "alpha-oracle.json", a.report.read_bytes())
        for name in ("l3", "generic", "plane"):
            entry(
                tar,
                "chart/" + name + "/metrics.json",
                (a.mtf_results / (name + ".metrics.json")).read_bytes(),
            )
    print(hashlib.sha256(a.output.read_bytes()).hexdigest(), a.output.name)


if __name__ == "__main__":
    main()
