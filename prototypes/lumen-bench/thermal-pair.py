#!/usr/bin/env python3
"""Check natural thermal plateaux from two 1 Hz TSV captures per workload.

Each capture starts with slot, monotonic_ns and two named probe columns (m°C).
Use the last two consecutive 30 s blocks. Supply matching workloads per pair.
For example: thermal-pair.py --scan desktop a.tsv b.tsv --boundary long-draw c.tsv d.tsv
The exit code reports thermal admission for the requested pairs. A long-draw
boundary has no zero-miss scan requirement.
"""
import argparse
from collections import deque
import csv
import json
from pathlib import Path
import sys


SECOND = 1_000_000_000
BLOCK = 30
LIMIT_MC = 1000


def read_blocks(path):
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t')
        header = next(rows, [])
        if (len(header) != 4 or header[:2] != ['slot', 'monotonic_ns']
                or len(set(header)) != 4 or not all(name.strip() for name in header)):
            raise ValueError('expected slot, monotonic_ns and two distinct named probes')
        probes = header[2:]
        tail = deque(maxlen=2 * BLOCK)
        previous_slot = previous_ts = None
        earliest = latest = None
        for number, row in enumerate(rows, 2):
            if len(row) != len(header):
                raise ValueError(f'missing or extra column on row {number}')
            try:
                slot, ts, first, second = map(int, row)
            except ValueError:
                raise ValueError(f'expected integer time, slot and both probe values on row {number}') from None
            if slot < 0 or ts < 0 or (previous_slot is not None
                                     and (slot != previous_slot + 1 or ts <= previous_ts)):
                raise ValueError(f'discontinuous sample on row {number}')
            # A 1 Hz sampler has one (possibly unknown) monotonic origin.
            # This verifies slot timestamps without requiring exactly zero jitter.
            limit = ts - slot * SECOND
            earliest = limit - SECOND if earliest is None else max(earliest, limit - SECOND)
            latest = limit if latest is None else min(latest, limit)
            if earliest >= latest:
                raise ValueError(f'timestamp outside its one-second slot on row {number}')
            tail.append((first, second))
            previous_slot, previous_ts = slot, ts
    if len(tail) != 2 * BLOCK:
        raise ValueError('two complete consecutive 30 s blocks are required')
    values = list(tail)
    return {name: [sum(row[i] for row in block) for block in (values[:BLOCK], values[BLOCK:])]
            for i, name in enumerate(probes)}


def compare(control, candidate):
    a, b = read_blocks(control), read_blocks(candidate)
    if a.keys() != b.keys():
        raise ValueError('the two arms use different probes')
    probes = {}
    passed = True
    for name, (a0, a1) in a.items():
        b0, b1 = b[name]
        drift_a, drift_b, delta = abs(a1 - a0), abs(b1 - b0), abs(a1 - b1)
        # Use m°C sums for the inclusive boundary. Convert only for display.
        passed &= max(drift_a, drift_b, delta) <= BLOCK * LIMIT_MC
        divisor = BLOCK * 1000
        probes[name] = dict(control_means_C=[a0 / divisor, a1 / divisor],
                            candidate_means_C=[b0 / divisor, b1 / divisor],
                            control_drift_C=drift_a / divisor, candidate_drift_C=drift_b / divisor,
                            paired_final_delta_C=delta / divisor)
    return dict(thermal_admitted=passed, probes=probes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--scan', nargs=3, action='append', metavar=('SCENARIO', 'CONTROL', 'CANDIDATE'))
    parser.add_argument('--boundary', nargs=3, action='append', metavar=('SCENARIO', 'CONTROL', 'CANDIDATE'))
    args = parser.parse_args(argv)
    if not (args.scan or args.boundary):
        parser.error('provide at least one --scan or --boundary pair')
    output = {}
    ok = True
    for name, pairs in [('short_submit_scan', args.scan), ('long_draw_boundary', args.boundary)]:
        output[name] = {}
        for scenario, control, candidate in pairs or []:
            if scenario in output[name]:
                parser.error(f'duplicate scenario in {name}')
            try:
                result = compare(Path(control), Path(candidate))
            except (OSError, ValueError) as error:
                result = dict(thermal_admitted=False,
                              error=error.strerror if isinstance(error, OSError) else str(error))
            output[name][scenario] = result
            ok &= result['thermal_admitted']
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
