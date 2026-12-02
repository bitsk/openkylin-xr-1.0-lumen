#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
domain=${1:-local}
out=${2:-out}
mkdir -p "$out"
for art in bordered planar; do
    scene=scene.block
    if [ "$art" = planar ]; then scene=planar.block; fi
    for mode in full-sky cut-sky; do
        shader=$art
        if [ "$mode" = full-sky ]; then shader=ref-$art; fi
        ./readback "$mode" "$shader" calibration gtk.texels "$out/$art-$mode.rgba" "$domain" "$scene" - --anisotropy 16 > "$out/$art-$mode.log" 2>&1
        grep -qx 'validation_errors=0 validation_warnings=0' "$out/$art-$mode.log"
    done
    ./compare "$out/$art-full-sky.rgba" "$out/$art-cut-sky.rgba" > "$out/$art.json"
    cat "$out/$art.json"
done
XR_OPTICS_POISON_FIELD=1 ./readback cut-sky bordered calibration gtk.texels "$out/poison.rgba" "$domain" scene.block - --anisotropy 16 > "$out/poison.log" 2>&1
grep -qx 'validation_errors=0 validation_warnings=0' "$out/poison.log"
if ./compare "$out/bordered-cut-sky.rgba" "$out/poison.rgba" > "$out/poison.json"; then
    echo "certified-colour negative control unexpectedly matched" >&2
    exit 1
else
    test "$?" -eq 1
fi
cat "$out/poison.json"
