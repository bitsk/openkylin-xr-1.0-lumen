#!/bin/sh
# Set the target Vulkan driver and validation layer in the isolated environment.
set -eu
cd "$(dirname "$0")"
if [ -f single-draw ]; then export XR_FIXTURE_SINGLE=1; fi
export XR_FIXTURE_RAW_AXES=1 XR_FIXTURE_LUT=inverse384
for pose in unity yaw; do
    unset XR_FIXTURE_YAW
    if [ "$pose" = yaw ]; then export XR_FIXTURE_YAW=0.5; fi
    ./readback multidraw-chart reference calibration chart.texels "$pose-reference.rgba" local chart.block - > "$pose-reference.log" 2>&1
    export XR_FIXTURE_HISTORY=unity-reference.rgba
    for kind in history focus; do
        unset XR_FIXTURE_CORE XR_FIXTURE_FOCUS
        if [ "$kind" = focus ]; then export XR_FIXTURE_CORE=1 XR_FIXTURE_FOCUS=1; fi
        ./readback warp warp calibration chart.texels "$pose-$kind.rgba" local > "$pose-$kind.log" 2>&1
    done
done
python3 -c 'from pathlib import Path; Path("solid.rgba").write_bytes(bytes((12,76,157,255)) * (1920*3664))'
export XR_FIXTURE_HISTORY=solid.rgba XR_FIXTURE_YAW=0.5
for kind in history focus; do
    unset XR_FIXTURE_CORE XR_FIXTURE_FOCUS
    if [ "$kind" = focus ]; then export XR_FIXTURE_CORE=1 XR_FIXTURE_FOCUS=1; fi
    ./readback warp warp calibration chart.texels "sentinel_$kind.rgba" local > "sentinel_$kind.log" 2>&1
done
if [ -f single-draw ]; then
    export XR_FIXTURE_FOCUS=1 XR_FIXTURE_SKIP_CORE=1
    for kind in history sentinel; do
        if [ "$kind" = history ]; then export XR_FIXTURE_HISTORY=unity-reference.rgba; else export XR_FIXTURE_HISTORY=solid.rgba; fi
        ./readback warp warp calibration chart.texels "masked_$kind.rgba" local > "masked_$kind.log" 2>&1
    done
fi
rm -- solid.rgba
