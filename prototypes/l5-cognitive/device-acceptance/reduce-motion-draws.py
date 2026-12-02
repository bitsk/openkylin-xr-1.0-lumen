#!/usr/bin/env python3
"""Join the independent Turnip profiling pass to SPIR-V signatures and motion phases."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "l4-direct/steady"))
from analyze import Direct, read_trace, shader_files, family

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("shader_directory",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    timeline=json.loads(a.capture.with_suffix(".json").read_bytes())
    # Start at this compositor's first shader module. A prior private session
    # may have finished while its replacement was being launched.
    with tempfile.NamedTemporaryFile(dir=a.capture.parent) as clean:
        active=False
        for line in gzip.open(a.capture.with_suffix(".all.gz"),"rb"):
            active |= line.startswith(b"DRAW_AUDIT shader ")
            if active: clean.write(line)
        clean.flush()
        direct=Direct(Path(clean.name))
    lo,hi=timeline["onset_bounds_ns"]
    selected={fid:s for s,(a0,b0) in timeline["segments_seconds"].items()
              for fid,f in direct.frames.items() if hi+a0*1e9 <= f["latch_ns"] < lo+b0*1e9}
    frames,draws,aliases,configs,_,_,_=read_trace(a.capture.with_suffix(".tu.gz"),direct,selected)
    programs=shader_files([a.shader_directory])
    rows=defaultdict(lambda:defaultdict(lambda:[0,0]))
    for d in draws:
        sig=d["spirv_fnv64"]
        signatures={sig} if sig else aliases.get(d["fs_shader"],set())
        kinds={family(programs.get(s,set())) for s in signatures}
        kind=kinds.pop() if len(kinds)==1 else "unidentified_shader"
        bucket=rows[d["frame"]][kind]
        bucket[0]+=1
        bucket[1]+=d["gpu_draw_ns"]
    if set(selected)-set(frames): raise ValueError("missing Turnip frame")
    result={}
    for scene in timeline["segments_seconds"]:
        ids=sorted(fid for fid,s in selected.items() if s==scene)
        result[scene]=[{
            "frame_offset":k-ids[0], "classes":rows[k],
            "render_passes":frames[k]["passes"], "turnip_gpu_ns":frames[k]["turnip_gpu_ns"],
            "indirect_buffer_gpu_ns":frames[k]["ib"],
        } for k in ids]
    out={"units":["hardware_draw_intervals_including_tile_replays","gpu_nanoseconds"],
         "hardware_profile_independent_of_scan_acceptance":True,
         "capture_pass_configurations":[dict(width=w,height=h,ubwc=ubwc,attachments=n,
             load_cpp=load,store_cpp=store,tiled=tiled,count=count)
             for (w,h,ubwc,n,load,store,tiled),count in sorted(configs.items())],
         "scenes":result}
    a.output.write_bytes(gzip.compress(json.dumps(out,separators=(",",":")).encode(),mtime=0))

if __name__=="__main__":
    main()
