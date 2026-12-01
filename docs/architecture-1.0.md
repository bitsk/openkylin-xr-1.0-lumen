# XROS 1.0「澄光 · Lumen」系统与图形底层架构设计

本文档定义 openKylin XR 1.0 从内核资源调度、零拷贝窗口接入、Monado 骨架融合到 `Vultra-Direct` 单遍畸变光线投射直显的完整底层技术方案。

---

## 1. 重构背景与第一性原理

在 0.x Alpha 阶段，MIX（SM8250 / Adreno 650）实机运行静态不透明空间桌面时，DRM 客户端计数器显示每秒累计消耗约 `538 ms` GPU 执行时间（其中 `SteamVR vrcompositor` 约 `303 ms/s`，`xr-shell` 约 `235 ms/s`），整机热功耗约 `14.4 W`，桌面提交间隔 P99 为 `18.17 ms`（超出 72 Hz 的 `13.89 ms` 周期），开启透视后帧率跌至 `~64 Hz`。

在移动 Tile-Based Deferred Rendering（TBDR）架构 GPU 上，片上 GMEM 读写极快，而离片 LPDDR5 内存带宽极其昂贵。0.x 性能瓶颈的本质是**“跨进程两级全屏渲染税 + SHM 像素搬运税”**：
1. 应用内容无论是否变化，先经 CPU `wl_shm` 拷贝与图集上传；
2. `xr-shell` 每帧将整个世界光栅化为两张 `1920×2160` 未畸变投影图像刷回系统内存；
3. `vrcompositor` 再从系统内存读回这两张巨图执行镜头畸变重采样（同时造成文字二次双线性滤波发糊）。

**1.0 Lumen 的重构第一性原理**：
- **内容生产、空间位姿、认知决策与头显扫描彻底按各自物理频率解耦**；
- **消灭未畸变双眼投影中间缓冲**，在最终光学畸变阶段直接用视线射线采样原始应用 `DMA-BUF` 缓冲与程序化 SDF 材质。

---

## 2. 四频异步解耦管线（Four-Rate Decoupled Pipeline）

| 频段层 | 典型运行频率 | 唯一权威组件 | 物理工作负载 |
| :--- | :--- | :--- | :--- |
| **1. 认知意图层** | `0 ~ 5 Hz`（事件触发） | `xr-agent-dsh` + `xr-agxrui-bridge` | 消费降采样状态摘要，输出关系型布局事务与受控 `xr-spatial-kit` 节点增删；**0 像素触碰**。 |
| **2. 内容表面层** | `0 / 24 / 30 / 60 / 72 Hz` | `xr-wayland` / `xr-cinema` / 原生 OpenXR 客户端 | 仅在客户端真正提交新帧时导入 `DMA-BUF`（或按 `damage_rects` 更新 SHM）；静止终端 **0 Hz 唤醒**。 |
| **3. 场景几何层** | 输入或弹簧过渡期激活 | `hyperspace-wm`（纯逻辑状态机） | 维护表面三维变换、柱面曲率、全局弹出频段槽位、焦点代次 `focus_epoch` 与射线求交；拖窗和 AI 编排只更新变换参数。 |
| **4. 光学直显层** | 锁相 `72 / 90 Hz` 硬实时 | `vultra-compositor`（融合 `xr-monado` `xrt_device`） | 剥离 Cairo/Pango C 库依赖；发光前 `2.5~3.0 ms` 锁存 800 Hz 最新头姿，执行单遍畸变光线投射 Shader（含动态 `AetherUniformBlock` 天象光学主题插值）直写 KMS Scanout Framebuffer。 |

---

## 3. Monado 为骨，Vultra 为魂：运行时与合成器融合架构

1.0 不重复编写数万行易出错的 OpenXR 1.1 状态机代码，也不沿用封闭臃肿的桌面态 `vrcompositor`，而是将 `xr-monado` 的模块化架构彻底内化：

### 3.1 保留并强化的 Monado 核心资产
1. **`xrt_device` 硬件与光学层**：保留 `a081_device`（及 `vr700` 等多头显后端）与 `a081_optics` 原厂径向畸变/RGB 色差模型。在 1.0 中补齐实测 `tracker-to-eye` 刚体偏移标定与 `get_pose(at)` 有界角速度前向预测（`m_predict_relation`），恪守全链路**单一预测责任**。
2. **`oxr` + `ipc` 标准第三方宿主接口**：开启原生 OpenXR 状态追踪器与多客户端 IPC 通道，使 Godot 3D 引擎、WebXR、`xr-cinema` 等标准 OpenXR 程序无需修改即可接入。
3. **`steamvr_drv` 按需游戏兼容桥**：日常启动默认进入轻量原生栈；仅当用户启动传统 SteamVR/OpenVR 游戏时，由 `xr-session-manager` 挂起 `Vultra-Direct`、释放 DRM Master 并拉起 SteamVR 消费同一个 `a081_device`。

### 3.2 `Vultra-Direct` 单遍畸变光线投射引擎（Single-Pass Distortion Ray-Cast）

取代“先画平面投影再做桶形畸变”的传统两遍流程，`Vultra-Direct` 直接持有 DRM/KMS 双 DSI 原子显示控制权，采用**预计算光学视线网格 + 空间解析求交单遍合成**：

1. **逐眼光学校正网格**。每眼从 164×164 标定网格插值 R/G/B 三条校正视线。各通道独立与平面或柱面求交，使用自己的 UV 与梯度从原始窗口 DMA-BUF 取对应色分量及同点 alpha。每条射线按深度从近到远作预乘累积，不透明命中或累计 alpha ≥ 0.995 即停止；最多采样三个窗口，达到上限后以该通道的天空补足剩余透过率。边缘处各通道可以分别命中前窗、后窗或背景。
2. **硬实时晚期姿态锁存（Late Latching）与滚动扫描补偿**：
   - 合成线程以 `SCHED_FIFO` 运行，基于硬件 VBlank 时间戳精准休眠至距扫描开始前 `2.5~3.0 ms` 唤醒；
   - 无锁读取 `xr-head-tracking` 共享内存环最新姿态，预测扫描起始时刻 $t_{\text{start}}$ 与扫描结束时刻 $t_{\text{end}}$ 的双目世界变换矩阵 $T_{\text{eye}}(v)$，按面板物理扫描行插值，消除快速转头时的果冻斜切变形。
3. **单遍解析求交与采样**：
   在直写 KMS Scanout Framebuffer 的唯一一遍 Pass 中，对活跃空间表面列表（按前后遮挡与透明度排序的平面 `Quad` 与柱面 `Cylinder`，常规桌面仅 3~10 个活跃表面）执行寄存器级快速解析求交：
   - **平面表面（Quad）**：局部平面 $z = 0$，射线 $\mathbf{o} + t\hat{d}$ 求交仅需一次点积除法 $t = -o_z / d_z$；
   - **弯曲表面（Cylinder，如 `1.72m` 三岛圆弧与曲面大屏）**：在柱面局部坐标系下求解二维圆弧二次方程 $x^2 + z^2 = R^2$，与 `hyperspace-scene` 的手柄射线命中函数共享完全一致的几何边界与曲率半径 $R$；
   - **单次纹理采样 + 原位动态「天象 · Aether」光学玻璃 SDF**：交点落在表面局部矩形内时，直接用解析导数（`textureGrad` 各向异性过滤）**每个颜色通道对本层原始 `DMA-BUF` 采样一次**，同时读取 `< 256 Bytes` 的 `AetherUniformBlock` 在寄存器内完成圆角矩形 SDF 裁剪、单层细高光边与逐眼半角 Fresnel 高光混合（切换天象预设或应用 Agent 实时生成主题时，`600ms` 线性 OKLCH 插值全程 **0 次纹理重传**）；未穿透部分提前终止后续背景求交；
   - **连续天穹场与透视背景混合**：底层射线在虚拟天象模式下既可采样 `4096×2048` 线性等距柱状全景贴图（支持双贴图无感交叉淡入），也可直接求值**超轻量程序化球面大气散射方程**（用于 Agent `< 100ms` 实时生成主题天光，0 显存占用、无 UV 接缝）；在 `aether.lingtou`（实景空气）模式下采样经内外参校正与旋转重投影的 `QSP1` 实时双目相机纹理，并依据相机曝光统计自适应调节玻璃描边对比度。
4. **复杂 3D 局部子视口混合**：当存在第三方 OpenXR 3D 应用图层或复杂互穿网格（如近场精细手部网格）时，将其输出的离屏纹理视作同空间带深度的合成层并入同一单遍混合，首次在底层实现 **2D Wayland 窗口 + 3D OpenXR 应用 + AI 空间微件同场无损共存**。

---

## 4. 全链路零拷贝窗口与媒体管线

1. **Wayland GPU 客户端路径（主路径）**：
   - `xr-wayland`（Smithay）向客户端暴露 `zwp_linux_dmabuf_v1` 与 `wp_linux_drm_syncobj_v1`；
   - 优先协商高通 Adreno 原生支持的 `DRM_FORMAT_MOD_QCOM_COMPRESSED`（UBWC 无损块压缩修饰符），显著降低高分辨率浏览器与 UI 采样时的内存带宽；
   - 生命周期严格解耦：`Vultra-Direct` 等待客户端 acquire syncobj 到达后采样，本帧扫描/采样 GPU fence 完成后推进 release syncobj，由 `xr-wayland` 归还客户端 `wl_buffer`，全程 **0 次 CPU 拷贝、0 次整窗图集重拼**。
2. **硬件视频解码路径（`xr-cinema` / 媒体窗口）**：
   - V4L2 硬解（`/dev/video53`）产出的 NV12 多平面 `DMA-BUF` 直接导入 Vulkan 并绑定 `VkSamplerYcbcrConversion`，按视频原生帧率（24/30/60 Hz）换帧，头显仍按 72/90 Hz 独立补偿头动。
3. **遗留软件渲染兜底路径（`shm.v1` / X11）**：
   - 保留 `F_SEAL_WRITE` memfd 快照机制，但严格读取 `damage_rects` 列表，仅上传脏矩形像素并局部刷新对应 Mipmap 金字塔块；窗口静止时上传开销严格为 `0`。

---

## 5. 内核级快慢双平面资源与安全隔离

为确保引入 Node.js 运行时的 DSH 智能体及后台诊断任务绝对不干扰硬实时空间合成，系统通过 `systemd` 与 Linux `cgroups v2` 实施物理级切分：

- **`xr-realtime.slice`**：
  - 包含：`xr-device-io`、`xr-head-tracking`、`xr-controller-tracking`、`xr-hand-tracking`、`Vultra-Direct`、`xr-wayland`。
  - 策略：绑定 SM8250 大核/超大核（Prime/Performance Cores），赋予 `CPUWeight=1000`、实时调度配额（`SCHED_FIFO` 合成与传感器线程）及内存锁定权限。
- **`xr-cognitive.slice`**：
  - 包含：`xr-agent-dsh`（DSH `xros` profile 守护进程）、`xr-agxrui-bridge` 及后台构建/自愈子任务。
  - 策略：通过 `AllowedCPUs` 限制在能效核（Efficiency Cores）运行，设置 `CPUQuota` 与 `memory.high` 水位保护；开启 `ProtectSystem=strict`、`NoNewPrivileges=yes`，并将启动槽位块设备（`recovery_*`、`osstore` 分区节点）及设备私有标定目录设为 `InaccessiblePaths`。
