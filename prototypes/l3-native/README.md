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

`cadence-diagnosis.json` 记录已确认的上游调度预算问题。固定 3 ms 预算短于实测约 6.9 ms GPU 工作，最终目标大多跨两个刷新周期。后续 R3.2 实测改用了 GPU 完成反馈，相关结果见下节。

历史 SteamVR 额外一条 layout 诊断仍待归属。新诊断版本为 validation 错误保留 Rust 调用栈；复跑只得到已知 44 条运行时错误、0 警告，未复现该条 01197，不能由对象名推定责任。

实机原始包在私有构建盘的 `$LUMEN_BUILD_ROOT/l3-native/raw/`。各样本记录原始包名与哈希。包内包含真实部署环境和完整运行日志，公开摘要采用字段白名单。

上一版设备的退出与 UKUI 恢复记录见 `final-handoff.json`。VR700 R3.2 的开机基线是 `xr-vr700.service` 和 `xr-vr700-tracking.service`。进入系统后，执行本目录的 `sh r32-status.sh` 可读取其运行状态与当前头追、手柄位姿 socket 的存在状态。[R3.2 会话交接记录](r32-handoff.json)

## VR700 R3.2 合成与显示测量

单次融合畸变和 timewarp 的 Vulkan 时间戳、派发数及两种眼缓冲对照见 [逐帧派发摘要](profile-comparison.json)。[显示能力](physical-display.json) 记录 Turnip 的 FIFO、present ID/wait 与独立 DRM CRTC 时间戳。比较应用产帧、合成器锁存和面板刷新时分别使用 Monado session、used 和 CRTC 序列。present ID 完成时刻取两次轮询之间的区间。

双图像、匹配分辨率移窗时，5,225 个 Vulkan first-pixel 线程观测时刻与最近 DRM vblank 边沿的绝对相位差 P50/P95/P99 为 24/71/196 µs。该比较度量两个事件流的相位，单帧是否完成另外读取 present ID。

按相同每眼 1552×1628、320×240 静止客户窗口执行的三段资源测量见 [SteamVR / 原生 / SteamVR](same-size-aba.json)。`per-frame/*-timing.json` 给出原生应用去重帧数、锁存间隔及 WSI 观测。每段 `*-resources.json` 保留各 DRM 客户的计数端点、GPU 温度曲线、净放电和外部输入；同段 `*-display.ndjson.gz` 保留 CRTC 时刻与可用的 OpenVR 帧记录。该次双图像 Files 活动段只记录 shell 与运行时。三图像默认分辨率的 Files 活动段另行采集了窗口生产者的 DRM 计数。两套运行时提供的帧时钟不同。三段吞吐与热态差异见对应测量记录。

原始文件保存在私有 `$LUMEN_BUILD_ROOT/l3-cadence-board/raw`。在本目录用以下命令从同一采样窗重新导出数值，目标目录需已存在。

```sh
python3 resource-window.py "$LUMEN_BUILD_ROOT/l3-cadence-board/raw/baseline-before.tgz" motion ./per-frame --steam
python3 resource-window.py "$LUMEN_BUILD_ROOT/l3-cadence-board/raw/final-matched.tgz" motion ./per-frame
python3 resource-window.py "$LUMEN_BUILD_ROOT/l3-cadence-board/raw/baseline-after.tgz" motion ./per-frame --steam
```

三图像相位修正候选的三段采样使用同一每眼分辨率 1552×1628 和一个 320×240 的静止客户窗口。每段先用 90 秒按正弦轨迹发出 150 次位移，静置 30 秒，然后在 60 秒正式窗内按相同的 600 ms 间隔执行 100 次位移。采样期间记录上下 GPU 温度、时钟以及客户内容提交计数。对照每段的完整温度曲线、每秒 GPU 时间和原生应用新帧数判定热态和有效吞吐。SteamVR 的 OpenVR 帧编号与原生 present ID 各自在所属运行时内计数。

```sh
raw="$LUMEN_BUILD_ROOT/l3-cadence-board/raw"
python3 resource-window.py "$raw/therm-a1.tgz" motion ./per-frame --steam
python3 resource-window.py "$raw/therm-b.tgz" motion ./per-frame
python3 resource-window.py "$raw/therm-a2.tgz" motion ./per-frame --steam
```

逐帧的 `submit_ns` 来自调用 `vkQueueSubmit` 前的主机单调时钟。实机 GPU 时间戳查询支持计算派发耗时，两个 FIFO 试验均未得到 GPU 与主机的时钟标定。利用每个 present ID 的完成区间、独立 CRTC 序列和 FIFO 顺序可以确定提交对应的候选显示边沿。面板像素实际发光时刻仍需光学测量。[顺序约束及完整窗口](fifo-ordered-presentation.json)

R3.2 的输入来源、驱动版本和预测时间上界见 [VR700 输入记录](vr700-input.json)。默认应用映射见 [实机冒烟](desktop-apps-first.json)，Polkit 的 seat0 挑战与拒绝证据见 [ARM64 来宾记录](polkit-challenge.public.json)。

最小双眼投影程序使用同一张静态 400×300 sRGB 交换链图像，两眼分别按 `xrLocateViews` 返回的姿态和 FOV 提交。程序先将图像写成确定颜色，再提交 1,200 帧。可在目标 SDK 中编译以下三个测量工具。在已由仲裁器取得显示所有权的私有原生会话中运行，沿用该会话的 `XR_RUNTIME_JSON` 与 `XDG_RUNTIME_DIR`。运行 `crtc-events` 的账户需能读当前 DRM 显示节点。

```sh
$CC -std=c11 -O2 -Wall -Wextra -Werror minimal-projection.c -lopenxr_loader -lvulkan -o minimal-projection
$CC -O2 -Wall -Wextra -Werror display-modes.c -lvulkan -o display-modes
$CC -O2 -Wall -Wextra -Werror crtc-events.c $(pkg-config --cflags --libs libdrm) -o crtc-events
./display-modes
./crtc-events "$DRM_CARD" 30 > crtc.ndjson &
observer=$!
./minimal-projection > projection.log 2>&1
wait "$observer"
```

在同一隔离会话运行 `./minimal-projection --layer-sequence` 可检查图形路径。程序只上传一次静态图集。左眼取红色子矩形，右眼取绿色子矩形，蓝色子矩形用于双眼可见的 Quad，图集间隙为品红。先提交 400 帧投影，再提交 400 帧投影加 Quad，最后提交 400 帧空图层。按服务端实际记录的 `mesh_projection`、`squash_eye`、`mesh_after_layers` 与 `clear` 核对 GPU 工作，并分别检查两端的 Vulkan 校验计数。[主机逐眼回读与 GPU 时间戳](graphics-host-layers.json)

按实际负载窗口运行 `python3 graphics-pass-times.py service.log passes.ndjson.gz --bench bench.json` 可导出每帧的完整 GPU 时间与各 pass 的时间戳区间。省略 `--bench` 会导出整个会话。

在支持 u_trace 的 Turnip 版本上，将 `capture` 指向已创建的本次采集目录，在单独的服务进程中设置 `MESA_GPU_TRACES=print_json` 和 `MESA_GPU_TRACEFILE="$capture/turnip.json"`。运行上述客户端并正常退出服务后，按实际呈现尺寸匹配同一 render pass 的开始与结束事件。`ubwc` 逐附件标明是否启用压缩，`tiledRender` 标明该 pass 选择 GMEM 还是系统内存。性能采样另起会话。

原始 `epoch-2` 和 `epoch-3` 冷启动测试只初始化了静态交换链布局，逐帧记录适用于调度测量。它们分别以 89.81 与 89.88 Hz 提交。帧标志和应用回调时刻保存在 `per-frame/*-projection.ndjson.gz`；对应的 `*-timing.json` 给出独立的系统锁存时间及完成的 present ID。

最终发行二进制的实机记录和实验版本按精确源码区分。[发行产物](release-artifacts.json)对应 1,200 帧[最小投影](release-min-client.json)及[五轮切换和手柄窗口](release-handoffs.json)。这两个原始包分别为 `$LUMEN_BUILD_ROOT/l3-two-replay/raw/fc.tgz` 与 `fw.tgz`。独立调度试验在同一目录的 `pk.tgz`。完整停止后的系统服务、双眼首帧及追踪首包见[最终交接](r32-handoff.json)。测试专用后继提交只同步了 Vulkan 单测调用的设备能力参数，与实机发行版本的生产源码树相同。[ARM64 回归清单](release-arm-suite.json)

## MIX 图形网格与同刷新率对照

MIX 在独占 Direct KMS 会话内运行 `display-modes`，枚举到 1920×3664 的模式 0（72.000 Hz）和模式 1（89.985 Hz）。原系统的 SteamVR 实际采用模式 0。原生 72 Hz 对照在该会话设置 `XRT_COMPOSITOR_DESIRED_MODE=0`、`XRT_COMPOSITOR_SCALE_PERCENTAGE=94`，以 `xr-shell --view-scale 0.88939262` 启动同一 Shell。SteamVR 使用其原设置与 `--view-scale 1`。每段按两条 `XR_EYE` 记录复核眼缓冲为 1532×1604，按 CRTC 事件复核实际扫描速率。

三段均在同一静态 320×240 窗口预热 90 秒，静置 30 秒，再在 60 秒内按 0.6 秒间隔移动 100 次。Steam 段运行 `lumen-bench CONFIG.json`，原生段运行 `lumen-bench --resources-only CONFIG.json` 并记录 Monado 帧序列。原系统桌面通过已有 foreground yield 接口让出前台，原生候选通过会话管理器取得和归还显示。对照采样采用相同的 bench ELF，部署哈希见报告。扣除各进程共享的 DRM 客户后分别统计 GPU。此板实测外部输入功率为空，负载期间记录电池净放电。Steam 的 OpenVR 帧索引和原生的应用帧 ID 各自独立计数。

用以下命令在本目录复核各窗口的资源、温度与显示时间戳。服务端 `graphics-pass-times.py` 和 `metrics-summary.py` 分别重建 GPU 与应用帧时间。A 段的 `ma2`、`ma3` 是同 72 Hz 的前后基线。按同一时钟执行的 `mb` 是原生 90 Hz 的独立样本。[各段参数、原始包摘要及逐帧记录](mix-graphics-motion-aba.json)

```sh
raw="$LUMEN_BUILD_ROOT/l3-gfx-board/raw"
python3 resource-window.py "$raw/mix-ma2.tgz" motion ./per-frame --steam
python3 resource-window.py "$raw/mix-m72.tgz" motion ./per-frame
python3 resource-window.py "$raw/mix-ma3.tgz" motion ./per-frame --steam

python3 resource-window.py "$raw/mix-sa1.tgz" motion ./per-frame --steam
python3 resource-window.py "$raw/mix-sb.tgz" motion ./per-frame
python3 resource-window.py "$raw/mix-sa2.tgz" motion ./per-frame --steam
```

第二组命令使用正式压缩中间附件的发布版。两次 Steam 基线的代号为 `sa1`、`sa2`，同 72 Hz 的原生段为 `sb`。[运行时精确源码与完整对照](mix-final-motion-aba.json)

## 30 秒头姿采集

在锁定的 xr-monado 构建目录执行 `cmake --build "$MONADO_BUILD" --target qiyu-pose-observe`。将 `src/xrt/targets/common/qiyu-pose-observe` 和本目录的 `capture-head-motion.py` 放入头显的隔离测试目录。在原生会话所属用户的环境中运行，沿用该会话的 `XR_DEVICE`、`A081_BRINGUP`、`A081_QVR_POSE_PROFILE` 和 `A081_QVR_TRACKING_SOCKET`。从当前已选显示模式读取周期；VR700 的 89.985 Hz 模式对应 11,112,963 ns。

有操作者准备好快速左右转头并急停时执行一次。输出目录必须为新目录。

```sh
python3 capture-head-motion.py ./qiyu-pose-observe 11112963 ./turn-stop-sample
```

`queries.csv` 保存同一传感器时刻的原始与预测朝向，`observer.log` 记录配对时样本改变与追踪失效次数。`residuals.csv` 将每次预测与目标时刻两侧的真实 OEM 测量按最短弧插值对齐，逐行给出角速度、样龄、预测误差和保持上一测量值的误差。`summary.json` 汇总分位数。原始姿态留在私有构建盘，佩戴确认单独记录。
