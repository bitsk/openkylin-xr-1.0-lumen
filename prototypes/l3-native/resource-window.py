"""Export the measured DRM, power, thermal and frame records from a headset trial."""
import argparse
import bisect
import gzip
import hashlib
import json
import math
import re
import tarfile
from pathlib import Path


def summarize(archive, workload, steam, destination):
    trial = archive.name.removesuffix(".tgz")
    with tarfile.open(archive) as source:
        bench_name = f"{workload}-bench.json" if steam else f"{workload}/bench.log"
        roots = [member.name.removesuffix(bench_name) for member in source.getmembers()
                 if member.isfile() and (member.name == bench_name or member.name.endswith("/" + bench_name))]
        if len(roots) != 1:
            raise ValueError(f"expected one {bench_name} in {archive.name}, found {len(roots)}")

        def read(name):
            return source.extractfile(roots[0] + name).read()

        def document(name):
            return json.loads(read(name))

        if steam:
            bench = document(f"{workload}-bench.json")
            roles = document(f"{workload}-pid-roles.json")
            samples = document(f"{workload}-gpu-temp.json")
            operations = document(f"{workload}-result.json")["move_intents"]
            crtc = read(f"{workload}-crtc.ndjson")
            before = document("before-fds.json")
            closed = document("closed-fds.json")
        else:
            bench = document(f"{workload}/bench.log")
            window = document(f"{workload}/window.json")
            roles = window["pid_roles"]
            samples = document(f"{workload}/gpu-thermal.json")
            operations = window["operations"]
            crtc = read(f"{workload}/crtc.log")
            before = document(f"{workload}/before-fds.json")
            closed = document(f"{workload}/closed-fds.json")

        start = bench["start_mono_s"]
        end = bench["end_mono_s"]
        clients = []
        for client in bench["gpu"]["clients"]:
            actors = sorted(role for role, pid in roles.items() if pid in client["pids"])
            if not actors:
                raise ValueError("DRM client outside trial process set")
            clients.append(dict(roles=actors, drm_client_id=client["client_id"],
                                start_ns=client["start_ns"], end_ns=client["end_ns"],
                                gpu_ms_per_s=client["gpu_ms_per_s"]))

        thermal = [dict(mono_ns=row["mono_ns"], gpu_hz=int(row["devfreq"]["cur_freq"]),
                        top_millicelsius=row["gpu_millicelsius"]["gpu-top-thermal"],
                        bottom_millicelsius=row["gpu_millicelsius"]["gpu-bottom-thermal"])
                   for row in samples if start <= row["mono_ns"] / 1e9 <= end]
        if not thermal:
            raise ValueError("no GPU temperature samples in the resource window")
        trace = destination / f"{trial}-{workload}-display.ndjson.gz"
        edges = []
        frame_count = 0
        with trace.open("wb") as file, gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as output:
            def emit(row):
                output.write(json.dumps(row, separators=(",", ":")).encode("ascii") + b"\n")

            for line in crtc.splitlines():
                row = json.loads(line)
                if row["kind"] == "crtc_event" and start <= row["event_ns"] / 1e9 <= end:
                    emit(dict(record="crtc", sequence=row["sequence"], event_ns=row["event_ns"],
                              read_mono_ns=row["read_mono_ns"]))
                    edges.append(row["event_ns"])
            if steam:
                for line in read(f"{workload}-frames.ndjson").splitlines():
                    row = json.loads(line)
                    if start <= row["poll_mono_s"] <= end:
                        for index, stamp, interval, dropped in row["frames"]:
                            emit(dict(record="openvr", poll_mono_s=row["poll_mono_s"], frame=index,
                                      system_time_s=stamp, client_interval_ms=interval, dropped=dropped))
                            frame_count += 1
                if frame_count != bench["frames"]["count"]:
                    raise ValueError("exported frame count differs from lumen-bench")

        def fd_counts(snapshot):
            return {role: {key: row[key] for key in ("total", "dmabuf", "snapshot") if key in row}
                    for role, row in snapshot.items()}

        phase = None
        if not steam:
            offsets = []
            for value in re.findall(rb"^COMP_VBLANK_EVENT host_observed_ns=(\d+)", read("control/native-0.log"), re.M):
                observed = int(value)
                index = bisect.bisect_left(edges, observed)
                if 0 < index < len(edges):
                    closest = min(edges[index-1:index+1], key=lambda edge: abs(edge - observed))
                    offsets.append(abs(observed - closest))
            if offsets:
                offsets.sort()
                phase = {key: offsets[math.ceil(q * len(offsets)) - 1] for key, q
                         in (("p50", .5), ("p95", .95), ("p99", .99))}
                phase["samples"] = len(offsets)

        return dict(archive=archive.name, archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                    workload=workload, start_mono_s=start, end_mono_s=end, operations=operations,
                    drm_clients=clients, total_gpu_ms_per_s=sum(c["gpu_ms_per_s"] for c in clients),
                    net_discharge_w=bench["power"]["mean_battery_net_discharge_w"],
                    input_w=bench["power"]["mean_input_w"], power_samples=bench["power"]["samples"],
                    thermal=thermal, window_fd_counts_before=fd_counts(before),
                    window_fd_counts_after_close=fd_counts(closed), crtc_events=len(edges),
                    host_display_event_abs_phase_to_nearest_crtc_ns=phase,
                    openvr=bench["frames"], display_trace=trace.name,
                    display_trace_sha256=hashlib.sha256(trace.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("workload", choices=("stationary", "static", "motion", "ubwc"))
    parser.add_argument("destination", type=Path)
    parser.add_argument("--steam", action="store_true")
    args = parser.parse_args()
    print(json.dumps(summarize(args.archive, args.workload, args.steam, args.destination), indent=2))
