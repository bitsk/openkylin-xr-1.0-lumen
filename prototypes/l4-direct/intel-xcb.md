# Intel XCB present completion

On Intel UHD Graphics 770 with mesa-vulkan-drivers 26.0.3-1ubuntu1, Mutter 50.1-0ubuntu2.1 and Xwayland 2:24.1.10-1, the L4 host test observes a signalled graphics fence on its first frame. The next zero-timeout poll for FIFO present ID 1 returns `VK_ERROR_DEVICE_LOST`. The direct provider reports the error to the caller. The test records one render pass containing just a clear and uses the normal MEDIUM graphics queue. The 46-second test deadline subsequently terminates the failing case. [Recorded output](raw/intel-xcb-lifecycle.log)

## Reproduce the lifecycle test

Use the host build of `xr-monado` at `lumen/l4-direct-kms@e5c256c366a6493064d86974232f70803b97357b`. This test uses its simulated HMD and an actual Intel Vulkan device. The host needs Xwayland, Mutter, dbus-run-session, GNU timeout, and the Khronos validation layer. From this directory with the persistent build root exported, run

```sh
cmake --build "$LUMEN_BUILD_ROOT/l4-direct/host" --target tests_vultra_direct
validation="$LUMEN_BUILD_ROOT/host/validation/pkg/usr"
export VK_LAYER_PATH="$validation/share/vulkan/explicit_layer.d"
export LD_LIBRARY_PATH="$validation/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
./check-intel-xcb "$LUMEN_BUILD_ROOT/l4-direct/host/tests/tests_vultra_direct" /usr/share/vulkan/icd.d/intel_icd.json
```

The launcher starts a private D-Bus session, a headless Mutter monitor and a fresh Xwayland display. It creates a unique evidence directory under `LUMEN_BUILD_ROOT`, prints the full log path and propagates the session's exit status. The full local log is private. The archived excerpt preserves the Vulkan return, relevant swapchain configuration and failed Catch assertion. The previous L3 application also observed present ID 1 return `VK_ERROR_DEVICE_LOST` on its IMMEDIATE swapchain. [Previous L3 output](raw/intel-xcb-l3.log)

## Upstream and offline status

In the affected Mesa revision, the X11 WSI compares the condition wait result against `ETIMEDOUT`. The separately measured Mesa C11 wrapper returns `thrd_timedout` (1) for an expired deadline, while libc `ETIMEDOUT` is 110. The X11 branch converts that result into the observed device-loss return. The upstream fix compares with `thrd_timedout`. The local candidate that applies this change is `lumen/l4-host-mesa-wsi@74e4023dd4f22eff432291d06487b7f942d551e2`. [Upstream commit](https://gitlab.freedesktop.org/mesa/mesa/-/commit/e102ea9fc07b5e1e762acf9099b69769764269e4)

Building the candidate Intel ICD stopped during offline configuration at the missing LLVM SPIR-V translator library. A system `mesa_clc` was also unavailable. An isolated candidate ICD retest remains open. The launcher accepts its manifest as the second argument when built. [Meson output](raw/intel-xcb-meson.log)

A separate Intel host test rendered the 1920×3664 panel into an offscreen image, read both eyes back, and reported zero validation errors and warnings. That test exercised optics, geometry and Vulkan command recording. The XCB lifecycle test additionally exercises swapchain presentation and feedback. [Intel offscreen result](host-gpu-checks.json)
