#!/bin/sh
# Compare the identical clipped meshes with the reference and candidate shader binaries.
set -eu
cd "$(dirname "$0")"
test -f single-draw
test -s hole0.indices && test -s hole1.indices
export XR_FIXTURE_LUT=inverse384 XR_FIXTURE_SINGLE=1 XR_FIXTURE_RAW_AXES=1 XR_FIXTURE_HOLE_PAIR=1
./readback multidraw-chart reference calibration chart.texels reference.rgba local chart.block - > reference.log 2>&1
export XR_FIXTURE_FOCUS=1 XR_FIXTURE_HISTORY=reference.rgba XR_FIXTURE_HOLE=1
for pose in unity yaw; do
    unset XR_FIXTURE_YAW
    if [ "$pose" = yaw ]; then export XR_FIXTURE_YAW=0.5; fi
    for version in old new; do
        source=warp
        if [ "$version" = new ]; then source=aperture; fi
        ./readback warp "$source" calibration chart.texels "$pose-$version.rgba" local > "$pose-$version.log" 2>&1
    done
done
