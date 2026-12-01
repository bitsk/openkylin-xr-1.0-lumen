# 单独抓取面板 sRGB 像素

这份离线配方构建测量用的 Mesa Vulkan layer。Lumen 的常规显示、功耗、GPU 计时使用各自的无截图会话。测量层和输出 PNG 均留在隔离会话或 QEMU 镜像中。

MIX 首轮抓屏时，源码在 `QueuePresentKHR` 返回后立即销毁它交给呈现引擎的信号量，Khronos 实际记录了 10 条 `VUID-vkDestroySemaphore-semaphore-05149`。修补后，一个交换链图像拥有一个抓屏完成信号量。下一次对同一图像截图由正常的图像重获取和应用渲染排序，呈现继续使用应用的呈现围栏，交换链退场时统一销毁这些信号量。[原始实机归因](../mix-rgb-instrumentation.json)

截图复制真实 `pImageIndices[0]` 指定的图像。GPU 以原 RGBA8/BGRA8 sRGB 格式执行 `vkCmdCopyImage` 到同格式线性图像。写 PNG 时仅重排 BGRA 通道，保留四个通道的原始存储码值。其他目标格式会返回 `VK_ERROR_FORMAT_NOT_SUPPORTED`。关设备时排空 PNG 写入队列，使最后一帧的命令缓冲、图像、内存和围栏也能释放。

## 锁定构建

Mesa 来自 deckard-mesa 的 `8aa73b4b194d3bb14a617e0f4976057a2436128c`。源归档、被修改的输入文件、补丁、交叉工具链、动态依赖和两次 ARM64 产物哈希可独立核对。[构建锁](lock.json)

下面的目录均由调用方提供。使用已有的相同 Mesa 交叉 Meson 构建目录时，从 `ninja` 一行开始。新建目录时沿用锁定的 ARM64 sysroot、native/cross Meson 文件和 Turnip 构建参数。该工具在新的输出目录内复制和打补丁，使用 Meson 已锁定的实际编译及链接参数。

```sh
meson setup "$MESA_BUILD" "$MESA_SOURCE" \
  --cross-file "$MESA_CROSS_FILE" --native-file "$MESA_NATIVE_FILE" \
  --wrap-mode nodownload --buildtype release -Db_lto=false \
  -Dvulkan-drivers=freedreno -Dfreedreno-kmds=msm -Dvulkan-layers=screenshot \
  -Dplatforms=[] -Dgallium-drivers=[] -Dglx=disabled -Degl=disabled \
  -Dgles1=disabled -Dgles2=disabled -Dopengl=false -Dgbm=disabled \
  -Dllvm=disabled -Ddraw-use-llvm=false -Dgallium-va=disabled \
  -Dgallium-rusticl=false -Dvideo-codecs=[] -Dbuild-tests=false \
  -Dtools=[] -Dvalgrind=disabled -Dlibunwind=disabled
ninja -C "$MESA_BUILD" src/vulkan/screenshot-layer/libVkLayer_MESA_screenshot.so
./build-layer "$MESA_SOURCE" "$MESA_BUILD" "$LUMEN_BUILD_ROOT/panel-capture-rebuild"
```

## 连续九帧与末帧退出

使用含 ARM64 Weston、Xwayland、llvmpipe、Khronos validation 与模拟头显驱动的 L4 图形 initramfs。脚本只向新 initramfs 添加这一个测量层，启动独立显示会话，逐帧截图，在第九帧后立即退出并核对退出码、validation 和九个文件的 SHA-256。模拟姿态随时间变化，各次模拟的像素哈希独立记录。[图形镜像配方](../qemu-desktop.json)

```sh
./check-qemu "$ARM64_KERNEL" "$GRAPHICAL_INITRD_GZ" \
  "$LUMEN_BUILD_ROOT/panel-capture-rebuild/libVkLayer_MESA_screenshot.so" \
  "$LUMEN_BUILD_ROOT/panel-capture-qemu"
```

中间版漏写最后一张 PNG 并留下五个 Vulkan 子对象。最终版和公开配方的再次运行均写完九张，退出码 0，validation 0 错误、0 警告。实机面板的颜色、使用该层的实机退出和原始性能试验分别取自各自的运行。[中间版串口记录](qemu-capture-before.log) · [最终版串口记录](qemu-capture.log) · [公开配方复跑](qemu-reproduced.log)
