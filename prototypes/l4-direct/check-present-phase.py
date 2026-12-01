#!/usr/bin/env python3
"""Join a single display edge to each Khronos present ID completion bracket."""
import argparse
import bisect
import gzip
import json
from pathlib import Path


def percentiles_ns(values):
    ordered = sorted(values)
    result = []
    for percentile in (0.5, 0.95, 0.99):
        index = (len(ordered) - 1) * percentile
        lo = int(index)
        frac = index - lo
        hi = min(lo + 1, len(ordered) - 1)
        result.append(round((ordered[lo] + frac * (ordered[hi] - ordered[lo])) / 1e6, 4))
    return result


def join(path):
    with gzip.open(path, 'rt') as stream:
        sample = json.load(stream)
    edges = sample['crtc_ns']
    mode = sample['mode']
    period = 1_000_000 * mode['htotal'] * mode['vtotal'] / mode['clock_khz']
    phases = {k: [] for k in ('latch_to_crtc', 'gpu_complete_to_crtc', 'submit_to_gpu_complete',
                               'latch_to_submit', 'predicted_minus_crtc')}
    for values in sample['frames']:
        frame = dict(zip(sample['frame_columns'], values, strict=True))
        if (frame['pose_flags'] & 17) != 17:
            continue
        lower, upper = frame['lower_ns'], frame['upper_ns']
        if upper - lower >= period:
            continue
        first = bisect.bisect_left(edges, lower)
        after = bisect.bisect_right(edges, upper)
        if after - first != 1:
            continue
        edge = edges[first]
        phases['latch_to_crtc'].append(edge - frame['latch_ns'])
        phases['gpu_complete_to_crtc'].append(edge - frame['complete_ns'])
        phases['submit_to_gpu_complete'].append(frame['complete_ns'] - frame['submit_ns'])
        phases['latch_to_submit'].append(frame['submit_ns'] - frame['latch_ns'])
        phases['predicted_minus_crtc'].append(frame['predicted_ns'] - edge)
    n = len(phases['latch_to_crtc'])
    if not n:
        raise ValueError('no tracked frame has exactly one kernel edge in a sub-period present bracket')
    return {'run': sample['run'], 'unique_same_id_joins': n, 'percentiles': ['p50', 'p95', 'p99'],
            'ms': {name: percentiles_ns(values) for name, values in phases.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, nargs='+')
    for archive in parser.parse_args().archive:
        print(json.dumps(join(archive)))
