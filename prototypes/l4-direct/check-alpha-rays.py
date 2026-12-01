#!/usr/bin/env python3
"""Compare rendered RGB channels and sampled descriptor order with an independent ray/depth reference."""
import argparse
from pathlib import Path
import gzip
import hashlib
import json
import numpy as np

W, H = 1920, 1832
WIDTH = 2 * (0.0609 / 0.0578449)
HEIGHT = 2 * (0.068 / 0.0578449)


def images(path, dtype):
    return np.frombuffer(gzip.decompress(path.read_bytes()), dtype=dtype)


def rays(mesh):
    verts = np.fromfile(str(mesh) + ".vertices", dtype="<f4").reshape(-1, 8).astype(float)
    ids = np.fromfile(str(mesh) + ".indices", dtype="<u4").reshape(2, 164, 332)
    y, x = np.mgrid[2:H:4, 2:W:4]
    x, y = x.ravel(), y.ravel()
    for eye, indices in enumerate(ids):
        grid = verts[indices[0, 1:331:2], 0]

        def at(px, py):
            panel_u = 2 * (py + 0.5) / H - 1
            panel_v = 1 - 2 * (px + 0.5) / W
            col = grid.searchsorted(panel_u, side="right") - 1
            row = grid.searchsorted(panel_v, side="right") - 1
            tl, bl, tr, br = [verts[indices[row, 1 + 2 * col + i]] for i in range(4)]
            a = (panel_u - tl[:, 0]) / (tr[:, 0] - tl[:, 0])
            b = (panel_v - tl[:, 1]) / (bl[:, 1] - tl[:, 1])
            a, b = a[:, None], b[:, None]
            uv = np.where(
                a + b <= 1,
                tl * (1 - a - b) + tr * a + bl * b,
                br * (a + b - 1) + tr * (1 - b) + bl * (1 - a),
            )[:, 2:].reshape(-1, 3, 2)
            return uv

        yield eye, x, y, at(x, y), at(x + 1, y), at(x, y + 1)


def decode(v):
    s = v / 255
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def encode(linear):
    return np.rint(
        np.clip(
            np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055), 0, 1
        )
        * 255
    )


def oracle(config, texture, eye, uv, channel, neighbors=None):
    n = len(uv)
    origin_x = [-0.0317, 0.0317][eye]
    direction_x = (uv[:, 0] - 0.5) * WIDTH
    direction_y = (0.5 - uv[:, 1]) * HEIGHT
    active = (uv.min(axis=1) >= 0) & (uv.max(axis=1) <= 1)
    # Keep colour/order error checks clear of single-pixel analytic edge AA and
    # bilinear colour transitions. The full unfiltered count images remain archived.
    reliable = np.minimum(abs(uv), abs(1 - uv)).min(axis=1) > 0.0005
    shapes = config["shapes"]
    ts = []
    px = []
    hits = []
    coverage = []
    for shape in shapes:
        (cx, cy, cz, _), (cos_y, _, neg_sin, width), (_, __, ___, height), *_ = shape
        sin_y = -neg_sin
        t = -((origin_x - cx) * sin_y - cz * cos_y) / (sin_y * direction_x - cos_y)
        across = (origin_x + t * direction_x - cx) * cos_y + (cz + t) * sin_y
        u = across / width + 0.5
        v = 0.5 - (t * direction_y - cy) / height
        edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
        valid = (edge >= 0) & (t > 0) & active
        if neighbors is None:
            reliable &= abs(edge) > 0.002
            coverage.append(None)
        else:
            # Independently integrate the production linear edge coverage using the local
            # analytic plane Jacobian and the actual neighbouring calibrated rays.
            footprint = np.zeros(n)
            for neighbor in neighbors:
                sx = (neighbor[:, 0] - uv[:, 0]) * WIDTH
                sy = -(neighbor[:, 1] - uv[:, 1]) * HEIGHT
                dt = -t * sin_y * sx / (sin_y * direction_x - cos_y)
                du = (cos_y * (t * sx + direction_x * dt) + dt * sin_y) / width
                dv = -(t * sy + direction_y * dt) / height
                footprint = np.maximum(footprint, np.hypot(du, dv))
            normalized = edge / footprint
            reliable &= (np.abs(normalized) > 0.03) & (np.abs(normalized - 0.495) > 0.03)
            coverage.append(np.clip(0.5 + normalized, 0.0, 1.0))
        ts.append(np.where(valid, t, np.inf))
        hits.append(valid)
        px.append(u)
    depth = np.argsort(np.stack(ts), axis=0, kind="stable")
    colour = np.zeros(n)
    alpha = np.zeros(n)
    reads = np.zeros(n, np.uint32)
    sequence = np.zeros(n, np.uint32)
    stopped = ~active
    for level in depth:
        # All geometry intersections are computed afresh. Ties resolve to source shape order.
        for index, shape in enumerate(shapes):
            take = (level == index) & hits[index] & ~stopped
            if not take.any():
                continue
            slot = int(shape[4][0])
            opacity = shape[5][3]
            if index == config.get("transparent_source_shape"):
                if texture[slot, :, :, 3].any():
                    raise ValueError("fixture transparent mask contradicts source bytes")
                continue
            if slot >= 0:
                u = px[index][take]
                x = np.clip((64 * u).astype(int), 0, 63)
                color = texture[slot, 32, x]
                if config["patterned"]:
                    reliable[take] &= np.abs((64 * u / 4 + 0.5) % 1 - 0.5) > 0.20
                a = color[:, 3].astype(float) / 255
                if int(shape[4][1]) & 4:
                    straight = np.divide(color[:, channel], a, out=np.zeros_like(a), where=a > 0)
                    s = decode(np.minimum(255, straight)) * a
                else:
                    s = decode(color[:, channel].astype(float))
                s *= shape[5][channel] * opacity
                op = (
                    np.ones(len(color)) * opacity
                    if int(shape[4][1]) & 2
                    else color[:, 3].astype(float) / 255 * opacity
                )
                sequence[take] |= np.uint32(slot) << (2 * reads[take])
                reads[take] += 1
            else:
                op = 0.2 * opacity
                s = [0.3, 0.5, 0.7][channel] * shape[5][channel] * op
            if coverage[index] is not None:
                amount = coverage[index][take]
                s *= amount
                op *= amount
            remain = 1 - alpha[take]
            colour[take] += remain * s
            alpha[take] += remain * op
            stopped[take] = (alpha[take] >= 0.995) | (reads[take] >= 3)
    pano = (alpha < 0.995) & active & bool(config["pano"])
    colour[pano] += (1 - alpha[pano]) * decode(float(texture[4, 32, 32, channel]))
    return encode(colour), sequence | (reads << 6) | (pano.astype(np.uint32) << 9), reliable


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixture", type=Path)
    ap.add_argument("mesh", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    cases = json.loads((args.fixture / "manifest.json").read_text())
    ocular = list(rays(args.mesh))
    captured = images(args.results / "ray-inputs.f32.gz", "<f4")[: 2 * 458 * 416 * 18].reshape(
        2, -1, 3, 6
    )
    scale = np.array([WIDTH, -HEIGHT])
    report = {}
    invalid = []
    for name, config in cases.items():
        run = args.results / name
        actual = images(run / "production.rgba.gz", np.uint8)
        sidecar = images(run / "count.rgba.gz", np.uint8)
        same = np.array_equal(actual, sidecar)
        unfiltered = images(run / "counts.u32.gz", "<u4").reshape(2, H, W)
        logs = {
            mode: (run / (mode + ".log")).read_text().splitlines() for mode in ("production", "count")
        }
        if not same:
            invalid.append(f"{name}: instrumented colour output differs")
        texture = np.fromfile(args.fixture / name / "textures.rgba", np.uint8).reshape(5, 64, 64, 4)
        panel = actual.reshape(2, H, W, 4)
        result = {
            "matching_full_images": bool(same),
            "production_rgba_sha256": digest(actual),
            "sample_word_sha256": digest(unfiltered),
            "eyes": [],
            "validation": logs,
        }
        for eye, x, y, uv, right, below in ocular:
            words = unfiltered[eye]
            pixels = panel[eye, y, x]
            selected = words[y, x]
            overflow = (words & 0x80000000) != 0
            if overflow.any():
                invalid.append(f"{name}: sampled above the cap")
            codes = [(words >> (channel * 10)) & 1023 for channel in range(3)]
            counts = [(code >> 6) & 7 for code in codes]
            channels = []
            each_reliable = []
            expected_codes = []
            for c in range(3):
                expected, code, reliable = oracle(
                    config,
                    texture,
                    eye,
                    uv[:, c],
                    c,
                    (right[:, c], below[:, c]) if name == "chromatic-edge" else None,
                )
                got = (selected >> (c * 10)) & 1023
                numerical_edge = None
                if name == "chromatic-edge":
                    crop = (x >= 128) & (x < 1792)
                    ideal_eligible = reliable & crop
                    numerical_edge = {
                        "continuous_mesh_colour_errors_over_one": int(
                            np.count_nonzero(ideal_eligible & (abs(pixels[:, c] - expected) > 1))
                        ),
                        "continuous_mesh_sample_order_differences": int(
                            np.count_nonzero(ideal_eligible & (code != got))
                        ),
                        "continuous_mesh_max_colour_error": int(
                            np.max(abs(pixels[:, c] - expected)[ideal_eligible])
                        ),
                    }
                    # Independently captured fragment inputs contain no component identity, surface
                    # hit, opacity, or sample counter. The CPU still solves every intersection.
                    record = captured[eye, :, c].astype(float)
                    actual_uv = 0.5 + record[:, :2] / scale
                    real_right = actual_uv + record[:, 2:4] / scale
                    real_below = actual_uv + record[:, 4:6] / scale
                    expected[crop], code[crop], reliable[crop] = oracle(
                        config, texture, eye, actual_uv, c, (real_right, real_below)
                    )
                    reliable[~crop] = False

                err = np.abs(pixels[:, c].astype(float) - expected)
                color_wrong = np.count_nonzero(reliable & (err > 1))
                read_wrong = np.count_nonzero(reliable & (code != got))
                expected_codes.append(code)
                each_reliable.append(reliable)
                if color_wrong or read_wrong:
                    invalid.append(
                        f"{name} eye {eye} channel {c}: {color_wrong} colour, {read_wrong} source-order mismatches"
                    )
                channels.append(
                    {
                        "reference_pixels": int(reliable.sum()),
                        **(
                            {"ideal_raster_edge_diagnostic": numerical_edge} if numerical_edge else {}
                        ),
                        "colour_errors_over_one_srgb_code": int(color_wrong),
                        "max_colour_error": int(err[reliable].max()),
                        "wrong_sample_counts_or_order": int(read_wrong),
                        "window_fetch_histogram": np.bincount(
                            counts[c].ravel().astype(int), minlength=4
                        ).tolist(),
                        "panorama_fetch_pixels": int((codes[c] >> 9).sum()),
                    }
                )
            grouped = np.stack(codes)
            mixed = np.any(grouped != grouped[1], axis=0)
            # Record physical panel coordinates where colour channels select different sources.
            stable = np.logical_and.reduce(each_reliable)
            sample_idx = np.flatnonzero(mixed[y, x] & stable)
            examples = []
            if len(sample_idx):
                for i in sample_idx[
                    np.linspace(0, len(sample_idx) - 1, min(5, len(sample_idx))).astype(int)
                ]:
                    examples.append(
                        {
                            "xy": [int(x[i]), int(y[i])],
                            "actual_sequences": [int(code[y[i], x[i]]) for code in codes],
                            "oracle_sequences": [int(code[i]) for code in expected_codes],
                            "rgba": pixels[i].tolist(),
                        }
                    )
            sorted_codes = np.sort(np.stack(codes), axis=0)
            triple = np.all(sorted_codes == np.array([64, 65, 512])[:, None, None], axis=0)
            specific = (
                np.all(
                    np.sort(np.stack(expected_codes), axis=0) == np.array([64, 65, 512])[:, None],
                    axis=0,
                )
                & stable
            )
            witnesses = np.flatnonzero(specific)
            if name == "chromatic-edge" and not len(witnesses):
                invalid.append(f"{name} eye {eye}: no independent three-source witness")
            three = [
                {
                    "xy": [int(x[i]), int(y[i])],
                    "actual": [int(code[y[i], x[i]]) for code in codes],
                    "reference": [int(code[i]) for code in expected_codes],
                    "rgba": pixels[i].tolist(),
                }
                for i in witnesses[:3]
            ]
            center = panel[eye, H // 2, W // 2].tolist()
            if name in ("wayland-wire", "native-linear") and center != [188, 0, 187, 255]:
                invalid.append(f"{name} eye {eye}: wrong red-over-blue centre")
            result["eyes"].append(
                {
                    "eye": eye,
                    "all_channels_opaque_output": bool(np.all(panel[eye, :, :, 3] == 255)),
                    "rgba_sha256": digest(panel[eye]),
                    "channel_different_source_pixels": int(mixed.sum()),
                    "three_distinct_window0_window1_sky_pixels": int(triple.sum()),
                    "three_source_oracle_pixels": len(witnesses),
                    "three_source_oracle_examples": three,
                    "center_rgba": center,
                    "stable_reference_mixed_pixels": len(sample_idx),
                    "examples": examples,
                    "channels": channels,
                }
            )
        report[name] = result
    args.output.write_text(
        json.dumps(
            {
                "schema": "lumen.rgb-alpha-readback.v1",
                "grid_stride_px": 4,
                "cases": report,
                "failures": invalid,
            },
            indent=2,
        )
        + "\n"
    )
    for message in invalid:
        print(message)
    if invalid:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
