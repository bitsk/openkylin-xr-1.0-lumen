# openKylin XR 1.0 自底向上全栈性能优化架构与实施蓝图（`L6.PERF1–L6.PERF4`）

本文档基于对当前 1.0 代码库的逐层源码审计，从 **SoC 硬件时钟/热控/中断 → 内核调度与 cgroups → Monado 帧时序与 GPU 抢占 → `Vultra-Direct` 渲染管线/GMEM/着色器/ATW → `HyperSpace-WM` / `xr-wayland` / Xwayland / 光栅化 / `xr-synapse` 数据面** 自底向上系统梳理全部真实性能瓶颈与量化优化路径。所有优化均遵循**零偷工减料、零画质糊化、零静默回退、A/B 同热稳态实测验证**四条铁律。

---

## 1. 全栈瓶颈审计总览（代码级实证）

| 层级 | 发现的真实瓶颈（源码证据） | 对佩戴帧率/延迟/功耗的影响 | 目标优化方向 |
| :--- | :--- | :--- | :--- |
| **L1 · 进程调度与核隔离** | 1. MIX 与 VR700 的 `desktop.json` 均未向 `xr-shell-direct` 传递 `--fifo`，直显主循环实际运行在普通 `SCHED_OTHER`；<br>2. `xr-realtime.slice` 未下发 `AllowedCPUs`（且 VR700 服务未挂接该 slice），`xr-window-server` / `fcitx5` / 2D 应用（LibreOffice/WPS/Firefox）与直显扫描线程同处一组争抢大核；<br>3. `xr-head-tracking` 与 Monado `VBlank Events` 线程无 `SCHED_FIFO`、无 `mlockall`；<br>4. 缺乏 `AmbientCapabilities=CAP_SYS_NICE`，Turnip/MSM DRM 无法为直显授予 `VK_QUEUE_GLOBAL_PRIORITY_REALTIME_EXT`。 | 任何后台编译、网页渲染、应用启动或内存回收都会抢占 72/90 Hz 扫描线程、延迟 VBlank 时间戳或堵死 GPU 队列，引发随机掉帧与转头卡顿。 | **`L6.PERF1`**：激活直显扫描与 VBlank/追踪线程的 `SCHED_FIFO` + `mlockall` + 大核/超大核亲和；把认知服务与普通 2D 应用硬隔离至能效核/独立 slice；授予 `CAP_SYS_NICE` 拿满硬件 GPU 实时抢占队列；收紧 IRQ 亲和性与后台噪声。 |
| **L1 · SoC 时钟与热控** | `profiles.json` 默认 `factory` 档采用 `gpu_governor = simple_ondemand` + `cpu_governor = schedutil`；轻帧/静止帧期间 Adreno 650 频率掉至低档，转头入窗或弹窗时 devfreq 爬频滞后 `50–100 ms`。 | 静止切运动或突然开大窗的前 2–5 帧在低频 GPU 上超时，肉眼表现为“刚一转头/一开窗就顿一下”。 | **`L6.PERF1`**：增加 XR 活跃态 GPU 最低保底频率与积极升频阈值（熄屏/空闲立即回落省电），配合实时线程 `uclamp_min` 消除冷启动爬频毛刺。 |
| **L2 · 帧时序与 Late-Latch** | 1. `comp_direct_prepare_latch()` 使用纯忙等 `while (read_ns < target)` 自旋等待，每帧最长空烧超大核 `scan / 5`（`~2.8 ms`，约占单核 20% 功耗与热量）；<br>2. `VBlank Events` 非 RT 线程易受抖动影响；<br>3. `TU_A081_QUERY_SLEEP_US=20` 与 `direct_timer_late_ns` 护栏有进一步压低尾延迟空间。 | 白烧 CPU 功耗、加速整机温升触发降频、拉大预测误差。 | **`L6.PERF2`**：`PR_SET_TIMERSLACK(1)` + `clock_nanosleep` 睡到 `target - 150 µs` 再极短微自旋（削减 ~95% 忙等功耗，保持 `< 10 µs` 锁存精度）；实测验证并发重 GPU 负载下 `VK_QUEUE_GLOBAL_PRIORITY_REALTIME_EXT` 真实抢占生效。 |
| **L3 · `Vultra-Direct` GMEM / RenderPass** | `backend.rs:998–1015`：只要手柄可见，每帧强制结束主 RenderPass（将 `1920×3664` ≈ 28 MB 颜色写回 DDR）→ 插入 `ALL_COMMANDS + MEMORY_WRITE` 全管线重屏障 → 再开第二个 `controller.pass` 从 DDR 读回整帧颜色（GMEM unresolve）画两只手柄再写回 DDR！即便 `!copy_native_history`（绝大多数帧）也在白白拆 Pass。 | 每帧白增 `~1.5–2.5 ms` GPU 耗时与 `~56 MB/帧` DDR 内存带宽消耗（72 Hz 下超 `4 GB/s`！）。 | **`L6.PERF3`**：当 `!copy_native_history` 时，将手柄与射线直接并入**同一主 GMEM RenderPass**（零 `ALL_COMMANDS` 停顿、零二次 load/store）；仅在确实抓取干净历史帧时分 Pass。 |
| **L3 · 天空全景与 Early-Z** | 1. `panorama.glsl` 每帧对 `4096×2048` 未压缩 `RGBA8`（32 MB）做 3 次全分辨率 `textureLod(0)`，无 mipmap、纹理缓存抖动剧烈，纯天空仍占 `3.92 ms`（目标 `<= 2.5 ms`）；<br>2. 背景先画、实心窗后画，非裁剪区存在无谓天空过绘。 | 无论看哪里都要先付 ~4 ms 天空税，严重挤压多窗与 90 Hz 预算。 | **`L6.PERF3`**：天空全景升级为 **mipmapped ASTC 4×4（或 mipmapped 立方体贴图，体积压缩 4× 至 ~8 MB）** + 低频梯度单次查表，将天空耗时压至 **`< 1.8 ms`**；不透明实心窗核前置写入 D16 深度，让天空与被遮挡表面直接享受 Adreno 硬件 LRZ/Early-Z 零片元剔除。 |
| **L3 · ATW 焦点采样与双大窗分条** | 1. `atw.frag:30,61` 对焦点窗仍用 3× `textureGrad`，未复用 `L6.P6` 的无损 `sample_plane` / `opaque_window`；<br>2. 双交叉大窗（`dual-rgb`）退入 `SceneJob` 分条生产时，单帧叠跑「分条 RenderPass + `atw.copy` + Warp RenderPass + 手柄 RenderPass」，导致 Warp 帧 GPU 仍高达 `12.54 ms`。 | 复杂多窗下 ATW 保底路径余量过薄，难以腾出 90 Hz 空间。 | **`L6.PERF3`**：`atw.frag` 复用 `L6.P6` 无损采样路径；优化交叉双窗深度排布减少 `CHECK_RANK` 软件求交；降低 `SceneJob` 单帧条带预算与历史拷贝频次，让 ATW Warp 帧稳定落回 `<= 5–6 ms`。 |
| **L4 · 用户态数据面与光栅化** | 1. `direct_scan/mod.rs:235` 对变化的 SHM 表面每帧执行 `p.bgra.read().to_vec()` 全图堆拷贝（单大窗 ~5.76 MB）；<br>2. MIX `desktop.json` 写死 `--xwayland=shm`，导致 WPS / MATE 终端 / X11 应用全走 CPU 搬运；<br>3. `xr-shell-raster` 局部控件变化（滑块/光标/秒表）易触发整块大面板 CPU 重绘；<br>4. `xr-synapse` 远端安卓流需确保单帧低延迟队列（drop-late）防解码堆积。 | 滚动/打字/拖滑块时引发 CPU 尖峰与内存带宽争抢，造成输入到光子延迟抖动。 | **`L6.PERF4`**：消灭 `direct_scan` 全量 `.to_vec()` 堆拷贝（改不可变共享引用 + 严格 `damage_rects` 局部上传）；评估并启用 Xwayland GLAMOR DMA-BUF 零拷贝；为 `xr-shell-raster` 增加脏控件/脏区缓存；确保 `xr-synapse` 单帧零堆积硬解并补全后台噪声与 `zram`/VM 调优。 |

---

## 2. 分阶段实施路线（`L6.PERF1–L6.PERF4`）

全部 4 个阶段均可在 **VR700 与 MIX 通用推进**（以当前在线头显实机 A/B 门禁验收，绝不互相阻塞），每阶段必须产出同热稳态 **A（优化前）→ B（优化后）** 量化对照指标（GPU ms/s、帧耗时 P50/P95/P99、漏 VBlank 数、CPU 占用、整机功耗 W 与 18 测点 MTF50 零退化证明）：

1. **`L6.PERF1`（底层调度、CPU/GPU 核隔离与实时优先级）**
   - 归属：`openkylin-xr-integration` + `xr-session-manager` + `xr-head-tracking` + `xr-monado` + `vultra-compositor` + `xr-image-tools`
   - 核心指标：并发 100% CPU 压力（2D 编译/网页/认知满载）与并发重 2D GPU 压力下，72 Hz 直显扫描 **0 漏帧**；`xr-shell-direct` 与 `VBlank Events` 实测运行在 `SCHED_FIFO`；GPU 活跃态无低频爬坡毛刺。
2. **`L6.PERF2`（帧时序、零忙等 Late-Latch 与 GPU 实时队列抢占验证）**
   - 归属：`xr-monado` + `vultra-compositor` + `xr-session-manager`
   - 核心指标：直显主线程忙等 CPU 占用大幅下降（`< 150 µs` 末端自旋），锁存抖动 P99 不退化；明确验证 `VK_QUEUE_GLOBAL_PRIORITY_REALTIME_EXT` 真实抢占权限生效且在重负载下维持锁相。
3. **`L6.PERF3`（`Vultra-Direct` 单 Pass 手柄合批、`< 1.8 ms` 天空与 ATW/多窗深优）**
   - 归属：`vultra-compositor` + `xr-environments` + `xr-monado`
   - 核心指标：有手柄常驻帧合并为单 GMEM Pass（消除 `ALL_COMMANDS` 与二次 Load/Store）；纯天空 GPU P50 从 `3.92 ms` 降至 **`<= 1.8 ms`**；单大窗/双大窗/NV12 大窗与 90 Hz 稳帧余量显著提升，中心 18 测点 RGB MTF50 零退化。
4. **`L6.PERF4`（用户态数据面零拷贝、局部光栅缓存与后台系统瘦身）**
   - 归属：`vultra-compositor` + `hyperspace-wm` + `xr-wayland` + `xr-synapse` + `openkylin-xr-integration`
   - 核心指标：消除 `direct_scan` 全图 `.to_vec()` 拷贝；Xwayland DMA-BUF（或严格局部脏区上传）与脏控件光栅缓存降低 UI/办公滚动 CPU 峰值 `>= 40%`；后台常驻服务与 `zram`/`vm` 调优后完成 30 分钟混合重载长稳摸底。

## VR700 快速转头入窗的原生重绘与扫描

`WearerEntryStress` 在 VR700 以三扇斜角重窗、底栏控件、曲面 Dock、伴侣、150°/s 转头和 4 cm 平移回放，叠加 2D、GPU 与认知负载。各组使用同一轨迹和双 GPU 温区门禁。正常 ATW 计物理翻页，独立强制重绘组计完整场景的 GPU 尾延迟。

| VR700 实测 | 原生产包 | 新生产包 |
| --- | ---: | ---: |
| 正常扫描漏帧 / 物理刷新数 | 115 / 288 | 0 / 288 |
| Warp + Band GPU P99 | 30.74 ms | 11.39 ms |
| 单帧实际 draw 峰值（正常扫描） | 553 | 65 |
| 废弃的在途任务 / 最长连续 fallback | 18 / 2 | 0 / 0 |

原生产包的 draw 峰值取自已上报的绘制，旧版条带未单独上报 draw 数。上轮强制重绘 P95 为 28.18 ms，18 个超过 25 ms 的帧均未裁掉遮挡像素。双平面相交时，旧的两层深度秩路径重复绘制整窗，并跳过中间完整窗的遮挡证明。原最慢帧总 GPU 为 35.09 ms。同方向相差 4.7 ms 的诊断回放少一个可见表面，测得天空 2.70 ms、完整场景 31.51 ms、表面增量 28.81 ms。

新渲染器按有限分隔面拆分相交双窗，完整窗及裁片各自证明遮挡。两眼逐通道保留独立采样坐标、滤波足迹与透明覆盖率。生产包独立强制重绘 237 帧，P95 为 20.32 ms，draw 峰值 89。双眼左、中、右共 18 个 RGB MTF50 测点逐点与基线相同。实测明细见[基线数据](../prototypes/lumen-bench/baselines/vr700-perf1.json)。
