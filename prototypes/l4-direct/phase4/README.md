# Phase 4 单遍直显验收

单颜色附件、QSP1 融合和 Files 重启的后续实测见[轻量收口](closeout/README.md)。下表保留 D16 基线。

MIX 的最终性能轮、Turnip 追踪轮共用 `xr-shell` 的 `3ace2ba84462b9a747b91133946931bc7280acfc` 与 `xr-monado` 的 `a40afec737d822ca1dd6ab379e57e95648145dd4`。两个组件的分支均为 `lumen/l4-multidraw`。KMS 全屏目标为 1920×3664。每个场景在独立会话运行，实测频点为 587 MHz。工作负载 JSON 登记加载的 ELF、频率、可用的 GPU 温度样本、生产者更新、CRTC、呈现及退场。逐帧 CSV 使用相对锁存时间，`presented` 来自呈现确认，`gpu_ns` 来自 GPU 时间戳。物理 CRTC 持续扫描同一画面时也会递增。[工作负载](mix-workloads.json) · [构建、ELF 与对照试验](build-and-experiments.json)

| MIX 工作负载 | Phase 3 同场景 | Phase 4 | 目标 |
| --- | --- | --- | --- |
| 1600×900 全视口 Files | 77.07 Hz，GPU P50 12.62 ms | 73.08 Hz，13.02 ms，latch P99 23.32 ms | 90 Hz，GPU <10.5 ms |
| 全视口 Files 上的首次全景淡出 | 15.71–15.78 ms | 前六帧 15.94、15.95、14.91、15.96、15.95、14.89 ms，窗口和天空均 0 字节新增上传 | 各帧 <10 ms |
| 两窗、三岛、应用库与键盘，27 面 | 27.96 Hz，35.74 ms | 38.40 Hz，25.12 ms，461/461 帧单 Pass 并确认呈现 | <14 ms |
| QSP1 与 Files，72 Hz 扫描 | 71.07–71.61 Hz，latch P99 17.48–19.90 ms | 70.88–71.50 Hz，17.31–20.07 ms | P99 <13.89 ms |
| QSP1 与 Files，90 Hz 扫描 | 80.07–81.84 Hz，latch P99 22.60–24.38 ms | 77.20–83.91 Hz，22.73–23.91 ms | ≥89.5 Hz |
| 第三方 OpenXR 深度和透明层与活跃 Files | 短测 28.94 Hz、34.45 ms，前一长测候选 26.04 Hz、39.13 ms | 62.02 秒，66.49 Hz，混合帧 GPU P50 14.95 ms，确认 4,110 个混合帧 | ≥60 秒、≥1,000 帧；72 Hz 预算 <13.89 ms |

QSP1 表中范围来自各模式的四段自然运行区间。首轮另外包含一次约 420 ms 的快照封锁。72／90 Hz 下，封锁后 119.99／115.00 ms 相机背景熄灭，解锁后 38.67／26.66 ms 恢复。熔断依据是双目样本年龄，包含封锁前已流逝的时间。采样区间中显示的最老双目年龄分别为 141.83／144.21 ms。两档各完成五次开关，关闭后读锁释放、快照写入停止，普通应用无法读取相机。OpenXR 自然退出返回 0，另一客户端被 SIGKILL 后 Wayland 窗口重开并收到首帧。自然退出双端 validation 0/0，强杀前客户端诊断为零。退场后会话进程、套接字、进程持有的 DMA-BUF、FastRPC 和 CDSP 引用归零。全局内核引用计数不在本次测量范围内。

同一进程中另外进行了五轮 Files 正常关窗。每轮 shell 的 FD 从打开时 22 个回到基线 17 个，provider 各类 FD 也回到基线。紧跟 GetSnapshot 取样可观察到多一个 socket，500 ms 后已关闭。单独向 Files 发送 SIGTERM 后同会话重启，第二个实例在旧控制 socket 上得到 ECONNREFUSED。该应用异常重启项仍开放。[逐类 FD 和异常重启记录](mix-fd-cycles.json)

## 几何、深度与光学

有限柱面弧段的包含与分离测试消除了可判序的相交组。侧边缩放把手与邻面仍可能真实互穿，继续逐色判深度。使用各表面的保守校准瓦片边界后，复杂桌面的双眼提交为 82–93 draws、314,762–340,700 个索引。近到远的实心核使用独立硬件 sRGB 采样、常量深度、LESS 和无混合写入。远到近的透明层使用只读深度与逐色双源预乘。

AR24 允许窗口内部任意纹素或孔洞透明。现有 Files 提交携带预乘颜色，未提供可覆盖完整各向异性采样足迹的不透明区域证明。矩形内缩能证明三色射线都落在几何内部，不能证明所取纹素的 Alpha。试验中逐色取 Alpha 再重绘整个 AR24 窗使 GPU P50 增至 19.74 ms、帧率降至 44.26 Hz。该路径已移除。实际提交只有来源保证不透明的表面进入硬件 sRGB 实心核。为任意 AR24 跳过软件线性化还须验证过滤次序，硬件 sRGB 在插值前解码，而编码域预乘输入的既有过滤在插值后解码。

MIX 的四个 QCOM_COMPRESSED 窗口光学用例及前后半透明层夹住实心核的用例，逐眼最大误差均为 1 码。桌面文字图卡逐字节相同，两眼中心绿色 MTF50 为 0.324225／0.325491 周期／面板像素。全景保留原等距柱状纹理，顶点经度使用两幅连续角度坐标，极区单独求值；片元无 atan/acos 指令。对逐片元角度参考，0.05、0.50、0.95、1.00 四个权重的每眼最大误差均为 1 码。

OpenXR 投影单独比较 LINEAR 和 16× 各向异性。两眼中心 MTF50 均保持 0.324225／0.325467，边缘高频砖纹因采样核改变，左右眼分别有 20,280／20,196 个像素差异超过 1 码，最大差 135／134。独立图卡采样一帧从 13.300 ms 变为 13.271 ms。混排的主要改动是将一个平面窗、一个带深度的立体投影与程序化天穹合在每眼一次绘制，减少重复区域处理与深度采样。桌面窗口继续使用 16× 各向异性。[MIX 逐眼结果](mix-optics.json) · [宿主 llvmpipe 逐眼结果](llvmpipe-optics.json)

## Turnip 时间分解

同一 ELF 的独立追踪轮以 Vulkan 时间戳测量每次 panel Pass，表内为中位数，单位 ms。GMEM 的 binning 与 tile draw IB 分别计时。加载／存回字节字段为 0／4 B 每像素，GMEM 路径只存回颜色。驱动对这些 Pass 报告的 `lrzStatus` 为 `DISABLED`，没有测得 LRZ 全效。sysmem 的 D16 访问流量也未被该字段直接计量。

| 场景 | sysmem Pass | GMEM Pass | GMEM binning | GMEM tile draw IB |
| --- | ---: | ---: | ---: | ---: |
| 27 面 | 21.06 | 28.56 | 0.73 | 27.70 |
| 全视口 Files | 12.55 | 15.04 | 0.21 | 14.38 |
| 淡出前六帧 | 17.94 | 16.73 | 0.20 | 16.44 |
| QSP1 双目新鲜且 Files 可见 | 11.67 | 14.22 | 0.49 | 13.62 |
| 已呈现 OpenXR + Files | 15.18 | 16.67 | 0.20 | 16.37 |

27 面的 sysmem 背景两眼合计 1.56 ms，最耗时的一组表面片元着色器合计 9.73 ms。QSP1 背景为 2.29 ms，Files 表面为 7.83 ms。OpenXR 与 Files 融合后两个眼 draw 合计 13.62 ms。上述数值为各自着色器在场帧的中位数。[逐 draw 时间与着色器摘要](mix-turnip-timestamps.json)

## 复现

使用统一 NVMe Cargo 缓存、目标目录、ARM64 编译器以及已锁定的 sysroot。组件按上述提交检出。以下命令在相应组件工作树运行，`LUMEN_ISLAND_FIXTURES` 指向本轮统一构建区内的临时输出目录。[统一离线缓存](../../README.md) · [MIX 隔离启动与交还流程](../board-verification.md)

```sh
RUSTFLAGS='-D warnings' cargo test --workspace --locked --offline
RUSTFLAGS='-D warnings' cargo test --locked --offline -p vultra-backend-direct export_island_readback_scenes -- --ignored
RUSTFLAGS='-D warnings' cargo build --release --locked --offline --target aarch64-unknown-linux-gnu --bin xr-shell-direct
```

用实际的 164×164 校准网格复现光学读回。以下两条在 Lumen 协调仓库运行，两个输出目录须尚未创建。`CXX`、`LDFLAGS`、`GLSLANG_VALIDATOR` 选择宿主或 ARM64 工具链。各套件中的 `readback.sh` 从套件目录运行。MIX 窗口用例传 `ubwc`，宿主传 `local`。全景套件从已安装的晴空全景与固定图卡重建输入，校准与源输入留在测试设备或热构建区。

```sh
python3 prototypes/l4-direct/phase4/prepare-optics.py "$XR_SHELL" "$MESH_PREFIX" "$OPTICS_KIT"
python3 prototypes/l4-direct/phase4/prepare-panorama.py "$XR_SHELL" "$MESH_PREFIX" "$QINGKONG_PNG" "$PANORAMA_KIT"
```

实机在 `xr-direct-desktop.v1` 隔离 profile 下运行 `xr-shell-direct --validation` 与 `xr-window-server`。全视口场景使用 `--single-window --panorama`、1600×900 Files、62 秒内 2,426 次视图更新与每 600 ms 一次主题切换。复杂桌面运行两个静态窗口、Dock、System UI，同时显示 launcher 和 keyboard。QSP1 在 72、90 Hz 各开关五次，使用 `--qsp1-config` 与 900×600 Files。混排加 `--openxr-clients`，使用隔离 `XR_RUNTIME_JSON`、`projection-depth --depth-alpha-sustained` 和每秒十次 Files 更新，随后强杀独立的短时客户端并重新映射 Wayland 窗。

分阶段复测只将 Turnip trace 环境传给直显进程。在 `TU_DEBUG=sysmem` 下记录 `render_pass,draw_ib_sysmem,draw`，在 `TU_DEBUG=gmem` 下记录 `render_pass,binning_ib,draw_ib_gmem`。逐 draw 报告包含相对起点、持续时间、索引数与片元着色器摘要。融合着色器中的投影、窗口与剩余天空共用一个 GPU 时间区间。分别用强制模式的时间评估同一场景，正常模式的吞吐来自第一张表。[Turnip 分阶段测量](mix-turnip-timestamps.json)

```sh
python3 prototypes/l4-direct/phase4/summarize-turnip.py "$COLLECTOR_TAR" "$FRAMES_CSV_GZ" "$OUT_JSON" --scene mixed
```

L4.2 与 L4.3 的实时预算仍开放。现有时间戳测出候选实现的成本，尚不足以给 Adreno 650 的物理极限下结论。L4.4 的真人佩戴、L4.5 的 WiVRn 接收端及 DP 眼镜实扫继续单独登记。L5 保持计划状态。[设备交还](mix-final-handoff.json) · [存储与仓库隔离](storage-and-isolation.json)
