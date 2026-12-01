#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare phase 2 camera projection per fragment with phase 3 per vertex."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

PUBLIC_FIXTURE = {
    "name": "ORB-SLAM3 TUM-VI_far stereo KannalaBrandt8",
    "url": "https://github.com/UZ-SLAMLab/ORB_SLAM3/blob/4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4/Examples/Stereo-Inertial/TUM-VI_far.yaml",
    "sha256": "23d9290f7c9dcf212980cd8ce425f429beff19a1189031be6407a740161499d1",
}


def tum_vi_calibration(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PUBLIC_FIXTURE["sha256"]:
        raise ValueError("public fixture SHA256 differs from the pinned source")
    source = data.decode()
    if 'Camera.type: "KannalaBrandt8"' not in source:
        raise ValueError("expected public stereo Kannala–Brandt calibration")

    def fields(prefix, names):
        return [float(re.search(rf"^{re.escape(prefix + name)}:\s*([^\s#]+)", source, re.M)[1])
                for name in names]

    transform = re.search(r"Stereo.T_c1_c2:.*?data:\s*\[(.*?)\]", source, re.S)[1]
    right_to_left = np.fromstring(transform, sep=",").reshape(4, 4)[:3, :3]
    neutral = np.diag([1., -1., -1.])
    size = fields("Camera.", ["width", "height"])
    return [(fields(f"Camera{i + 1}.", ["fx", "fy", "cx", "cy"]),
             fields(f"Camera{i + 1}.", ["k1", "k2", "k3", "k4"]),
             [neutral, right_to_left.T @ neutral][i], size)
            for i in range(2)]


def qsp1_calibration(path):
    source = json.loads(path.read_text())
    if source["schema"] != "org.openkylin.xr.passthrough" or source["version"] != 2:
        raise ValueError("expected QSP1 direct calibration schema v2")
    size = source["source_size"]
    return [(eye["intrinsics"], eye["distortion"], eye["camera_from_view"], size)
            for eye in source["eyes"]]


def projection(uv, basis, intrinsics, k):
    # WORLD view ray uses the same A081 tangent frustum as comp_renderer.c.
    fov = np.array([.0609, .068]) / .0578449
    rays = np.concatenate(((uv * [2., -2.] + [-1., 1.]) * fov,
                           np.full((*uv.shape[:-1], 1), -1.)), axis=-1)
    c = rays @ basis.T
    radius = np.hypot(c[..., 0], c[..., 1])
    theta = np.arctan2(radius, c[..., 2])
    t2 = theta**2
    radial = theta * (1 + t2 * (k[0] + t2 * (k[1] + t2 * (k[2] + t2 * k[3]))))
    amount = np.divide(radial, radius, out=np.zeros_like(radial), where=radius != 0)
    pixel = np.asarray(intrinsics[2:]) + c[..., :2] * amount[..., None] * intrinsics[:2]
    front = c[..., 2] - .0001 * np.sqrt(radius**2 + c[..., 2]**2)
    return np.concatenate((pixel, front[..., None]), axis=-1)


def clip_lens(uv):
    return ((uv >= 0.) & (uv <= 1.)).all(axis=-1)


def clip_camera(proj, size, scale):
    scaled = proj[..., :2] * scale
    return (proj[..., 2] > 0.) & ((scaled >= .5) & (scaled < size - .5)).all(axis=-1)


def interpolate(corners, fx, fy):
    tl, bl, tr, br = corners
    f, g = fx[..., None, None], fy[..., None, None]
    return np.where(f + g <= 1, tl * (1 - f - g) + tr * f + bl * g,
                    br * (f + g - 1) + tr * (1 - g) + bl * (1 - f))


def metric(errors, factor):
    result = []
    for i, name in enumerate("RGB"):
        column = errors[..., i]
        valid = column[np.isfinite(column)]
        result.append(dict(channel=name, pixels=int(valid.size),
                           rms_px=float(np.sqrt(np.mean(valid**2, dtype=float)) * factor),
                           p99_px=float(np.percentile(valid, 99) * factor),
                           max_px=float(valid.max() * factor)))
    return result


def measure(vertices, indices, exact, eyes, angles, scaled_size):
    width, height = 1920, 1832
    cells = math.isqrt(vertices.shape[0] // 2) - 1
    points_per_row = 2 * (cells + 1) + 2
    assert (cells + 1)**2 * 2 == len(vertices)
    assert cells * points_per_row * 2 == len(indices)
    strip = indices.reshape(2, cells, points_per_row)
    sx = (np.arange(width)[None, :] + .5) / width
    rows = []
    for yaw in angles:
        a = np.radians(yaw)
        s, c = np.sin(a), np.cos(a)
        rotation = np.array([[c, 0., s], [0., 1., 0.], [-s, 0., c]])
        for eye, (intrinsics, k, basis, native_size) in enumerate(eyes):
            basis = np.asarray(basis) @ rotation
            native_size = np.asarray(native_size)
            sizes = [native_size]
            if scaled_size:
                sizes.append(np.asarray(scaled_size))
            scales = [size / native_size for size in sizes]
            axis = vertices[strip[eye, 0, 1:2 * (cells + 1):2], 0].astype(float) * .5 + .5
            vertex_uv = vertices[:, 2:].reshape(-1, 3, 2)
            vertex_projection = projection(vertex_uv, basis, intrinsics, k)
            migration_errors = [np.full((height, width, 3), np.nan, np.float32) for _ in sizes]
            end_to_end = [np.full_like(error, np.nan) for error in migration_errors]
            counts = [np.zeros((5, 3), dtype=int) for _ in sizes]
            edge_error = [np.zeros(3) for _ in sizes]
            for y in range(0, height, 32):
                sy = (np.arange(y, min(y + 32, height))[:, None] + .5) / height
                # Physical panel → rotated upright eye coordinates, identical to
                # a081_optics_accuracy.py and a081_optics_samples.cpp.
                u, v = sy, 1 - sx
                gx = np.searchsorted(axis, u, side="right") - 1
                gy = np.searchsorted(axis, v, side="right") - 1
                col = 1 + 2 * gx
                corners = [strip[eye, gy, col + i] for i in range(4)]
                tl, bl, tr, _ = [vertices[idx] for idx in corners]
                fx = (2 * u - 1 - tl[..., 0]) / (tr[..., 0] - tl[..., 0])
                fy = (2 * v - 1 - tl[..., 1]) / (bl[..., 1] - tl[..., 1])
                mesh_uv = interpolate([vertex_uv[idx] for idx in corners], fx, fy)
                end = slice(y, y + sy.size)
                interpolated = interpolate([vertex_projection[idx] for idx in corners], fx, fy)
                analytic = projection(mesh_uv, basis, intrinsics, k)
                polynomial = projection(exact[eye, end], basis, intrinsics, k)
                lens = clip_lens(mesh_uv)
                true_lens = clip_lens(exact[eye, end])
                delta = interpolated[..., :2] - analytic[..., :2]
                migration = np.hypot(delta[..., 0], delta[..., 1])
                full_delta = interpolated[..., :2] - polynomial[..., :2]
                complete = np.hypot(full_delta[..., 0], full_delta[..., 1])
                for j, (size, scale) in enumerate(zip(sizes, scales)):
                    prior = lens & clip_camera(analytic, size, scale)
                    current = lens & clip_camera(interpolated, size, scale)
                    exact_mask = true_lens & clip_camera(polynomial, size, scale)
                    counts[j] += np.array([
                        prior.sum(axis=(0, 1)),
                        current.sum(axis=(0, 1)),
                        (prior & ~current).sum(axis=(0, 1)),
                        (current & ~prior).sum(axis=(0, 1)),
                        (current ^ exact_mask).sum(axis=(0, 1)),
                    ])
                    # Test whether rejected/accepted rays differ solely near the
                    # camera's half-texel boundary or at the z-forward horizon.
                    pixel = analytic[..., :2] * scale
                    margin = np.minimum(np.abs(pixel - .5), np.abs(pixel - (size - .5))).min(axis=-1)
                    changed = (prior ^ current) & (analytic[..., 2] > 0) & (interpolated[..., 2] > 0)
                    edge_error[j] = np.maximum(edge_error[j], np.where(changed, margin, 0.).max(axis=(0, 1)))
                    migration_errors[j][end] = np.where(prior & current, migration, np.nan)
                    end_to_end[j][end] = np.where(exact_mask & current, complete, np.nan)
            for j, (size, scale, count, edge) in enumerate(zip(sizes, scales, counts, edge_error)):
                if scale[0] != scale[1]:
                    raise ValueError("scaled public fixture must preserve the aspect ratio")
                rows.append(dict(yaw_degrees=yaw, eye=eye, sensor_size=size.astype(int).tolist(),
                                 panel_pixels=width * height, compared_on_common_visible_pixels=True,
                                 camera_model_migration=metric(migration_errors[j], scale[0]),
                                 mesh_and_camera_vs_optical_polynomial=metric(end_to_end[j], scale[0]),
                                 coverage=dict(previous=count[0].tolist(), candidate=count[1].tolist(),
                                               black_added=count[2].tolist(), black_removed=count[3].tolist(),
                                               candidate_vs_polynomial_xor=count[4].tolist(),
                                               max_changed_distance_to_camera_edge_px=edge.tolist())))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh", type=Path, help="a081-optics-samples output prefix")
    parser.add_argument("calibration", type=Path, help="public TUM-VI_far YAML or local QSP1 JSON")
    parser.add_argument("--yaw", type=float, nargs="+", default=[0., -15., 15., -30., 30.])
    parser.add_argument("--public-extent", type=int, default=1728)
    args = parser.parse_args()
    private = args.calibration.suffix == ".json"
    eyes = (qsp1_calibration if private else tum_vi_calibration)(args.calibration)
    scaled = None if private else [args.public_extent, args.public_extent]
    vertices = np.memmap(str(args.mesh) + ".vertices", dtype="<f4", mode="r").reshape(-1, 8)
    indices = np.memmap(str(args.mesh) + ".indices", dtype="<i4", mode="r")
    exact = np.memmap(str(args.mesh) + ".exact", dtype="<f4", mode="r").reshape(2, 1832, 1920, 3, 2)
    result = dict(
        public_calibration_fixture=None if private else PUBLIC_FIXTURE,
        case=("local_QSP1_config" if private else "public_TUM_VI_Kannala_Brandt8_fixture"),
        mesh="MIX physical stereo 164×164-cell RGB panel distortion",
        sample_points_per_eye=1920 * 1832,
        eye_pose="identical capture/display pose at 0 degrees plus display relative-yaw sweep",
        shader_comparison={
            "phase2": "camera_channel interpolates world rays then evaluates camera projection",
            "phase3": "camera_projection evaluates at vertices then interpolates camera pixels and front test",
        },
        private_calibration_values_exported=False,
        gate_context="0.5 source-pixel budget used by existing static optical mesh tests",
        measurements=measure(vertices, indices, exact, eyes, args.yaw, scaled),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
