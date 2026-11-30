#!/usr/bin/env python3
"""Capture 30 seconds from the native HMD driver; pair predictions with future measured orientations."""
import argparse
import bisect
import csv
import json
import math
from pathlib import Path
import subprocess


def quantiles(values):
    values = sorted(values)
    return {key: values[math.ceil(p * len(values)) - 1]
            for key, p in (("p50", .5), ("p95", .95), ("p99", .99), ("max", 1))}


def orientation(row, prefix):
    quat = [float(row[prefix + axis]) for axis in "xyzw"]
    norm = math.hypot(*quat)
    return [value / norm for value in quat]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def slerp(a, b, t):
    cosine = dot(a, b)
    if cosine < 0:
        b, cosine = [-v for v in b], -cosine
    if cosine >= 1 - 1e-10:
        q = [x + t * (y - x) for x, y in zip(a, b)]
        return [v / math.hypot(*q) for v in q]
    angle = math.acos(cosine)
    return [(math.sin((1-t)*angle)*x + math.sin(t*angle)*y) / math.sin(angle)
            for x, y in zip(a, b)]


def angle_deg(a, b):
    return math.degrees(2 * math.acos(min(1, abs(dot(a, b)))))


def summarize(source, residuals):
    with source.open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("no paired head queries")
    anchors = []
    measured = []
    previous_query = -1
    period = int(rows[0]["target_ns"]) - int(rows[0]["query_ns"])
    for row in rows:
        sample, query, target = (int(row[k]) for k in ("sample_ns", "query_ns", "target_ns"))
        if query <= previous_query or target - query != period or sample > query or (anchors and sample < anchors[-1]):
            raise ValueError("inconsistent monotonic timestamps or display interval")
        previous_query = query
        if not anchors or sample != anchors[-1]:
            anchors.append(sample)
            measured.append(row)
    ages, speeds, errors, held = [], [], [], []
    with residuals.open("x") as stream:
        writer = csv.writer(stream)
        writer.writerow(("query_ns", "target_ns", "sample_age_ms", "angular_speed_deg_s",
                         "predicted_residual_deg", "held_residual_deg"))
        for row in rows:
            target = int(row["target_ns"])
            j = bisect.bisect_left(anchors, target)
            if j == 0 or j == len(anchors) or anchors[j] - anchors[j-1] > 2 * period:
                continue
            a, b = measured[j-1], measured[j]
            # XRT orientation VALID | TRACKED; angular velocity must also be valid for speed.
            if int(row["body_flags"]) & 25 != 25 or int(row["head_flags"]) & 17 != 17:
                continue
            if any(int(r["body_flags"]) & 17 != 17 for r in (a, b)):
                continue
            t = (target - anchors[j-1]) / (anchors[j] - anchors[j-1])
            reference = slerp(orientation(a, "bq"), orientation(b, "bq"), t)
            age = (int(row["query_ns"]) - int(row["sample_ns"])) / 1e6
            speed = math.degrees(math.hypot(*(float(row["w"+axis]) for axis in "xyz")))
            error = angle_deg(orientation(row, "hq"), reference)
            baseline = angle_deg(orientation(row, "bq"), reference)
            ages.append(age)
            speeds.append(speed)
            errors.append(error)
            held.append(baseline)
            writer.writerow((row["query_ns"], target, age, speed, error, baseline))
    if not errors:
        raise ValueError("no valid tracked predictions bracketed by future measured samples")
    return {"display_period_ns": period, "queries": len(rows), "paired_future_samples": len(errors),
            "age_ms": quantiles(ages), "speed_deg_s": quantiles(speeds),
            "predicted_residual_deg": quantiles(errors), "held_residual_deg": quantiles(held),
            "reference": "Interpolated future OEM samples from the same sensor, in tracking-world axes."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observer", type=Path)
    parser.add_argument("display_period_ns", type=int, help="selected direct-display mode period from the active runtime")
    parser.add_argument("output", type=Path, help="new directory for private raw data")
    args = parser.parse_args()
    args.output.mkdir(mode=0o700, parents=True)
    source = args.output / "queries.csv"
    with source.open("x") as raw, (args.output / "observer.log").open("x") as log:
        subprocess.run([args.observer.resolve(), str(args.display_period_ns)], stdout=raw, stderr=log, check=True)
    result = summarize(source, args.output / "residuals.csv")
    report = json.dumps(result, indent=2)
    (args.output / "summary.json").write_text(report + "\n")
    print(report)
