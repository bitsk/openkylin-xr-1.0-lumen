#!/usr/bin/env python3
"""Collect live Gamescope identity and PID 1's independent main-process wait status."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def append(path, record):
    with path.open("a") as handle:
        print(json.dumps(record), file=handle)


def unit_value(unit, key):
    return subprocess.check_output(
        ["systemctl", "show", unit, "--property", key, "--value"], text=True
    ).strip()


def sample(unit, expected, destination):
    invocation = unit_value(unit, "InvocationID")
    pid = int(unit_value(unit, "MainPID"))
    proc = Path("/proc", str(pid))
    with (proc / "exe").open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"live main executable SHA256 {digest} differs from {expected}")
    fds = len(list((proc / "fd").iterdir()))
    if (invocation, pid) != (unit_value(unit, "InvocationID"), int(unit_value(unit, "MainPID"))):
        raise RuntimeError("main process changed while collecting identity")
    append(destination, dict(invocation=invocation, pid=pid, sha256=digest,
                             sampled_fds=fds, mono_ns=time.monotonic_ns()))


def record(destination):
    append(destination, dict(invocation=os.environ["INVOCATION_ID"],
                             result=os.environ["SERVICE_RESULT"], code=os.environ["EXIT_CODE"],
                             status=os.environ["EXIT_STATUS"], mono_ns=time.monotonic_ns()))


def clean_wait(status):
    return (status["result"], status["code"], status["status"]) == ("success", "exited", "0")


def verify(samples, receipts, expected, cycles):
    if len(samples) != cycles or len(receipts) != cycles:
        raise ValueError(f"expected {cycles} live samples and waits, got {len(samples)} and {len(receipts)}")
    by_id = {r["invocation"]: r for r in receipts}
    identifiers = [row["invocation"] for row in samples]
    if len(by_id) != cycles or len(set(identifiers)) != cycles or set(identifiers) != set(by_id):
        raise ValueError("PID 1 invocation IDs do not uniquely pair live samples and waits")
    rows = []
    for cycle, live in enumerate(samples, 1):
        wait = by_id[live["invocation"]]
        if live["mono_ns"] >= wait["mono_ns"] or live["sha256"] != expected:
            raise ValueError(f"cycle {cycle} identity or observation order failed")
        rows.append(dict(cycle=cycle, sha256=live["sha256"], live_fds=live["sampled_fds"],
                         service_exit={k:wait[k] for k in ("result", "code", "status")},
                         clean_exit=clean_wait(wait)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sample_cmd = sub.add_parser("sample")
    sample_cmd.add_argument("unit")
    sample_cmd.add_argument("expected_sha256")
    sample_cmd.add_argument("live", type=Path)
    wait_cmd = sub.add_parser("record")
    wait_cmd.add_argument("receipts", type=Path)
    check = sub.add_parser("verify")
    check.add_argument("expected_sha256")
    check.add_argument("live", type=Path)
    check.add_argument("receipts", type=Path)
    check.add_argument("--cycles", type=int, default=5)
    args = parser.parse_args()
    if args.command == "sample":
        sample(args.unit, args.expected_sha256, args.live)
    elif args.command == "record":
        record(args.receipts)
    else:
        rows = verify(read_lines(args.live), read_lines(args.receipts), args.expected_sha256, args.cycles)
        print(json.dumps(rows, indent=2))
        return 0 if all(v["clean_exit"] for v in rows) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
