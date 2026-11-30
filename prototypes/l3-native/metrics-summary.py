"""Summarize a Monado 1.1 XRT_METRICS_FILE using its build checkout and Python protobuf 6."""
import argparse
import collections
import gzip
import hashlib
import io
import json
import math
import re
from decimal import Decimal
from pathlib import Path

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.proto import parse_length_prefixed

MESSAGES = ("Version", "SessionFrame", "Used", "SystemFrame", "SystemGpuInfo", "SystemPresentInfo")
RECORDS = ("version", "session_frame", "used", "system_frame", "system_gpu_info", "system_present_info")


def record_schema(checkout):
    text = (checkout / "src/external/metrics/monado_metrics.pb.h").read_text()
    schema = descriptor_pb2.FileDescriptorProto(name="monado_metrics.proto", syntax="proto3")
    field = descriptor_pb2.FieldDescriptorProto
    for name in MESSAGES:
        section = text.split(f"#define monado_metrics_{name}_FIELDLIST(X, a)", 1)[1].split("#define", 1)[0]
        message = schema.message_type.add(name=name)
        fields = re.findall(r"SINGULAR,\s*(\w+),\s*(\w+),\s*(\d+)\)", section)
        if not fields:
            raise ValueError(f"Missing field definitions for {name}")
        for type_name, key, tag in fields:
            message.field.add(name=key, number=int(tag), type=getattr(field, f"TYPE_{type_name}"))
    record = schema.message_type.add(name="Record")
    record.oneof_decl.add(name="record")
    for name, key in zip(MESSAGES, RECORDS):
        tag = re.search(rf"monado_metrics_Record_{key}_tag\s+(\d+)", text).group(1)
        record.field.add(name=key, number=int(tag), type=field.TYPE_MESSAGE, type_name=name, oneof_index=0)
    descriptor = descriptor_pool.DescriptorPool().Add(schema)
    return message_factory.GetMessageClass(descriptor.message_types_by_name["Record"])


def read_series(raw, record_class):
    stream = io.BytesIO(raw)
    records = {key: [] for key in RECORDS}
    while (message := parse_length_prefixed(record_class, stream)) is not None:
        key = message.WhichOneof("record")
        if key is None:
            raise ValueError(f"Unknown record ending at byte {stream.tell()}")
        if not records["version"] and key != "version":
            raise ValueError("Missing initial version record")
        records[key].append(getattr(message, key))
    versions = [(v.major, v.minor) for v in records["version"]]
    if versions != [(1, 1)]:
        raise ValueError(f"Expected one 1.1 stream header, found {versions}")
    return records


def distribution(ns):
    values = sorted(ns)
    if not values:
        return None
    return {"count": len(values), **{
        k: round(values[math.ceil(len(values) * q) - 1] / 1e6, 6)
        for k, q in (("p50_ms", .5), ("p95_ms", .95), ("p99_ms", .99), ("max_ms", 1.))
    }}


def between(rows, end, start, signed=False):
    values = []
    for row in rows:
        a, b = getattr(row, start), getattr(row, end)
        if not a or not b:
            continue
        if not signed and b < a:
            raise ValueError(f"Non-monotonic interval {end} - {start}")
        values.append(b - a)
    return distribution(values)


def consecutive(rows, timestamp, frame_key="frame_id"):
    sorted_rows = sorted((getattr(r, frame_key), getattr(r, timestamp)) for r in rows if getattr(r, timestamp))
    deltas = []
    for (previous_id, previous), (frame_id, current) in zip(sorted_rows, sorted_rows[1:]):
        if frame_id == previous_id or current < previous:
            raise ValueError(f"Repeated frame or decreasing {timestamp} at frame {frame_id}")
        if frame_id == previous_id + 1:
            deltas.append(current - previous)
    return distribution(deltas)


def summarize(records):
    session_rows = collections.defaultdict(list)
    for row in records["session_frame"]:
        session_rows[row.session_id].append(row)
    latches = collections.defaultdict(list)
    for row in records["used"]:
        latches[row.session_id].append(row)
    present_rows = records["system_present_info"]
    sessions = {}
    for session_id in sorted(session_rows.keys() | latches.keys()):
        rows = session_rows[session_id]
        active = [r for r in rows if not r.discarded]
        latched = latches[session_id]
        sessions[session_id] = {
            "distinct_session_frames_latched": len({r.session_frame_id for r in latched}),
            "distinct_system_frames_latching_session": len({r.system_frame_id for r in latched}),
            "latch_interval": consecutive(latched, "when_ns", "system_frame_id"),
            "records": len(rows),
            "discarded": len(rows) - len(active),
            "app_wakeup_interval": consecutive(active, "when_wait_woke_ns"),
            "app_wakeup_to_begin_wall": between(active, "when_begin_ns", "when_wait_woke_ns"),
            "app_begin_to_delivered_wall": between(active, "when_delivered_ns", "when_begin_ns"),
            "app_delivered_to_gpu_done_notification": between(active, "when_gpu_done_ns", "when_delivered_ns"),
            "predicted_display_period": distribution([r.predicted_display_period_ns for r in active if r.predicted_display_period_ns]),
        }
    return {
        "record_counts": {k: len(v) for k, v in records.items()},
        "sessions": sessions,
        "system_predicted_display_period": distribution([r.predicted_display_period_ns for r in records["system_frame"] if r.predicted_display_period_ns]),
        "compositor_gpu_duration": between(records["system_gpu_info"], "gpu_end_ns", "gpu_start_ns"),
        "compositor_begin_to_submit_wall": between(present_rows, "when_submitted_ns", "when_began_ns"),
        "actual_present_interval": consecutive(present_rows, "actual_present_time_ns"),
        "actual_minus_desired_present": between(present_rows, "actual_present_time_ns", "desired_present_time_ns", signed=True),
        "limits": "Null means no measured interval. Predicted periods describe scheduling. Host-wall intervals include off-CPU time. The app GPU endpoint is when the runtime marked completion, not a GPU timestamp. System GPU duration uses timestamp queries. Actual present requires driver feedback; optical scanout and motion-to-photon are unmeasured.",
    }


# Only publish the numeric timing and frame identity fields of Monado metrics 1.1.
FRAME_FIELDS = {
    "session_frame": (
        "session_id frame_id predicted_frame_time_ns predicted_wake_up_time_ns predicted_gpu_done_time_ns "
        "predicted_display_time_ns predicted_display_period_ns display_time_ns when_predicted_ns "
        "when_wait_woke_ns when_begin_ns when_delivered_ns when_gpu_done_ns discarded"
    ),
    "used": "session_id session_frame_id system_frame_id when_ns",
    "system_frame": "frame_id predicted_display_time_ns predicted_display_period_ns desired_present_time_ns wake_up_time_ns present_slop_ns",
    "system_gpu_info": "frame_id gpu_start_ns gpu_end_ns when_ns",
    "system_present_info": (
        "frame_id expected_comp_time_ns predicted_wake_up_time_ns predicted_done_time_ns predicted_display_time_ns "
        "when_predict_ns when_woke_ns when_began_ns when_submitted_ns when_infoed_ns desired_present_time_ns "
        "present_slop_ns present_margin_ns actual_present_time_ns earliest_present_time_ns"
    ),
}
COMPOSITOR_FIELDS = (
    "frame mono_start_ns acquire_update_ns dispatch_ns present_call_ns frame_fence_ns finish_query_ns "
    "wait_present_ns total_ns gpu_duration_valid gpu_duration_ns compute calibrated present_wait_supported"
).split()


def export_frames(path, records, timing_log, start_ns, end_ns):
    counts = {}
    with path.open("wb") as file, gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as compressed:
        def emit(key, row):
            data = {"record": key, **row}
            compressed.write(json.dumps(data, separators=(",", ":")).encode("ascii") + b"\n")

        for kind, fields in FRAME_FIELDS.items():
            keys = fields.split()
            for row in records[kind]:
                emit(kind, {key: getattr(row, key) for key in keys})
            counts[kind] = len(records[kind])
        if timing_log:
            counts["compositor_timing"] = 0
            with timing_log.open() as trace:
                for line in trace:
                    if line.startswith("A081_COMP_TIMING "):
                        fields = dict(field.split("=", 1) for field in line.split()[1:])
                        if start_ns <= int(fields["mono_start_ns"]) < end_ns:
                            emit("compositor_timing", {key: int(fields[key]) for key in COMPOSITOR_FIELDS})
                            counts["compositor_timing"] += 1
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "records": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("monado", type=Path)
    parser.add_argument("metrics", type=Path)
    parser.add_argument("--resources", type=Path, help="Limit records to the CLOCK_MONOTONIC interval of a lumen-bench resources JSON")
    parser.add_argument("--frames", type=Path, help="Export numeric frame records as deterministic NDJSON.gz")
    parser.add_argument("--compositor-timing", type=Path, help="Include matching A081_COMP_TIMING records within --resources")
    args = parser.parse_args()
    if args.compositor_timing and not (args.resources and args.frames):
        parser.error("--compositor-timing requires --resources and --frames")
    start_ns = end_ns = None
    raw = args.metrics.read_bytes()
    records = read_series(raw, record_schema(args.monado))
    window = None
    if args.resources:
        resource_bytes = args.resources.read_bytes()
        resources = json.loads(resource_bytes, parse_float=Decimal)
        start_ns = int(resources["start_mono_s"] * 1_000_000_000)
        end_ns = int(resources["end_mono_s"] * 1_000_000_000)
        if end_ns <= start_ns:
            raise ValueError("The lumen-bench window must have a positive duration")
        fields = {
            "session_frame": "when_wait_woke_ns",
            "used": "when_ns",
            "system_frame": "wake_up_time_ns",
            "system_gpu_info": "gpu_end_ns",
            "system_present_info": "actual_present_time_ns",
        }
        for key, field in fields.items():
            records[key] = [r for r in records[key] if start_ns <= getattr(r, field) < end_ns]
        window = {
            "seconds": (end_ns - start_ns) / 1e9,
            "resources_sha256": hashlib.sha256(resource_bytes).hexdigest(),
            "membership": fields,
        }
    result = summarize(records)
    if window is not None:
        result["resource_window"] = window
    result.update(raw_bytes=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest())
    if args.frames:
        result["frame_export"] = export_frames(args.frames, records, args.compositor_timing, start_ns, end_ns)
    print(json.dumps(result, indent=2))
