#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
domain=${1:-local}
output=${2:-out}
mkdir -p "$output"
for scene in front rear overlap; do
    for arm in generic planar; do
        name=$scene-$arm
        ./readback multidraw-chart "$arm" calibration gtk.texels "$output/$name.rgba" "$domain" \
            "$scene.block" - --anisotropy 16 > "$output/$name.log" 2>&1
        grep -qx 'validation_errors=0 validation_warnings=0' "$output/$name.log"
    done
done
./gtk-compare "$output" > "$output/result.json"
cat "$output/result.json"
if [ -s cropped.draws ]; then
    ./readback multidraw-crop planar calibration gtk.texels "$output/cropped.rgba" "$domain" \
        overlap.block - --anisotropy 16 > "$output/cropped.log" 2>&1
    grep -qx 'validation_errors=0 validation_warnings=0' "$output/cropped.log"
    ./gtk-compare "$output" "$output/cropped.rgba" > "$output/result-cropped.json"
    cat "$output/result-cropped.json"
fi
