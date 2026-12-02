# MIX GPU and presentation measurements

`measured-results.json` indexes the measured source-image rates, display refreshes, cognitive faults, complete-scene costs and optical results. Each capture has a JSON summary and compressed frame/display tables. Runs with Turnip draw timestamps also preserve each draw. The frozen ELF, run-to-artifact mapping, available native-library and embedded SPIR-V digests, and the source identity limits are in `renderer-inputs.json`. Files use relative clocks, run-local frame numbers and anonymized Vulkan pipeline ordinals. `capture-notes.json` identifies invalid layout labels: the ownership `readable_two_spaced` request was rejected, and focusside returned `unknown_surface`. Both retained overlapping windows. In the separately accepted focustext placement, the compositor certified 152,576 left-eye pixels and 142,484 right-eye pixels for direct native focus.

## Reproduce the measurements

A complete private capture contains `READY`, `direct.log`, `turnip.jsonl.gz`, `sections.jsonl`, `app.log` and `monitor.log`. Supply fragment SPIR-V from the exact renderer and compiler. A shader class is assigned from the recorded FNV-1a value or an unambiguous driver digest previously observed in an audited run.

```sh
python3 analyze.py private-captures/profile results --label profile --spv-dir compiled-shaders
python3 analyze.py private-captures/static90 results --label static90 --shader-map results/profile.json
python3 draw_table.py results/profile-draws.csv.gz --frame 800
python3 compare.py results profile static90
python3 operational-summary.py private-captures results profile static90
python3 atw-work.py private-captures/static90 results static90
python3 steady-results.py results
```

For the full index, generate the per-run files for all listed captures, including the companion and optical controls. `compare.py` verifies the compressed table hashes. The draw table packs consecutive replays with an ordinal stride and individual GPU durations. The expansion command reconstructs their order. Scissors bound submitted area. Visible-eye evidence comes from independent panel readback.

## GPU, display and source cadence

- Pass time comes from Turnip GPU timestamps. Frame totals sum all passes. The distributions report the median and nearest-rank p95. The original direct dual-window profile uses one native pass. Textured surfaces and sky/background draws occupied medians of 20.01 and 6.10 ms per frame. The locked direct dual-window trial measured 19.32/19.76 ms (p50/p95). Its 98,280 Turnip draw intervals resolved to seven embedded fragment modules. Textured surfaces took 8.57 ms, mixed untextured glass surfaces 2.84 ms and panorama sky 6.10 ms at the median. The dedicated body, halo and flat-core pipelines had no draws in this section. The incremental cost of each model is measured separately by the visible/absent trials. The solidcore direct revision measured 15.85 ms per whole frame with panorama sky at 5.50 ms, flat windows at 3.96 ms and opaque core at 1.65 ms.
- `presentation-uploads.csv` records hardware vblank intervals and bounds on newly completed presents. The last unsuccessful and first successful present polls bracket each completion. Per-section deficits retain the signed boundary uncertainty. The display CSV contains every counter read and poll bracket used in the calculation.
- `*-atw-work.json` separates native source images, producer-band updates and presentation warps. A warp-only scan has one pass. A scan updating a band records the producer pass followed by the warp pass. Completed-image GPU time sums all bands. The wall-clock measurement spans the first and last scan latch for that image.
- The locked dual-window samples produced 4.44 complete sources per second at 90 Hz and 3.33 at 72 Hz. Median producer costs were 24.93 and 25.76 ms per image, respectively. Median warp time was 3.00 ms per scan. At 90 Hz, 161 hardware intervals contained 156–157 completed presents. At 72 Hz, 129 intervals contained 129–130. During cognitive saturation the corresponding counts were 258–259 of 269 and 210–211 of 215. Both saturation samples failed the zero-miss criterion. The locked stereo OpenXR depth-alpha workload completed 314 presentations in 359 hardware refresh intervals.

## Cognitive effects and uploads

- `operational-summary.json` reports lifetime upload counters and fault ownership. The earlier trials sent SIGKILL to two services. The formal lockedkill90 and lockedkill72 trials wrote to the kernel’s `cgroup.kill` for the entire `xr-cognitive.slice`. Four load processes and two bridge-unit processes were members, and both receipts recorded `populated=0` after approximately 121 ms. During saturation these trials observed 256–257 new presents in 268 hardware intervals at 90 Hz and 209–210 in 214 at 72 Hz. The kill-through-recovery windows observed 41–42 in 44 and 34–35 in 34. Both sessions recovered zero widget surfaces. The recovery marker required the WM's docked acknowledgement. The table includes the load, kill-to-recovery and post-recovery intervals and the final widget count.
- `transition-uploads.csv` records both mapped GTK clients, sky/panel bytes, raster regions and Turnip buffer-to-image operations during each observed 600 ms interval. The first transition frame is included.
- `releaseavatars.json` reports median full-pass increments of 0.050, 0.327, 0.356 and 0.318 ms for light, crystal, bird and porcelain against bracketing absent controls. The task halo added 0.228 ms with the same skin and zero widgets. `companion-release-pixels.json` records the same diagnostic ELF and left/right pixels above an eight-code threshold of 39/40 for light, 1,685/1,750 for crystal, 551/581 for bird and 861/890 for porcelain. The opening and closing absent controls recorded zero. The earlier abcontrol run lacked positive geometry evidence.

## Calibrated ATW optics

`atw-optics-cropped.json` records eight stereo Adreno 650 readbacks, per-channel MTF50 and a history-substitution test. Six SPIR-V modules matched the frozen ARM64 ELF. Both eyes matched the direct reference across the entire image at unity. At +0.5° the opaque central focus rectangle matched exactly, all 18 focus MTF50 measurements equalled the native reference, and whole-eye maximum difference reached 128 RGB8 codes. This GPU fixture uses a prescribed yaw. Physical head motion and through-lens wearer observations have separate acceptance.

The single-draw revision reproduced all 18 native MTF50 values at both poses. Its two occlusion controls preserved every original background pixel in each 448 × 432 protected rectangle. The hole revision removed covered background triangles. With identical focus scissors, both complete stereo images matched their full-mesh counterparts byte for byte. See `atw-optics-single.json` and `atw-optics-hole.json`.

Build the kit using the target Vulkan C++ toolchain, a host Rust compiler, the locked host `anyhow` rlib, NumPy and `glslangValidator`. The mesh prefix supplies the private native vertices, indices and metadata. Run in an isolated GPU window with Turnip and validation layers selected. Transfer the diagnostic readbacks privately and retain the exact polynomial locally for analysis.

```sh
python3 prepare-atw-optics.py compositor calibration libanyhow.rlib private-kit
sh private-kit/run.sh
python3 atw-optics.py private-kit calibration.exact private-scratch private-kit/warp results/atw-optics-cropped.json --variant core --binary xr-shell-direct
```

For the single-draw and hole runs, prepare with `--single`, build the cropped indices with `prepare-hole-indices.py compositor private-kit` and run `private-kit/run-hole.sh` on the device. Use `atw-hole.py readbacks calibration.exact private-kit xr-shell-direct results/atw-optics-hole.json` for the full-frame and MTF comparison.

The aperture comparison used the same clipped mesh and changed the fragment modules. The first variant differed by up to three codes at +0.5°. Restoring the GPU reciprocal calculation gave byte-identical stereo panels in both poses. In the 90 Hz readable-window sample, its warp p50/p95 was 3.0145/3.0335 ms versus 3.0037/3.0171 ms for the locked hole version. The release retains the hole version. See `atw-optics-aperture-exact.json` and `aperture-exact-comparison.json`.

To reproduce the second aperture run, prepare with `--single --aperture-elf xr-shell-direct --embedded-manifest embedded-spv.json`. Generate hole indices as above, run `sh private-kit/run-aperture.sh`, then pass `--comparison aperture --shader-dir private-kit/aperture` to `atw-hole.py`.
