#!/usr/bin/env python3
"""Run the panel readback in a full-system AArch64 guest with Mesa llvmpipe."""
import argparse
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

p = argparse.ArgumentParser()
for item in ("kernel", "graphics_root", "arm_readback", "shaders", "mesh_prefix"):
    p.add_argument(item, type=Path)
args = p.parse_args()
out = Path(os.environ["LUMEN_BUILD_ROOT"]) / "l4-qemu-optics"
out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=out) as temp:
    guest = Path(temp) / "root"
    shutil.copytree(args.graphics_root, guest, symlinks=True)
    fixtures = guest / "chart"
    fixtures.mkdir()
    shutil.copy2(args.arm_readback, guest / "bin" / "panel-readback")
    for shader in ("raycast.vert", "raycast.frag", "mesh.vert", "mesh.frag", "spatial.vert", "spatial.frag"):
        name = shader + ".spv"
        shutil.copy2(args.shaders / name, fixtures / name)
    for suffix in (".vertices", ".indices"):
        shutil.copy2(str(args.mesh_prefix) + suffix, fixtures / ("calibration" + suffix))
    fixtures.joinpath("source.rgba").write_bytes(
        gzip.decompress(Path(__file__).with_name("chart.rgba.gz").read_bytes()))
    init = guest / "init"
    init.unlink()
    init.write_text("""#!/bin/busybox sh
/bin/busybox mount -t devtmpfs devtmpfs /dev
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
export LD_LIBRARY_PATH=/lib XDG_RUNTIME_DIR=/run
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json VK_LAYER_VALIDATE_SYNC=1
/bin/busybox uname -smr
rc=0
for mode in two-pass direct; do
    echo "L4_OPTICAL_MODE=$mode"
    /bin/panel-readback "$mode" /chart /chart/calibration /chart/source.rgba /tmp/panel.rgba local || { rc=1; break; }
    /bin/busybox sha256sum /tmp/panel.rgba || { rc=1; break; }
done
echo "L4_QEMU_OPTICS_EXIT=$rc"
/bin/busybox poweroff -f
""")
    init.chmod(0o755)
    initrd = Path(temp) / "guest.gz"
    subprocess.run(["bash", "-o", "pipefail", "-c",
                    'find . -print0 | cpio --null --quiet -o -H newc | gzip -1 > "$1"',
                    "sh", str(initrd)], cwd=guest, check=True)
    log = out / "guest.log"
    with log.open("wb") as target:
        subprocess.run(["qemu-system-aarch64", "-M", "virt,accel=tcg", "-cpu", "max", "-smp", "4",
                        "-m", "3072", "-nographic", "-no-reboot", "-kernel", args.kernel,
                        "-initrd", initrd, "-append", "console=ttyAMA0 rdinit=/init loglevel=3 panic=-1"],
                       check=True, stdout=target, stderr=subprocess.STDOUT, timeout=360)
    if "L4_QEMU_OPTICS_EXIT=0" not in log.read_text():
        raise SystemExit("ARM64 optical readback failed; see " + str(log))
    print(log.read_text())
