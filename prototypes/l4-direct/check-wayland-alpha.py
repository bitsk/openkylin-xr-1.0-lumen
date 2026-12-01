"""Evaluate fixed central patches picked only on the independent opaque-blue reference."""
from pathlib import Path
import argparse, json, hashlib
import numpy as np
from PIL import Image
from scipy import ndimage


def main():
    p = argparse.ArgumentParser()
    p.add_argument("captures", type=Path)
    p.add_argument("result", type=Path)
    p.add_argument("--capture-format", choices=["srgb", "linear-unorm-blit"], required=True)
    args = p.parse_args()
    images = {
        f.stem: np.asarray(Image.open(f).convert("RGB"))
        for f in args.captures.glob("*.png")
    }
    if len(set(i.shape for i in images.values())) != 1 or next(
        iter(images.values())
    ).shape != (3664, 1920, 3):
        raise ValueError("expected a set of full-resolution 1920x3664 panels")
    half = 1832
    out = {}
    a = 128 / 255
    one = 1 - a
    for eye, y0 in [("left", 0), ("right", half)]:
        blue = images["opaque-blue"][y0 : y0 + half]
        mask = (blue[..., 2] > 252) & (blue[..., 1] < 3) & (blue[..., 0] < 3)
        groups, n = ndimage.label(mask)
        if not n:
            raise ValueError("missing opaque blue window in " + eye)
        largest = np.bincount(groups.ravel())
        largest[0] = 0
        idx = np.argmax(largest)
        yd, xd = ndimage.center_of_mass(groups == idx)
        y, x = int(round(yd)) + y0, int(round(xd))
        region = np.s_[y - 4 : y + 5, x - 4 : x + 5]
        flat = lambda n: images[n][region].astype(float)
        grey = np.median(flat("neutral-transfer-reference"), axis=(0, 1))
        # The mid-gray control independently measures the observer's transfer per eye.
        gray_reference = 128 if args.capture_format == "srgb" else 55
        if np.max(np.abs(grey - gray_reference)) > 1:
            raise ValueError(
                (eye, "capture transfer reference mismatch", grey.tolist(), x, y)
            )
        sky = flat("sky")
        if args.capture_format == "srgb":
            sky = sky / 255
            sky = 255 * np.where(sky <= 0.04045, sky / 12.92, ((sky + 0.055) / 1.055) ** 2.4)
        zw = np.zeros_like(sky)
        full = lambda r, g, b: zw + np.array([r, g, b])
        forecasts = {
            "opaque-blue": full(0, 0, 255),
            "red-over-blue": full(a * 255, 0, one * 255),
            "red-green-over-blue": full(a * 255, a * one * 255, one * one * 255),
            "single-translucent": full(a * 255, 0, 0) + sky * one,
            "red-green-over-sky": full(a * 255, a * one * 255, 0) + sky * one**2,
            "three-over-sky": full(a * 255, a * one * 255, a * one**2 * 255)
            + sky * one**3,
            "fourth-capped": full(a * 255, a * one * 255, a * one**2 * 255)
            + sky * one**3,
            "almost-opaque": full(254, 254, 0),
        }
        info = {}
        for name, model in forecasts.items():
            if args.capture_format == "srgb":
                linear = model / 255
                model = 255 * np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
            actual = flat(name)
            error = np.abs(actual - model)
            info[name] = {
                "expected_observer_rgb8": np.median(model, axis=(0, 1)).tolist(),
                "actual_observer_rgb8": np.median(actual, axis=(0, 1)).tolist(),
                "absolute_error_max": float(np.max(error)),
                "absolute_error_p99": float(np.percentile(error, 99)),
                "sample_pixels": actual.shape[0] * actual.shape[1],
                "within_one_storage_code": bool(np.all(error <= 1.0)),
            }
        out[eye] = {
            "center_panel_xy": [x, y],
            "independent_opaque_blue_area_pixels": int(largest[idx]),
            "reference_gray_code": grey.tolist(),
            "cases": info,
        }
    result = {
        "eyes": out,
        "scope": "Patches use a 9x9 center chosen solely from the connected foreground in the independent full-opacity blue-window capture. The declared observer format is checked per eye against an independent opaque mid-gray reference. Per-channel source-over and sky are calculated directly in linear light.",
        "observer_format": args.capture_format,
        "image_sha256": {
            n: hashlib.sha256((args.captures / (n + ".png")).read_bytes()).hexdigest()
            for n in sorted(images)
        },
    }
    result["all_eye_patches_within_one_storage_code"] = all(
        row["within_one_storage_code"]
        for eye in out.values()
        for row in eye["cases"].values()
    )
    args.result.write_text(json.dumps(result, indent=2) + "\n")
    if not result["all_eye_patches_within_one_storage_code"]:
        raise SystemExit(
            "Live color differences exceed one observer storage code; see measured patches"
        )


if __name__ == "__main__":
    main()
