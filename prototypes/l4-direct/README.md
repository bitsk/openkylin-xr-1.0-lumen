# MIX 上的 Vultra-Direct

`xr-session desktop` 的隔离 profile 使用 `xr-direct-desktop.v1` 启动 `xr-shell-direct` 和 `xr-window-server`。直显进程从进程内 Monado 驱动获得双眼视图，把 WM 的场景直接写入三图 FIFO 的 sRGB 显示附件。两组渲染资源分别由提交围栏回收，显示图像由 presentation fence 单独回收。可在 profile 的直显进程参数中使用 `--fifo-priority N`，日志记录内核是否授予该线程实时优先级。

## 三色直采验收

每眼的红、绿、蓝校正光线独立命中表面、天空或光学黑边。窗口在各自的 UV 上直接采样原始内容，每条光线最多读取三个窗口。以下记录包含实际 GPU 读回和对应的软件版本。

- MIX、Intel 和 llvmpipe 的透明叠窗、采样顺序、两眼原图及分通道 MTF 见[色度与分辨率实测](rgb-alpha-readback.md)。
- 图形模块与正式 ARM64 ELF 的逐字节核对见[采样控制流](optical-sampling.md)。宿主、QEMU、独立断网制包与多窗读回见[构建记录](rgb-build-readback.json)。
- 独立 Wayland 窗口的构建和实机命令见[生产窗口验证](wayland-alpha-acceptance.md)。MIX 的[双眼 KMS 原图与取色](mix-rgbp2-alpha.json)、[逐帧 Turnip Pass 与图像创建](mix-opt-live-trace.json)、[五轮 FD 与缓冲归还](mix-optc-close.json)均记录实际映射的 ELF。旧截图层的误差和一次组合观测工具导致的设备丢失见[独立诊断记录](mix-rgb-instrumentation.json)。

MIX 的直显目标报告三张 1920×3664 sRGB 图像、两个在飞槽和 16 倍各向异性上限。四个独立的 QCOM_COMPRESSED 案例中，对同一校准眼图执行全眼与分区着色，八张整眼读回逐字节相同。[MIX 分区实测](mix-window-sky-readback.json) · [从真实 WM 移窗到光学边缘的复算](host-window-move-replay.json)

## 直显组件版本

| 组件 | 本地分支 | 提交 |
|---|---|---|
| xr-shell | `lumen/l4-direct-kms`、`lumen/l4-raycast-warp` | `b9e3f4b612218bbd370663744083f4dbf1a02564` |
| xr-monado | `lumen/l4-direct-kms`、`lumen/l4-scan-phase` | `4f107103ca6baa4df28d85c0bdc3f896bb6ca351` |
| xr-session-manager | `lumen/l4-direct-kms` | `3690ffe3c997aacc3cca831544e36c0cd82ab832` |
| xr-monado 显示图像就绪后的姿态调度实验 | `lumen/l4-fifo-ready-pose` | `bcfecffa842a912d1df446920c64c39140aee015` |
| xr-monado 呈现相位实验 | `lumen/l4-present-phase` | `0d0ad69c07b5ebadc6c56227e5d82e185b98ddc5` |
| Mesa 宿主 X11 WSI 诊断 | `lumen/l4-host-mesa-wsi` | `74e4023dd4f22eff432291d06487b7f942d551e2` |
| xr-shell 单窗与天空分区及移窗回放 | `lumen/l4-single-sky-regions` | `1d3f0cc6da4c46f8b55aa3c7fec9962f0aa7af71` |

实机复验所用的进程参数、预热时间、100 次窗口位移轨迹、2,426 次 Files 内容变化和主题控制命令见[实机配方](board-verification.md)。着色器、观测工具、图卡和压缩逐帧记录的版本分别随各项读回归档。

## 构建与复验

使用与 L1/L2 相同的离线 Cargo 源缓存。各分支交替复用 NVMe 上唯一的 target。切换源码树时，仅清理接口或构建脚本已改变的本地 crate，外部依赖继续复用。下列命令中的 `SHELL_TREE` 是 L4 xr-shell 工作树，其相邻 `xr-spatial-kit` 来自 L1 的锁定版本。

```sh
export CARGO_HOME="$LUMEN_BUILD_ROOT/cargo-home"
export CARGO_TARGET_DIR="$LUMEN_BUILD_ROOT/target"
export GLSLANG_VALIDATOR="$LUMEN_BUILD_ROOT/host/bin/glslangValidator"
export RUSTFLAGS="-D warnings"
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc
cargo test --manifest-path "$SHELL_TREE/Cargo.toml" --workspace --offline --locked
cargo build --manifest-path "$SHELL_TREE/Cargo.toml" --workspace --release --offline --locked --target aarch64-unknown-linux-gnu
```

`build-direct-deb` 将指定提交与配套 sysroot 带入断网构建命名空间。两次使用独立空 target 目录生成的 ARM64 包、包依赖和 ARM64 全系统测试结果见[构建验收](build-acceptance.json)。独立的 `xr-monado-direct` 由 Monado 的 `VultraDirect` 分包提供。[原生显示与围栏验证](native-provider.json)

```sh
./build-direct-deb "$SHELL_TREE" "$SPATIAL_KIT_TREE" "$TARGET_SYSROOT" "$TARGET_SHLIBS" "$LUMEN_BUILD_ROOT/l4-package-first"
./build-direct-deb "$SHELL_TREE" "$SPATIAL_KIT_TREE" "$TARGET_SYSROOT" "$TARGET_SHLIBS" "$LUMEN_BUILD_ROOT/l4-package-second"
```

在已锁定的 ARM64 CMake 构建目录上复现配套直显库的独立软件包，可运行

```sh
./build-monado-direct-deb "$MONADO_TREE" "$MONADO_ARM_BUILD" "$TARGET_SHLIBS" "$OUTPUT_DIR" "$TARGET_LIBRARY_DIR" "$VULKAN_LIBRARY_DIR"
```

以下为共同绿色 UV 版本的历史光学基线。当前验收要求三色独立求交与读回。

同一张终端和细线图用于两条硬件路径。图像、测量脚本和 MTF 定义见[光学复测说明](optical-readback.md)。`check-panel-geometry` 将 Intel 与 llvmpipe 的真实 Vulkan 回读逐像素对照 WM 拾取。核对的是共同绿色光线的 UV。独立的红蓝误差按参考眼图像素计。[宿主与 ARM64 回读](host-gpu-checks.json) · [共用 UV 的色差](chromatic-mix.json)

发布 ARM64 ELF 内的八个 SPIR-V 模块已与编译输入逐字节对应。每片元窗口读取上限、独立全景取色条件以及零逐像素光学 LUT 的证据见[直显光学校正与采样核验](optical-sampling.md)。

```sh
./check-panel-geometry "$SHELL_TREE" "$CALIBRATED_MESH_PREFIX"
python3 check-plane-sampling.py "$SHELL_TREE" "$CALIBRATED_MESH_PREFIX"
python3 check-qemu-optics.py "$ARM_KERNEL" "$ARM_GRAPHICS_ROOT" "$ARM_READBACK" "$SHADER_DIR" "$CALIBRATED_MESH_PREFIX"
```

QEMU 全系统使用同批 ARM64 llvmpipe 和验证层。校准网格从对应 Monado 版本导出，shader 目录包含 L3 spatial/mesh 与 L4 raycast 两组 SPIR-V。实机导入的 DMA-BUF 由生产者提供单一 mip 层。SHM 与全景图有独立的 mip 链。片元使用实际 UV 梯度；远距运动文字的闪烁仍需佩戴验收。

ARM64 全系统也实际启动了单进程桌面。QEMU 的显示库启用 `XRT_HAVE_XCB=ON` 和 `XRT_BUILD_DRIVER_SIMULATED=ON`，真实 KMS 包保留板机配置。将 [guest init](qemu-desktop-init) 安装为图形 initramfs 的 `init`，其中包含 ARM64 的 Weston、Xwayland、xkbcomp/XKB 数据、llvmpipe、Khronos 层、直显 ELF 与配套库、Wayland 服务和静态窗口。该测试用模拟姿态渲染了映射窗口，关闭后回收一份缓冲。[全系统桌面验证](qemu-desktop.json)

```sh
./run-arm64-workload "$ARM_KERNEL_PACKAGE" "$LUMEN_BUILD_ROOT/l2-vm/initrd.gz" "$WORKLOAD_DIR"
```

工作负载目录包含 ARM64 二进制和入口文件 `run`。共享 initrd 只读复用，脚本在 NVMe 热区创建临时只读工作负载卷，以 `-snapshot` 引导来宾并于结束时移除临时文件。

## 实机数据

第二阶段分别归档了全景与活跃 Files 的同机图形 A/B、控件图集的性能回退和有效移窗、QSP1 与 Files 的五轮安全混排、第三方 OpenXR 投影的显示与进程生命周期。每个会话使用它实际加载的 ELF 和运行时 SHA。[图形 A/B](phase2/mix-graphics-ab.md) · [追加图形验证](phase2/mix-graphics-followups.json) · [透视与 Files](phase2/mix-qsp1-device.json) · [OpenXR 生命周期](phase2/mix-native-external-sync.json) · [设备交还](phase2/mix-final-handoff.json)

[实机命令与采集口径](board-verification.md)记录完整 profile、同频预热配方、逐帧 present ID、Khronos 回调与退出后的资源和原会话交还。每个汇总文件均指向本目录的脱敏原始数据。

- [同机黑底移窗 A/B/A](mix-motion-aba.json) 与[完整晴空单窗](mix-m5-motion.json)保留两种可见内容的实际成本。
- [最终直显库的 Files 与四个静态主题区间](mix-f4-ubwc.json)记录实际呈现、2,426 次客户端内容更新和 2,428 次缓冲释放。独立主题区间分别核对窗口重绘、窗口纹理与天空纹理上传。
- [147 表面多窗实测](mix-multiscene-comparison.json)按照相同 GPU 频率、温度、可见表面及 draw 数比较着色器。[单通道追踪](mix-t6-trace.json)与[图像创建清单](mix-image-inventory.json)分别核对 GPU 绘制与图像分配。局部 12 个候选面的预算、透视/投影图层所有权与透明叠窗的能力范围见[场景来源](scene-inputs.md)。

对两套桌面使用同一种线性插值算法复算 P50/P95/P99，可运行 `python3 compare-latches.py raw/l3a-latches.jsonl.gz raw/m6-frames.jsonl.gz raw/l3b-latches.jsonl.gz`。原生 Monado 工具自身的上取整分位数仍留在各段原始汇总内。

[连续 30 分钟的全景会话](mix-endurance.json)提供 CRTC、逐帧跟踪、资源释放和原系统交还记录。实际面板附件的[左右眼边缘对比度](mix-final-optical-readback.json)和[平面与柱面的逐像素拾取误差](mix-geometry-readback.json)有各自的测量口径。
