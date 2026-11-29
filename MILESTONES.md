# openKylin XR 1.0「澄光 · Lumen」里程碑与任务分解（L0–L6）

本文档定义交由 Codex 推进的 **openKylin XR 1.0（Project Lumen）** 研发路径。所有任务按依赖有向无环图（DAG）编排，每个任务均明确**唯一归属模块、具体交付物、禁止越界项与量化验收门禁**。

---

## 里程碑依赖拓扑

```text
                    ┌──► L1 (HyperSpace 场景解耦 + 单层复用上限实测) ──► L3 (扶正原生 Monado · 去桌面 SteamVR) ──┐
L0 (契约与测量探针) ─┤                                                                                          ├──► L4 (Vultra-Direct 单遍畸变直显) ──► L5 (DSH + AG-XRUI 智能空间桌面) ──► L6 (1.0 发行版总验收)
                    └──► L2 (Wayland DMA-BUF + UBWC + 视频零拷贝) ─────────────────────────────────────────────┘
```

> **并行调度提示**：完成 `L0` 后，`L1`（`xr-shell` 内部解耦）与 `L2`（`xr-wayland` / `xr-cinema` 零拷贝数据面）互不阻塞，Codex 可在两个独立 `lumen/*` worktree 中并行推进。

---

## L0：契约冻结、性能探针与预研沙箱

**阶段目标**：在不触碰任何 0.x 运行组件的前提下，建立统一的端到端实机能效/帧耗时自动化采集探针，并冻结 1.0 核心 Rust Trait 与 `AG-XRUI v0.1` 机器可读 Schema。

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁（`spec_and_unit_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L0.1** | `openkylin-xr-1.0-lumen` | 编写 Worktree 与外部构建脚手架说明，登记相邻 0.x 仓库当前锁定基准提交摘要（只读引用 `../xr-image-tools/components.lock.json`）。 | 严禁修改相邻 0.x 仓库分支或工作树。 | 基准快照记录与锁文件一致，相邻仓库 `git status` 保持原状。 |
| **L0.2** | `prototypes/lumen-bench` | 实现统一性能与能效采集工具 `lumen-bench`：按固定采样窗口读取 DRM per-client GPU 累计耗时（ns → ms/s）、电源接口输入功率与电池净放电功率（W）、帧间隔 P50/P95/P99、VBlank 错过计数及进程 FD/DMA 计数，输出标准化 JSON。 | 采集探针自身 CPU 占用须 `< 0.5%`，不打开相机或图形上下文。 | 离线自测通过；可在现有 0.x 环境无侵入运行并产出完整基线 JSON。 |
| **L0.3** | `prototypes/scene-contract` | 定义 `CompositorBackend` Rust Trait、跨设备能力协商结构 `DeviceCapabilityProfile`（覆盖一体机直驱、WiVRn 无线头显、DP 光学 AR 眼镜的 FOV / DoF / BlendMode / 输入源）、平面/柱面统一几何结构 `SpatialSurfaceDesc` 与 `SpatialUndoStack` 原型及单元测试。 | 严禁出现具体设备型号字符串分支；不在此阶段接入 Vulkan 或 OpenXR 实例。 | `cargo test --offline` 100% 通过，宽视场（`100°`）与窄视场（`46°` AR 眼镜）构型求解断言全通，零编译器警告。 |
| **L0.4** | `prototypes/ag-xrui-schema` | 编写 `AG-XRUI v0.1` 与 `xr-aether/1.0` JSON Schema 及 Rust 校验/编译器原型（覆盖 `DEIXIS_FRAME`、`LAYOUT_INTENT`、`SURFACE_UPSERT`、`THEME_SYNTHESIZE`、`PREVIEW_GHOST`、`TRUSTED_GATE`、`UNDO` 七类核心载荷，以及 `aether-compiler` 的 OKLCH/APCA `Lc >= 75` 对比度硬钳位与人体工学越界拦截）。 | 协议中禁止出现裸四元数、任意脚本、荧光脏暗晕或未登记样式路径。 | 正反例契约测试（合法意图放行、低对比度配色自动校准、越界仰角/过近距离钳位或拒绝）100% 通过。 |

---

**L0 进度**

- L0.1 已核对组件锁的全部 20 个提交与相邻仓库状态。复核命令见 `prototypes/README.md`。
- L0.2 已在 VR700 当前 Alpha 双眼桌面与相机头追会话完成采集。专用 OpenVR 后台观察器按批读取成熟帧。30 / 60 秒两个独立窗口分别采到 2,701 / 5,398 帧，探针与观察器合计占单核 0.2578% / 0.1885%，均通过原定 < 0.5% 门槛。已从逐帧历史独立重算分位数与掉帧数。[VR700 基线](prototypes/lumen-bench/baselines/vr700-alpha.json) 保留两窗功率、各 DRM 客户耗时、进程句柄及原始 JSON 摘要。L0 四项完成；MIX 空闲后独立补测。
- L0.3 已通过离线几何、100° / 46° 构型、阻尼过渡及布局与主题原子撤销测试，证据等级为 `spec_and_unit_verified`。
- L0.4 七类消息的正反例已通过 Rust 编译器与 Draft 2020-12 Schema 核验。低对比度校正、人体工学边界、指代帧方向和可信确认请求均通过离线测试，证据等级为 `spec_and_unit_verified`。

## L1：HyperSpace 场景内核解耦与单层复用上限实测

**阶段目标**：实现“内容更新频率”与“空间位姿频率”在 `xr-shell` 内的彻底解耦，并在现有运行时上用同热态 A/B/A 实测回答“仅减少一遍窗口重绘能省多少 GPU 时间”。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L1.1** | `xr-shell` (`lumen/l1-scene-core`) | 将 `xr-shell` 拆解为独立公共协议包 `xr-protocols`（开放 `shell_chrome` / `spatial_applet` / `surface_provider` / `cognitive_agent` 角色）、纯逻辑状态机 `hyperspace-wm`（含全局弹出频段槽位分配器）与合成微内核 `vultra-compositor`；剥离合成器内的 Cairo/Pango/librsvg 依赖，实现位姿更新与内容更新彻底解耦。 | 保持既有组件握手与 `focus_epoch` 语义不退化。 | 静止窗口连续拖拽 60 秒，客户端零 `configure` 风暴、零纹理重传；`vultra-compositor` 二进制不再链接 Cairo/Pango。 |
| **L1.2** | `xr-shell` (`lumen/l1-geometry`) | 统一平面（Quad）与柱面（Cylinder，覆盖 `1.72m` 三岛胶囊及曲面窗口）解析几何：双目射线求交、法线对齐准星与渲染变换共用同一数学函数；实现**主机物理鼠标/触控板跨空间窗口无缝漫游（Spatial Pointer）**、3DoF 球面防漂移锚定、窄 FOV（`<60°`）轨道轮转构型及无过冲临界阻尼球面插值器。 | 严禁引入弹性过冲（Overshoot）；保留扳机/抓握迟滞与双击稳定器全部回归测试。 | 解析求交与曲面像素往返误差 `< 0.5 px`，手柄射线与物理键鼠空间漫游切换无抢焦点冲突，单元测试全通。 |
| **L1.3** | `xr-shell` (`lumen/l1-ab-layer`) | 实现受控对比模式：针对单个无前景遮挡的大面积平面窗口，支持直接将复用窗口纹理作为单一运行时图层提交（不附带冗余全幅前景层），与常规双眼投影路径同二进制切换。 | 曲面窗口与互穿半透明组件自动走投影合成，不强行拆碎图层。 | `VK_LAYER_KHRONOS_validation` 0 错误 / 0 警告。 |
| **L1.4** | 实机对照评估 | 使用 `lumen-bench` 在目标头显执行热稳态 **A（全投影）→ B（单大窗图层直通）→ A（回退全投影）** 采样（静止转头、单窗抓握拖动两类负载）。 | 不跨热态比较，不把单次采样宣称为通用提速比。 | 产出双方进程（Shell 与合成器）各自 GPU ms/s、整机功率 W 与 P99 原始对照证据，归档为 `L3/L4` 推进依据。 |

**L1 进度（VR700）**

当前合流检查点为 `xr-shell@dd0180f`。QEMU 证据来自 AArch64 TCG、目标发行版内核及 ARM64 测试程序，覆盖真实来宾 Unix socket、窗口几何、输入回归和光栅通道。[来宾串口原始记录](prototypes/qemu/shell-arm64.log)。图形会话与实机门禁单列。

| 任务 | 已验证 | 剩余门禁 |
| --- | --- | --- |
| L1.1 | Dock、System UI、Wayland 窗口服务和 Files 已迁移到协议 2。启动器与键盘都声明了受 WM 分配的弹出槽位。正式会话按两个 shell_chrome 端点已发布的节点判定就绪。窗口策略及空间 UI 已迁入无 Vulkan 生产依赖的 WM，字形与图标由独立 Rust crate 光栅化。手柄及手部模型可在编译时省略。两种配置均已完成 ARM64 release 构建，默认 shell 的 ELF 只依赖 libgcc_s、libm、libc。 | 两个弹出面板同时打开、实际字体与图标观感、60 秒拖动待目标设备核验。 |
| L1.2 | `lumen/l1-geometry@d10b157` 已将平面和柱面解析求交接入实际窗口 Frame。旋转平面和柱面在世界坐标与 3840 × 2160 像素间往返误差小于 0.5 px。主机离线测试 19 项通过，包含原有扳机、抓握、双击与双手缩放回归，断言阈值保持原值。合流候选支持测地线移窗、多窗位姿原子撤销及恢复中断的动画。按双眼公共水平视场切换轨道，小于 44° 时只显示主窗并保留轮转，44° 至小于 60° 提供两侧提示。主机与 QEMU ARM64 系统来宾各通过 26 项回归。 | 主题尚未进入撤销事务。物理鼠标按宿主 XR 窗口获焦捕获、失焦归还；L0 原型没有物理事件生产端。 |
| L1.3 | 同一 ARM64 候选支持单窗双眼投影和单个 Quad。符合条件的 B 帧在内容不变时复用上次释放的交换链图像，仅更新位姿与尺寸。主机 20 项回归通过，新增覆盖抓握时的像素快照复用及弹窗出现后的投影条件。VR700 首次启动建成双眼交换链，随后因试验 socket 目录权限为 0755 在首帧前退出。 | 将隔离目录改为 0700 后重跑，读取结果前 USB 失联。重启后上一启动无持久日志，pstore 为空。VR700 候选实际 Quad 帧数、退出时 validation 零错误/零警告及资源回收均待取证。 |
| L1.4 | 最近一次 VR700 交接记录为已释放、尚未就绪。当前配置仍缺 VR700 控制器握持与瞄准标定。 | 先恢复可承载 XR 负载的供电，再验证候选呈现并采集两种负载。L1 热稳态 A/B/A 采样窗口为 0；实时投影数据、客户端重绘数、GPU 耗时及功率差值均未取得。 |

QEMU 使用 `xr-shell@ae80209` 与 `xr-wayland@bd0cfb4`、上游 Wayland 静态单窗客户端，依次运行投影、原生 Quad、投影。在窗口仍映射时，各段分别实际提交 15、307、128 个对应图层帧。B 只更新一次纹理；三段在已确认的位姿移动前后均为一次 SHM 提交，两端在窗口关闭后的快照 FD 均为零，客户端及窗口服务均正常退出。三段 Vulkan validation 均为 0 错误、0 警告。窗口销毁期间另有已在途的输入被窗口服务以 `stale input focus` 拒绝。负载是协议移窗；手柄抓握、实物转头、功率及热稳态由 VR700 单独验收。[QEMU 串口字段](prototypes/qemu/single-window-arm64.log)。

---

## L2：窗口与视频通路全链路 DMA-BUF 零拷贝化

四棵 L2 工作树已持久化，统一离线入口见 [原型构建说明](prototypes/README.md)。按合流前各自冻结的协议和 SDK，从同一 vendor 快照离线交叉生成 Wayland、Files 和 Cinema 的 ARM64 产物。Wayland 的 2 项、Files 的 20 项及 SDK 的 8 项宿主回归通过。QEMU ARM64 系统来宾中这 30 项和 Cinema 的 16 项默认测试均通过，包括 llvmpipe 双眼像素读回；Cinema 默认套件有 3 项显式忽略。单独启用其中的手柄和双眼 Vulkan 像素读回，两项均通过；V4L2 硬解导出待目标设备。[Cinema GPU 记录](prototypes/qemu/cinema-arm64-pixels.log)。[L2 来宾串口记录](prototypes/qemu/l2-arm64.log)。L2 Wayland 与 Files 已合入 L1 客户端握手，分别固定在 `bd0cfb4`、`45ea126`，同一协议输入下完成离线测试及 ARM64 release 构建。独立 QEMU 来宾还从 Linux DMA heap 分配了真实 LINEAR AB24 缓冲，经 Vulkan 导入并采样；GPU 等待 acquire 点 7 后采样，完成信号经 sync_file 转到 release 点 11，客户端等待成功，128 个像素全部匹配，validation 0/0。来宾 virtio DRM 节点提供 syncobj；llvmpipe 没有可作为合成器反馈的自身 render node。[导入与采样记录](prototypes/qemu/dmabuf-arm64.log)。生产端 DMA-BUF 三项契约与 SHM 局部传输格式仍待合流。

**阶段目标**：打通 Linux GPU 应用与硬件视频解码器到空间合成器的零拷贝导入链路，消灭高频滚动与视频播放时的 CPU `wl_shm` 内存搬运。*(注：若 openKylin 3.0 基础源中的 `mesa`、`libdrm`、`wayland-protocols`、`xwayland` 或 `gstreamer1.0-*` 存在版本滞后或缺陷，直接按 `AGENTS.md` 第 2.4 条选取干净上游独立打包进 `xros-apt` `lumen-upstream-override` 池，不在合成器内写劣化绕过代码。)*

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L2.1** | `xr-wayland` (`lumen/l2-dmabuf`) | 基于 Smithay 接入 `zwp_linux_dmabuf_v1`，查询目标 Vulkan 物理设备支持的 DRM fourcc 与 format modifier（优先打通 Adreno `DRM_FORMAT_MOD_QCOM_COMPRESSED` UBWC 无损块压缩），扩展窗口传输协议支持多 plane DMA-BUF FD 传递。 | 格式或 modifier 未经导入验证前不默认向客户端广播；保留 SHM 作为软件渲染兜底。 | 原生 Wayland GPU 客户端（如硬件加速终端/浏览器）成功协商 DMA-BUF 提交，无回退软件渲染。 |
| **L2.2** | `xr-wayland` + `xr-shell` (`lumen/l2-syncobj`) | 实装 `wp_linux_drm_syncobj_v1` 显式同步闭环：合成器通过 `VK_EXT_external_memory_dma_buf` 原位导入图像，等待客户端 acquire timeline 点到达后采样；GPU 采样结束后推进 release timeline 点，窗口服务据此安全归还 `wl_buffer`。 | 严禁在 GPU 尚未完成采样前提前释放应用 `wl_buffer`，严禁依赖未验证的隐式同步。 | 连续 10 分钟高频窗口重绘与开关窗压力测试：0 画面撕裂、0 Vulkan 同步警告、0 FD/DMA-BUF 泄漏。 |
| **L2.3** | `xr-wayland` + `xr-shell` (`lumen/l2-shm-damage`) | 优化遗留 `shm.v1` 与 Xwayland 路径：严格解析 `damage_rects` 执行局部 staging `vkCmdCopyBufferToImage`，且仅对包含脏区的窗口纹理重算受影响层级的 Mipmap。 | 无脏区帧不得触发任何 staging 分配或 GPU 拷贝命令。 | 静止 SHM/X11 应用窗口在转头或移动位姿时，CPU/GPU 像素上传字节数严格为 `0`。 |
| **L2.4** | `xr-cinema` + `xr-files` (`lumen/l2-app-dmabuf`) | 打通原生系统工具零拷贝通路：`xr-cinema` 实现 V4L2 硬解 NV12 `DMA-BUF` + `VkSamplerYcbcrConversion` 直采；`xr-files` 切换为 `wgpu` Vulkan 预乘透明 `DMA-BUF` 直出（淘汰 `wl_shm` CPU 回读），并将 SIMD 字形 Mipmap、批量射线求交与径向轮盘抽离为公共 `xr-app-sdk`，标准化 `xr-app-control.v1` 本地控制 socket。 | 保持私有音频同步、文件撤销栈与退出清理策略不变。 | 视频播放与 `xr-files` 空间交互期间实现 0 字节 CPU 像素回读拷贝，GPU 占用实质下降，退出无句柄残留。 |


**L2 进度（生产者隔离候选）**

基础源能力与输入摘要见 [ARM64 体检](prototypes/lumen-base-audit/capabilities.json)。MIX 的系统 Turnip `26.0.3-ok4` 与 XR Turnip `26.3.0+xr6` 均声明 LINEAR / QCOM_COMPRESSED 的 RGBA、BGRA、NV12 sampled-image DMA-BUF 导入导出能力；该查询不代表已完成 Vulkan 图像导入。源包 `wayland-protocols 1.49-ok1` 的 syncobj XML 已提取并核对 SHA-256，目标尚未安装这个开发数据包。Xwayland `24.1.12` 二进制含 syncobj / DRI3Syncobj 接口，但未通过真实同步往返。GStreamer `1.28.2` 经标准 ALLOCATION 接受 `GstVideoMeta` 后，已逐帧检查 16 帧 Venus NV12 输出的实际 DMA-BUF FD；只声明 caps 而不接受 plane 布局时会复制成非 DMA-BUF，探针对此硬失败。目前未确认需要按第 2.4 条接管的基础源缺陷，不盲目替换软件包。

| 任务 | 已交付与验证 | 未通过的门禁 / 阻塞 |
| --- | --- | --- |
| L2.1 / L2.2 | 完成目标 driver / 源包能力体检；未广播未经导入验证的 DMA-BUF global。 | 锁定 `xr-shell@34b9acf` 只支持 `shm.v1` 单 FD，缺格式/modifier 反馈、多 plane、acquire/release timeline 和 GPU 完成释放接口。本轮不修改 xr-shell，按宪章停止依赖该缺口的实现。 |
| L2.3 | 合流后的 ARM64 QEMU Wayland 会话中，320 × 240 ARGB 窗口首次上传 307,200 字节，两个分离的内部脏区随后只上传 64 字节。合成器按损坏范围刷新边缘与 Mipmap。三次客户端 buffer release 对应首次提交、局部更新、空 damage；窗口服务仅发送两份快照。移窗前后均为两次内容提交，双方关闭后的快照 FD 为零，validation 0/0。[串口字段](prototypes/qemu/shm-damage-arm64.log)。 | 有更新时生产端仍复制完整 sealed memfd。按区域封包、Xwayland 与目标头显持续转头实测待完成；关闭窗口期间有两次在途输入被拒绝。 |
| L2.4 · SDK / files | `xr-files@7b036c7` 的 `crates/xr-app-sdk` 是字形、SIMD Mipmap、批量求交、轮盘及 `xr-app-control.v1` 的唯一实现。主机 24 项库测试、all-target 编译、真实 socket 命令往返通过；MIX 原生 ARM64 8 项 SDK 测试通过。 | xr-files 尚未完成 Vulkan 外部内存导出与显式同步提交，现有 SHM 路径尚未淘汰。缺消费者契约时不伪造后端。 |
| L2.4 · cinema | 目标 V4L2 已证实 NV12 DMA-BUF 导出。影院已移除视频 CPU map/回读，接入 NV12 YCbCr 原位采样与 SDR 色域变换，`xr-cinema@4279e17` 与构建锁 `xr-image-tools@e62326b` 的 ARM64 包通过精确提交构建；色域数学测试在 QEMU 下通过，属于模拟证据。先前候选的暂停稳定性与暂停 seek 已在 MIX 实测通过。 | 最终候选上传前 SSH 拒绝连接，完整控制/退出回归及 GPU 图像采样、validation 0/0 尚待可用目标环境，不宣称全链路零拷贝验收。 |

组件候选从本轮起点默认锁的精确提交建立，分支及摘要见 `ROADMAP.json`。本轮未写任何 0.x main、默认锁或已验证设备包。xr-shell、xr-wayland、xr-files、xr-cinema 主工作树与起点一致；共享 xr-image-tools 另有独立充电热源提交 `6fe598c` 更新默认锁，已保留，L2 构建继续使用冻结输入。当前没有 L2 A/B/A 或佩戴验收，不合并到 0.x main。

---

## L3：扶正原生 `xr-monado` 骨架与桌面去 SteamVR 化

**阶段目标**：解封 `xr-monado` 的原生 OpenXR 服务端与硬件预测骨架，将日常空间桌面从闭源重型 `SteamVR vrcompositor` 迁移至自主可控的轻量原生运行时，同时通过 DRM Lease 保留 SteamVR 游戏兼容模式。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L3.1** | `xr-monado` (`lumen/l3-native-xrt`) | 新增原生运行时构建与独立二进制包（启用 `XRT_FEATURE_OPENXR=ON`、`XRT_FEATURE_SERVICE=ON`、`XRT_MODULE_IPC=ON`、`XRT_MODULE_COMPOSITOR=ON` 及 `service-lib` 目标），与既有 `xr-monado-steamvr-driver` 分包并存。 | 安装包不自动篡改全局默认 OpenXR runtime JSON，由会话 profile 显式选择。 | ARM64 离线锁定编译打包通过；原生 OpenXR Loader 可枚举并连接该运行时。 |
| **L3.2** | `xr-monado` + `xr-head-tracking` (`lumen/l3-pose-predict`) | 闭环 A081 运动状态与单一预测链路：校准并接入实测 `tracker-to-eye` 刚体平移外参；核实陀螺仪角速度参考系与单位后，在 `a081_device.c::get_pose(at)` 对有效新鲜样本启用有界一阶前向预测（`m_predict_relation`）。 | 失效或陈旧样本严禁外推；严禁在追踪服务、设备驱动与上层应用之间重复积分预测。 | 真实快速转动与急停采样无过冲反跳、无时间倒退；样本年龄与预测残差日志完整可查。 |
| **L3.3** | `xr-session-manager` (`lumen/l3-session-handoff`) | 升级会话管理器支持双模式无损切换：默认桌面会话直接拉起原生 XRT + HyperSpace（不启动 `vrserver`、`vrcompositor`、`gamescope`）；用户启动传统 OpenVR/SteamVR 游戏时，安全排空并释放原生 DRM Master，交由 SteamVR 接管，游戏退出后自动恢复原生空间桌面。 | 严禁两个合成器同时争抢 DRM Master 或 SDSP/相机句柄；退出后 FastRPC/CDSP 引用须归零。 | 原生桌面 ↔ SteamVR 应用 ↔ 原生桌面连续往返 5 次，100% 干净恢复，无句柄或内存泄漏。 |
| **L3.4** | 实机去 SteamVR 基准核验 | 在目标头显同场景下用 `lumen-bench` 对比“0.x SteamVR 路径”与“L3 原生 Monado 路径”的 GPU 总执行时间与整机热稳态功耗。 | 独立原生 OpenXR 测试客户端（如 `hello_xr`）同步验证接入可用。 | 桌面态彻底消除 `vrcompositor` 的 `~303 ms/s` 进程开销，系统总 GPU ms/s 与整机瓦数显著下降。 |
| **L3.5** | `openkylin-xr-integration` + `xr-session-manager` (`lumen/l3-base-tailor`) | 改造 openKylin 3.0 空间系统基座：移除/屏蔽 `lightdm`、`ukui-greeter`、`kylin-wlcom`、`ukui-screensaver*`（2D 屏保与锁屏）、`ukui-panel`、全局 `/etc/xdg/autostart` 隐式自启及 `apt-daily`/`packagekit` 后台突发轮询；实现极简 PAM `logind` 空间直启会话登录器，保留 `libkysdk-*`、`qt5-ukui-platformtheme`、`ukui-icon-theme*`、`gvfs`、`xdg-desktop-portal` 与 `gschemas.compiled`，并在 `xr-settingsd` / `xr-panel-shell` 补齐 `org.freedesktop.ScreenSaver` 防超时兼容桩与空间 Polkit 鉴权代理。 | 严禁卸载麒麟/UKUI 共享运行库、图标字体或 GSettings Schema；锁屏改由头显近距检测与空间锁承载。 | 开机无需经过 2D 桌面直接进入空间会话（`logind` active seat、`user@$UID.service`、PipeWire 均正常）；GTK、Qt、`libkysdk` 原生应用（Peony）、WPS（X11 含放映防休眠）与浏览器在 `xr-wayland` 内图标完整、无双边框、0 阻塞超时、Polkit 空间弹窗授权通过。 |

---

## L4：`Vultra-Direct` 单遍畸变光线投射直显引擎与真空间多任务

**阶段目标**：将桌面场景图与最终光学畸变合成合二为一，彻底消灭“未畸变双眼投影中间缓冲”的全屏离片读写与双重重采样模糊，实现 2D Wayland 窗口与 3D OpenXR 应用同场 72/90 Hz 单遍直出。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L4.1** | `xr-shell` + `xr-monado` (`lumen/l4-direct-kms`) | 基于 Monado `xrt_device` / `service-lib` 实现 `Vultra-Direct` KMS 直显引擎：直管头显双 DSI 面板原子提交（Atomic KMS），建立硬件 VBlank 锁相环与 `SCHED_FIFO` 合成线程；在距发光前 `2.5~3.0 ms` 直接从 800 Hz 姿态环执行 **Late Latching**，并按实测面板滚动扫描参数插值起止姿态。 | 未取得面板发光脉宽光电实测证据前，不盲写低余晖 DCS 寄存器。 | 连续运行 30 分钟无撕裂、无 KMS flip 超时；应用渲染帧率波动时，晚期锁存依然保持头动平滑补偿。 |
| **L4.2** | `xr-shell` (`lumen/l4-raycast-warp`) | 实现**单遍畸变光线投射 Shader（Single-Pass Distortion Ray-Cast）**：预计算双目高精度反畸变与 R/G/B 色差分离查找表（LUT）；在最终直写屏幕 Framebuffer 的唯一 Pass 中，逐像素发射 R/G/B 视线射线与活跃平面（Quad）/ 柱面（Cylinder）表面解析求交，**单次各向异性采样原始窗口 `DMA-BUF`**，读取 `AetherUniformBlock` 原位计算光学玻璃 SDF 圆角、单层细边与逐眼 Fresnel 立体高光；背景支持等距柱状全景与程序化大气散射球面场无缝插值。 | 严禁在玻璃 Shader 内跨后方窗口假采样天空盒；活跃表面数超出单遍阈值时按遮挡裁剪或将远景静止层归并降级。 | 彻底省去未畸变双眼投影中间缓冲的写出与读回；天象主题切换 `600ms` 过渡期间 0 次纹理重传；同字号终端文字边缘清晰度（MTF）显著优于双遍重采样基线。 |
| **L4.3** | `xr-shell` + `xr-monado` (`lumen/l4-passthrough-multitask`) | 在 `Vultra-Direct` 单遍管线中集成两类混合源：① 实景透视（直接消费 `QSP1` 双目新鲜帧做标定投影与出队时间旋转补偿，超时 `>150 ms` 熔断）；② 第三方原生 OpenXR 客户端（经 Monado `oxr/ipc` 提交的 3D 图层/空间体）与 Wayland 2D 窗口同空间混排。 | 关闭透视后立即停止相机快照读取；不开放普通应用直读原始相机流。 | 实景透视桌面态稳定跑满目标刷新率（72 Hz 下 P99 `< 13.89 ms`）；Godot / 原生 OpenXR 3D 程序可与 Linux 终端窗口同场共存交互并独立退出。 |
| **L4.4** | 一体机实机佩戴与防抖验收 | 在独立一体机（如 MIX / VR700）执行多窗口办公、快速转头停转、双手抓握搬运缩放与透视切换综合测试。 | 必须包含真人佩戴主观眩晕度、边缘色差与文字锐度核验记录。 | 佩戴无果冻摆动（Swim）与边缘拉扯，GPU 占用、整机功耗与帧间隔 P99 全面达到 1.0 目标门限。 |
| **L4.5** | `vultra-compositor` + `xr-monado` (`lumen/l4-multi-form-factors`) | 打通多形态呈现与前沿硬件适配：<br>1. **`vultra-backend-wivrn`（独立主机 + WiVRn + Quest/PICO）**：跳过面板反畸变，合成帧经 `DMA-BUF` 零拷贝直喂主机硬编器，接通远端 `ALPHA_BLEND` 彩色透视与主机物理键鼠协同；<br>2. **`vultra-backend-ar-dp`（USB-C DP 光学 AR 眼镜与分体式算力盒 Puck）**：基于 `NON_DESKTOP` + DRM Lease 独占 `90/120 Hz` 输出，接入 USB HID IMU 与可选**电致变色镜片联动**，启用 `aether.jingtou`（晶透）与窄 FOV 轨道构型，支持摘镜转入低功耗无头 DSH 伴侣态；<br>3. **高阶光学与新旗舰预留（Steam Frame / 超薄双 4K Micro-OLED Pancake）**：预留硬件 `eye_gaze` 注视点单遍采样（Foveated Ray-Cast）、Micro-OLED 亚毫米防烧屏微移与 Pancake 边缘平场/反鬼影 Shader 通道。 | 伴侣模式严禁破坏宿主物理显示器现有会话；未实测标定的硬件特性保持能力门控关闭，不凭空伪造眼动或变色开关。 | 1. 主机连 Quest WiVRn 零 CPU 拷贝、全彩透视与物理键鼠跨窗流畅；<br>2. DP 眼镜与分体连接即插即亮、摘镜平滑退入无头态；<br>3. 模拟/实测眼动注视点采样与 Micro-OLED 防烧屏轨道回归通过。 |

---

## L5：`AG-XRUI` 空间编译器与 DSH 智能体原生桌面闭环

**阶段目标**：在零拷贝保留场景底座之上，接入基于 `@deepseek-ai/dsh` 的认知控制面与 `AG-XRUI` 协议，实现高审美、零帧率抖动、具备硬件级安全边界的智能空间操作系统。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L5.1** | `xr-session-manager` (`lumen/l5-slices`) | 建立快慢双平面内核硬隔离：配置 `xr-realtime.slice`（绑定高性能核，保障追踪与 `Vultra-Direct`）与 `xr-cognitive.slice`（运行 DSH 守护进程，限制能效核、`CPUQuota` 与 `memory.high`）；启用 `ProtectSystem=strict` 与 `InaccessiblePaths` 隔离启动分区与私有标定。 | 认知平面任何崩溃、OOM 或死循环不得影响实时平面帧提交。 | 对 `xr-cognitive.slice` 注入 CPU 100% 满载与 `SIGKILL` 故障时，`Vultra-Direct` 呈现 0 掉帧，微件树自动回收。 |
| **L5.2** | 新组件 `xr-agxrui-bridge` | 用 Rust 实现 `AG-XRUI` 空间协议桥接与编译器：① 只读订阅场景 `Snapshot` 与会话状态，将高频遥测滤波降采样为低频语义事件（静止 0 Token 唤醒）；② 将 Agent 关系型布局意图求解为符合人际距离（`>=0.6m`）、舒适俯仰（`[-25°,+10°]`）与 `>=3.0°` 防遮挡间隙的目标位姿，下发 `40ms` 微错峰临界阻尼过渡事务；③ 实现单次授权 `F_SEAL_WRITE` memfd 视觉快照门卫。 | 默认态严禁抓取任何窗口像素或透视画面；拒绝一切非法几何与未登记样式。 | 离线模糊测试（1000 组随机/对抗性 LLM 输出）100% 被安全钳位或类型化拒绝，零穿模、零贴脸生成。 |
| **L5.3** | `xr-shell` + `xr-spatial-kit` + `xr-environments` (`lumen/l5-aether-ui`) | 实装「天象 · Aether」连续光谱主题体系与安全门控：① 移除传统 2D 明/暗二元开关，内置晴空/流霞/星野/灵透四大天象基准并桥接 XDG Portal `color-scheme` 驱动 2D 应用同频；② 落地三级物质密度 Token（常规窗口、`1.5mm` 云母瞬态微件、无阴影 `0.10` Alpha 水痕预览虚影）与射线指向边框 Fresnel 微高光流动；③ `xr-panel-shell` 独立渲染 **Trusted Spatial Gate** 特权确认卡。 | 严禁加彩色霓虹光晕或卡通形象；Agent 通道发出的模拟点击必须被门控 100% 拒绝；主题损坏自动回退 `aether.qingkong`。 | 视觉截图通过无灰底膜与 APCA `Lc >= 75` 对比度检查；渗透测试验证 Agent 无法自批准 Tier 2 操作；`SpatialUndoStack` 支持 1 帧内回滚布局与主题。 |
| **L5.4** | 新组件 `xr-agent-dsh` | 构建受管 `@deepseek-ai/dsh` 的 `xros` profile：移除通用裸 `dsh-tool-bash`，开发五大强类型 Cordis 插件：`dsh-plugin-vultra-scene`（空间拓扑编舞与微件卡片）、`dsh-plugin-aether-theme`（`< 100ms` 实时天象主题生成、持久化与胶囊绑定）、`dsh-plugin-synapse`（统管五域异构融合总线控制面、容器与远端会话按需调度、通知摘要与验证码直填）、`dsh-plugin-xros-session`（即席设置微件、透视随行及原生工具 `.ctl` 自动挂载）、`dsh-plugin-xros-doctor`（基于 `dsh-goal` 的系统诊断自愈）。 | 支持离线规则反射与局域网/云端模型混合路由；头显高温时自动调低巡检频率。 | DSH `--dump-config` 校验通过，HMR 切换空间胶囊（同步流转窗口布局、天象主题与跨端连接）无内存泄漏、无需重启会话。 |
| **L5.5** | 端到端智能空间与实时天象验收 | 实机验证五大标志性场景：① 一句话将多窗口排布为环绕驾驶舱并一键撤销；② **一句话实时生成专属天象主题（如“雨后青瓷护眼氛围”），验证 `< 100ms` 全空间天穹+玻璃+2D 应用同频流转**；③ 射线指向报错窗口完成指代诊断；④ 透视起身走动收敛为侧边 HUD；⑤ 系统异常自动弹出单键自愈微件。 | AI 编排与主题过渡全过程客户端重绘次数须为 `0`。 | 五大场景实机流畅闭环，空间方位轻提示音与触觉脉冲自然克制，佩戴体验通过。 |
| **L5.6** | 新组件 `xr-synapse` + `dsh-plugin-synapse` (`lumen/l5-synapse-bus`) | 实现「灵犀 · Synapse」五域异构融合总线并接入 DSH 控制面：① 本地虚拟安卓（Waydroid 多窗口模式经 `xr-wayland` 零编码 `DMA-BUF` 直通，无活动窗口由 DSH 自动冻结回收内存）与云端虚拟安卓弹性挂载；② 实体手机双轨接入（iOS BLE ANCS/AMS/HFP 免装通知通话 + Android 局域网 `< 30 ms` 硬解 `NV12 DMA-BUF` 熄屏操控窗、验证码本地直填、手机化身空间触控板）；③ 局域网/远程 Windows 与 macOS 桌面接入（硬解 `DMA-BUF`、YUV 4:4:4 文字保真、RDP `RAIL` 单应用无缝窗口、`libei` 电脑键鼠跨屏飞入与跨五域拖拽投送）。 | 本地通知/验证码/剪贴板严禁经外部公网中转；外发文件、新设备配对与麦克风透传必须走 Tier 2 `Trusted Spatial Gate` 确认。 | 五域表面均以零拷贝 `DMA-BUF` 合入 `vultra-compositor` 单遍采样；DSH 一句话跨端唤醒排布、验证码直填、双手触控缩放与容器空闲零残留内存验收通过。 |

---

## L6：openKylin XR 1.0「澄光」发行版闭包与长稳总验收

**阶段目标**：消除开发态临时构建豁免，形成干净可复现的 openKylin XR 1.0 软件包体系与系统镜像，通过长时佩戴烤机总验收。

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L6.1** | `xr-image-tools` + `openkylin-xr-integration` | 建设自建分层签名软件源 **`xros-apt`**（`Pin-Priority: 995` 强压制策略与全离线快照锁 `repo.lock.json`）；分别输出 **`openkylin-xr-appliance`**（面向一体机/专用空间主机的裁剪直启基座）与 **`openkylin-xr-companion`**（面向 PC/笔记本外接 WiVRn 头显或 DP AR 眼镜的无损共生元包）；所有包在干净环境下不带 `-d` 通过完整 `dpkg-buildpackage` 依赖闭包检查。 | 包安装阶段默认不自启相机或破坏宿主屏幕登录；严禁 `apt upgrade` 将关键图形/媒体包回退至基础源缺陷版本。 | 自建源签名与离线快照复现通过；Appliance 与 Companion 双部署形态安装/升级/卸载全绿，六类标准 2D 应用兼容基准集 100% 通过。 |
| **L6.2** | 全栈桌面组件与系统设置集成 | 落地重组后的微常驻三岛壳层（`xr-panel-shell`）、独立空间键盘（`xr-ime-keyboard` + fcitx5 预编辑跟随）、前后端分离的按需空间系统设置（`xr-settingsd` + `xr-settings` `spatial_applet`，平时常驻 `0 MB`，覆盖网络/音频/电源/XROS 光学追踪标定/DSH 隐私审计账本）、PipeWire 三维点音源、Xwayland 应用兼容，以及 openKylin XR ↔ SteamVR ↔ Android 原槽位安全往返检查。 | 不写入 boot/ABL/DTBO/userdata，仅按既有安全规范更新验证槽位并完整读回校验。 | 全部壳层组件、按需空间设置、原生工具 `.ctl` 控制闭环、中文输入与跨系统往返门禁逐项实测通过。 |
| **L6.3** | 1.0 GA 实机长稳总验收 | 连续 `>= 30` 分钟真实混合负载（多窗口编码 + 浏览器滚动 + 空间影院 + 实景透视 + DSH 空间编排）烤机与真人佩戴终审。 | 任何子系统非零异常退出或资源泄漏均不予晋升 1.0 GA。 | 热稳态无降频雪崩、P99 稳定达标、正常退出后 FastRPC/CDSP/DMA-BUF 全部归零，晋升 1.0 正式基线。 |
