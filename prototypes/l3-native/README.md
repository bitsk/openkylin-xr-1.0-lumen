# L3 原生运行时与交接实测

原生运行时通过会话内的 `XR_RUNTIME_JSON` 选择。设备驱动连接现有 `xr-device-io` / head tracking 的只读 pose socket。父仲裁器持有唯一 tracking 服务，按客户端、窗口服务、Monado 的顺序排空图形进程后启动 SteamVR 图形服务，应用结束再恢复原生桌面。

## 原生运行入口

下列变量取自隔离部署的设备 profile，在独立终端分别启动服务与客户端。`RUN` 由会话用户拥有，权限 0700。服务与所有原生客户端使用相同的运行目录。KMS 节点与 Vulkan display 索引来自设备 profile 和输出枚举，本次 VR700 的 display 索引为 0。

```sh
export XDG_RUNTIME_DIR="$RUN"
export XR_RUNTIME_JSON="$NATIVE_PREFIX/usr/share/openxr/1/openxr_monado.json"
export LD_LIBRARY_PATH="$NATIVE_LIB_DIR"
export VK_DRIVER_FILES="$NATIVE_SYSTEM_ICD"
export TU_A081_KMS_DEVICE="$KMS_NODE"
export XRT_COMPOSITOR_FORCE_VK_DISPLAY="$VK_DISPLAY_INDEX"
export VK_LAYER_PATH="$PRIVATE_LAYER_DIR"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export XR_DEVICE="$DEVICE_ID"
export A081_BRINGUP=1 A081_QVR_POSE_PROFILE=android-portrait-v1
export A081_QVR_TRACKING_SOCKET="$HEAD_POSE_SOCKET"
export XRT_METRICS_FILE="$RUN/native.pb"
"$NATIVE_PREFIX/usr/bin/monado-service"
```

在同一环境中的组件入口如下。系统服务实际负责跟踪所有权、进程用户和日志，构建或安装软件包本身没有启动副作用。

```sh
mkdir -m 700 "$RUN/xr-desktop"
xr-shell --components --validation --seconds 0 --component-socket "$RUN/xr-desktop/shell.sock"
xr-window-server --shell-socket "$RUN/xr-desktop/shell.sock" --socket-name lumen-wayland
WAYLAND_DISPLAY=lumen-wayland xr-files --window "$EMPTY_TEST_DIRECTORY"
```

在目标运行环境执行资源探针，配置中的 `gpu_pids` 指向实际 Shell、Monado 与客户端进程，`observer_pid=0`、`history_log=""`。

```sh
lumen-bench --resources-only "$RUN/native-resource-config.json" > "$RUN/native-resources.json"
python3 prototypes/l3-native/metrics-summary.py "$MONADO_WORKTREE" "$RUN/native.pb" \
  --resources "$RUN/native-resources.json"
```

数值白名单逐帧原始记录见 `per-frame/index.json` 与相邻 `NDJSON.gz`，文件保留原始 frame ID 与单调时间，压缩头 mtime 固定为零。可用相同资源窗口重新导出。

```sh
python3 prototypes/l3-native/metrics-summary.py "$MONADO_WORKTREE" "$RUN/native.pb" \
  --resources "$RUN/native-resources.json" \
  --frames "$LUMEN_BUILD_ROOT/native-frames.ndjson.gz"
```

解析器从锁定工作树的 `monado_metrics.pb.h` 取得协议。本次解析器环境为 Python 3.10.6、protobuf 6.33.5。资源采集使用 DRM GPU 累计时间和运行期间的功率积分。服务 target period、应用提交、系统 latch 与实际 present 分别记录；缺少 present 回报时字段为 null。

## 图形交接入口

```sh
python3 "$SESSION_STAGE/src/desktop_session.py" --profile "$NATIVE_DESKTOP_PROFILE"
```

隔离部署直接运行候选源码；安装候选包后的同一入口为 `xr-session desktop --profile "$NATIVE_DESKTOP_PROFILE"`。

profile 使用 `xr-native-desktop.v1`，配置项及控制 socket 见 `xr-session-manager` 的 README。`tracking_profile` 指定隔离硬件 profile，`shared_units` 指定同一追踪单元，`native.children` 配置 Monado、Shell、Wayland 和实际场景端。SteamVR 使用 `scene.mode=application` 的完整硬件 profile，`steamvr.units` 指定独立图形单元。每轮图形启动生成新的目录，保存其 registry、设置及日志；父会话的跟踪 PID 与原始采集目录持续保留。

`native_ready` 表示进程和 socket 已就绪。窗口可先 Map，收到有效双眼头姿后才完成 view-relative placement。自动布局验收需要另外确认实际帧和窗口定位；收到一包 240 字节跟踪数据本身不证明双眼姿态有效。过早发出的布局请求会明确拒绝，本轮首次过早请求的日志保留在原始包中。

客户端向父控制 socket 发送 `SOCK_SEQPACKET` JSON。

```json
{"op":"launch","argv":["/usr/bin/openvr-application"]}
```

`game-scene.cpp` 是验收使用的实际 OpenVR Vulkan Scene。它创建并填充真实 VkImage，执行 48 次双眼 Submit 与头姿读取，在 `VR_Shutdown` 前完成 Vulkan 队列工作。构建使用 OpenVR SDK 提交 `ff87f683f41fe26cc9353dd9d9d7028357fd8e1a`。

```sh
aarch64-linux-gnu-g++ -std=c++17 -O2 -Wall -Wextra -Werror \
  -I"$OPENVR_SDK/headers" prototypes/l3-native/game-scene.cpp \
  -L"$OPENVR_SDK/lib/linuxarm64" -lopenvr_api "$SYSROOT/usr/lib/libvulkan.so.1.4.309" \
  -Wl,-rpath,"$STEAMVR_ROOT/bin/linuxarm64" \
  -o "$LUMEN_BUILD_ROOT/game-scene"
```

Xwayland 的通过路径显式使用 Zink/Turnip。以下 GLX 客户端连接同一隔离 provider 的 X11 display，执行 120 帧颜色与缩放回归。未指定 Zink 的 FD650 路径仍按缺少 acquire timeline 明确失败。

```sh
TARGET_LIBDIR="$TARGET_ROOTFS/usr/lib/aarch64-linux-gnu"
aarch64-linux-gnu-gcc -O0 -Wall -Wextra -Werror \
  prototypes/l3-native/glx-window.c "$TARGET_LIBDIR/libGL.so.1" \
  "$TARGET_LIBDIR/libX11.so.6" -Wl,-rpath-link,"$TARGET_LIBDIR" \
  -o "$LUMEN_BUILD_ROOT/glx-window"

MESA_LOADER_DRIVER_OVERRIDE=zink GALLIUM_DRIVER=zink \
  DISPLAY="$PRIVATE_X_DISPLAY" glx-window
```

## 证据范围

- `five-handoffs.json` 记录五轮切换、每轮退出与最后一次活体 FD 盘点；`final-motion.json` 和 `present-fence-motion-window.json` 对应最终源码的 60 秒窗口。
- `pose-source.json` 登记单位、轴变换、两种运行时的独立预测责任及厂商标称刚体外参来源。`pose-sample.json` 与 `motion-pose.json` 是实际只读采样，最高角速度仍低于 2°/s。
- `native-performance.json` 保留默认每眼 2564×2688 和单独匹配到 1552×1628 的原生样本，以及既有 SteamVR 参照、CPU 和功率数据。
- `xwayland-glx.json` 包含 120 帧 Zink/Turnip、resize、timeline 对点、后续原生窗口和 FD 盘点。`xwayland-package.log` 登记双路径重建及目标 ABI。
- `appliance-draft.json` 是离线镜像裁剪、PAM 单元及 ScreenSaver 实际 logind 生命周期测试。实机 PAM 与物理 Polkit 网关继续列为待验。

最终源与产物摘要见 `artifacts.json`、`session-package.json` 和 `openvr-sdk.json`。公开 OpenVR fixture 格式整理后重新以 ARM64 严格警告编译，ELF SHA-256 与实机已运行版本相同。

`wsi-fence-resize.json` 单独记录真实主机 WSI 缩放验证。交换链信号量按图像持有，目标重建和退出等待 acquire/submit/present 完成；缺少所需 WSI feature 的目标明确报错。`frame-fence-performance.json` 记录第一版 frame fence 在 VR700 的独立复测，未显示 GPU 时间改善。最终源的验证与功耗不能用早期样本替代。九段公开逐帧数据共 61,788 条。

`cadence-diagnosis.json` 记录已确认的上游调度预算问题。固定 3 ms 预算短于实测约 6.9 ms GPU 工作，最终目标大多跨两个刷新周期。该项需要完成反馈驱动的调度修复，等吞吐性能门禁保持未通过。

历史 SteamVR 额外一条 layout 诊断仍待归属。新诊断版本为 validation 错误保留 Rust 调用栈；复跑只得到已知 44 条运行时错误、0 警告，未复现该条 01197，不能由对象名推定责任。

实机原始包在私有构建盘的 `$LUMEN_BUILD_ROOT/l3-native/raw/`。各样本记录原始包名与哈希。包内包含真实部署环境和完整运行日志，公开摘要采用字段白名单。

最终退出与系统恢复见 `final-handoff.json`。自动验收后已退出全部试验 XR 图形/追踪进程、恢复原 UKUI/传感器服务，并停止本轮私有 HTTP 服务。未修改系统默认 runtime、开机会话或启动分区。
