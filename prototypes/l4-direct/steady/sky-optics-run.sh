#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
domain=${1:-local}
out=${2:-out}
mkdir -p "$out"
for mode in full-sky cut-sky full-sky-alone cut-sky-alone; do
    ./readback "$mode" scene calibration gtk.texels "$out/$mode.rgba" "$domain" scene.block - --anisotropy 16 > "$out/$mode.log" 2>&1
    grep -qx 'validation_errors=0 validation_warnings=0' "$out/$mode.log"
done
./sky-compare "$out" > "$out/result.json"
cat "$out/result.json"
