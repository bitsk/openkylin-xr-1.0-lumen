# ARM64 base-source capability audit

Run these probes in the target ARM64 userspace. They do not install packages,
select a runtime, restart a session or open tracking cameras. Reserve the media
decoder before the bounded video probe; preserve its previous hardware owner.
Build and put temporary outputs outside all source trees.

```sh
cc -std=c11 -Wall -Wextra -Werror vulkan-dmabuf.c -lvulkan -o "$AUDIT_OUTPUT/vulkan-dmabuf"
VK_DRIVER_FILES="$TARGET_ICD" "$AUDIT_OUTPUT/vulkan-dmabuf"
timeout 20s python3 nv12-export.py "$H264_MP4"
```

The Vulkan probe enumerates the **selected ICD**, checks the four required
extensions, then queries each advertised RGBA8/BGRA8/NV12 modifier with sampled
image usage and the DMA-BUF external-memory handle type. Successful property
queries establish driver capability, not successful image import, synchronization
or GPU sampling. A format with no advertised modifiers remains unsupported.

The video probe decodes sixteen actual H.264 frames through V4L2 and checks every
output `GstMemory` with `gst_is_dmabuf_memory`, gets its FD and calls `fstat`.
It never maps decoded pixels. `memory:DMABuf` caps alone are insufficient:
appsink must negotiate acceptance of `GstVideoMeta` in its ALLOCATION query so
padded plane layouts can pass through. This is the documented allocation
contract, not a distribution-specific patch. See the upstream
[appsink API](https://gstreamer.freedesktop.org/documentation/app/appsink.html),
[video metadata API](https://gstreamer.freedesktop.org/documentation/video/gstvideometa.html)
and [DMA-BUF design](https://gstreamer.freedesktop.org/documentation/additional/design/dmabuf.html).
Audio, Vulkan sampling, timeline release and the application exit lifecycle need
separate integration verification. The video probe requires an H.264 MP4 input,
GStreamer 1.24+ allocation negotiation and a usable V4L2 hardware decoder; failures
are fatal rather than converted to software video.

`capabilities.json` records the verified package inputs and evidence digests.
Raw logs remain in the private device evidence directory. No tested base package
has yet demonstrated a missing required capability that warrants takeover.
Missing target development packages are not archive defects. If a genuine base
package defect is found, section 2.4 requires a clean upstream package recipe
with the exact release and source SHA-256, explicit patch series and host libc/ABI
verification before inclusion in `xros-apt`; never patch around it in XR code.

## Import and sample a LINEAR DMA-BUF

The following isolated test requires a writable Linux DMA heap and DRM render node with syncobj timeline support, a selected Vulkan ICD with external semaphore sync-FDs, and the Khronos validation layer. Generate the shader header into the external disk build directory and compile for the target.

```sh
"$GLSLANG_VALIDATOR" -V --vn sample_spv -o "$AUDIT_OUTPUT/dmabuf-sample-spv.h" dmabuf-sample.comp
"$CC" -std=gnu11 -Wall -Wextra -Werror -I"$AUDIT_OUTPUT" dmabuf-sample.c -lvulkan -o "$AUDIT_OUTPUT/dmabuf-sample"
VK_DRIVER_FILES="$TARGET_ICD" "$AUDIT_OUTPUT/dmabuf-sample" /dev/dma_heap/system "$RENDER_NODE"
```

The CPU producer writes 16 × 8 distinct RGBA texels using a 256-byte pitch and ends DMA-BUF CPU access before import. The consumer imports the same FD into a sampled Vulkan image. A compute shader reads each texel and writes the result to a separate buffer. Two independent DRM file descriptions share opaque acquire and release timeline FDs. The GPU submission waits on the acquire sync_file at point 7. The consumer transfers the exported completion semaphore sync_file to release point 11. The client waits on that point. The host checks every value after the submission fence signals and checks validation through teardown. The ARM64 QEMU system guest matched all 128 texels. Its ICD reported only LINEAR for this format. The QEMU command adds `-device virtio-gpu-pci`; the guest loads virtio_dma_buf and virtio-gpu before opening its DRM node. This supplies kernel syncobjs. The llvmpipe physical device reports no associated render node. Compositor-authenticated feedback, compressed or multi-plane import and Wayland buffer release require separate evidence. [Guest results](../qemu/dmabuf-arm64.log).
