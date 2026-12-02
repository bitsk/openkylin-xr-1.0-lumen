#!/usr/bin/env python3
"""Losslessly pack repeated command signatures within a pass, or expand a packed GPU draw CSV."""
import argparse
import csv
import gzip
import sys
from itertools import groupby


def period(keys):
    """Smallest repeating signature sequence that covers this complete render pass."""
    prefix = [0] * len(keys)
    for i in range(1, len(keys)):
        n = prefix[i - 1]
        while n and keys[n] != keys[i]:
            n = prefix[n - 1]
        prefix[i] = n + (keys[n] == keys[i])
    step = len(keys) - prefix[-1]
    return step if len(keys) % step == 0 else len(keys)


def compact(rows):
    for _, group in groupby(rows, lambda r: (r["frame"], r["pass_serial"])):
        group = list(group)
        fields = [k for k in group[0] if k not in {"gpu_ordinal", "gpu_draw_ns"}]
        step = period([tuple(row[k] for k in fields) for row in group])
        for ordinal in range(step):
            ns = []
            for i in range(ordinal, len(group), step):
                if int(group[i]["gpu_ordinal"]) != i:
                    raise ValueError("non-contiguous GPU draw intervals")
                ns.append(str(group[i]["gpu_draw_ns"]))
            yield dict(group[ordinal], gpu_draw_ns="|".join(ns), gpu_ordinal_stride=step)


def expand(rows):
    for _, group in groupby(rows, lambda r: (r["frame"], r["pass_serial"])):
        expanded = []
        for r in group:
            step = int(r.pop("gpu_ordinal_stride"))
            for k, ns in enumerate(r["gpu_draw_ns"].split("|")):
                expanded.append(dict(r, gpu_ordinal=int(r["gpu_ordinal"]) + k * step, gpu_draw_ns=int(ns)))
        expanded.sort(key=lambda r: r["gpu_ordinal"])
        for i, row in enumerate(expanded):
            if row["gpu_ordinal"] != i:
                raise ValueError("invalid GPU draw ordinal encoding")
            yield row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packed")
    p.add_argument("--frame", type=int, help="expand a single Direct frame")
    args = p.parse_args()
    with gzip.open(args.packed, "rt") as src:
        reader = csv.DictReader(src)
        out = csv.DictWriter(
            sys.stdout,
            fieldnames=[key for key in reader.fieldnames if key != "gpu_ordinal_stride"],
            lineterminator="\n",
        )
        out.writeheader()
        out.writerows(
            row for row in expand(reader) if args.frame is None or row["frame"] == str(args.frame)
        )


if __name__ == "__main__":
    main()
