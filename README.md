# openKylin XR 1.0 预研工程 · 代号「澄光」（Project Lumen）

> **代号释义（Lumen · 澄光）**
> 1. **光学直通（Optical Directness）**：光子从应用 `DMA-BUF` 经单遍畸变视线投射直达双目面板，砍掉中间未畸变双眼巨图的反复读写与二次滤波模糊，光路澄澈透明；
> 2. **极致能效（lm/W）**：流明每瓦是发光能效的物理度量，直指 1.0 摘除桌面态重型外部合成器冗余开销、压降整机热功耗、让一体机回归冷静长续航的核心工程使命；
> 3. **无形智能（Ambient Intelligence）**：延续「晴空（Qingkong）」雾银清透美学，以 **DSH + AG-XRUI** 驱动的空间智能不造喧宾夺主的卡通形象或霓虹光污染，如澄明微光般随指代而现、事毕即散。

---

## 1. 从 0.x Alpha 到 1.0 Lumen 的代际跨越

当前工作区维护的 **0.x Alpha 预览版** 已跑通 MIX（SM8250 / A081）主线内核、QVR/手柄/手势追踪、透视相机流以及 Rust 版 HyperSpace 桌面闭环，但受限于早期集成路径，存在显著的性能与交互天花板。**1.0 Lumen** 在保留现有硬件驱动与桌面交互资产的基础上，对渲染合成链路与智能交互范式进行彻底重构：

| 核心维度 | 0.x Alpha 预览版现状 | 1.0 Project Lumen（澄光）目标架构 |
| :--- | :--- | :--- |
| **合成与显示链路** | `xr-wayland (SHM 拷贝)` → `xr-shell (画双眼投影缓冲 ~235 ms/s)` → `SteamVR vrcompositor (二次畸变合成 ~303 ms/s)` → KMS | **四频解耦 + 单遍光线投射直显（`Vultra-Direct`）**：日常桌面摘除 `vrcompositor`，在最终畸变 Pass 中用视线射线直接采样客户端 `DMA-BUF` 并实时解算晴空 SDF 玻璃直写 KMS |
| **Monado 角色定位** | 仅启用 `driver_monado` 给 SteamVR 喂设备数据，原生 OpenXR 与合成能力关闭 | **Monado 为骨，Vultra 为魂**：全面扶正 `xrt_device`（含姿态预测与刚体外参）+ `oxr/ipc`（原生承载第三方 OpenXR 3D 应用），`Vultra-Direct` 接管 `xrt_compositor`；SteamVR 退为按需游戏兼容模式 |
| **窗口与视频传输** | CPU `wl_shm` 整窗快照复制 + 图集扩边上传，静止窗口转头仍全幅重绘双眼 | `zwp_linux_dmabuf_v1`（含 Adreno UBWC 压缩修饰符）+ `drm_syncobj` 显式同步 + V4L2 NV12 直采；静止窗口 **0 字节上传、0 应用重绘** |
| **多任务共存能力** | `xr-shell` 只是普通前台 OpenXR 应用，运行原生 3D XR 程序须退桌面让出会话 | **真·空间多任务同场混排**：2D Wayland 窗口、3D OpenXR 应用图层与 AI 空间微件在同一个系统合成器内以 72/90 Hz 同场单遍合成 |
| **空间智能与桌面管理** | 手动射线摆窗，无系统级 AI 协同 | **DSH（`xros` profile）+ `AG-XRUI` 协议**：快慢双平面硬隔离，支持关系型多窗口球面编舞、指代消解（指哪问哪）、生成式雾银微件、虚影预演与系统故障自愈 |
| **文字画质与跟手度** | 投影 + 畸变双重纹理重采样，桌面 P99 `18.17 ms`、透视 `~64 Hz` | **物理极限单次采样** + 发光前 `2.5~3.0 ms` 硬实时晚期姿态锁存（Late Latching），P99 严格收敛至单帧预算内 |

---

## 2. 目录结构与文档索引

本目录作为 **Codex 推进 1.0 研发的总控台**，所有规范、里程碑与机器可读进度集中在此维护：

- [`AGENTS.md`](AGENTS.md)：**Codex 必读宪章**——0.x 基线保护规则、`lumen/*` 分支/Worktree 隔离约定、架构红线与四级验收门禁。
- [`MILESTONES.md`](MILESTONES.md)：**L0–L6 里程碑与原子任务分解表**——明确每个子任务的仓库落点、输入输出契约、非目标边界与实机 A/B 验收标准。
- [`ROADMAP.json`](ROADMAP.json)：**机器可读状态账本**——记录 0.x 实测基线指标、`L0`–`L6` 任务依赖有向无环图（DAG）、新增/演进组件清单及当前执行状态。
- [`docs/architecture-1.0.md`](docs/architecture-1.0.md)：**XROS 1.0 底层系统与图形架构设计**——四频异步解耦、`Monado + Vultra-Direct` 深度融合、单遍畸变光线投射 Shader、DMA-BUF 显式同步与 `cgroups v2` 资源隔离。
- [`docs/ag-xrui-and-dsh.md`](docs/ag-xrui-and-dsh.md)：**AG-XRUI v0.1 协议与 DSH 认知控制面规范**——从 2D AG-UI 到三维空间操作系统的五大跃迁、空间语义编译器（`xr-agxrui-bridge`）、三级权限沙箱与 DSH Cordis 插件体系。
- [`docs/modular-shell-and-apps.md`](docs/modular-shell-and-apps.md)：**`xr-shell` 深度解耦、桌面壳层组件、原生系统工具双层 SDK 与系统设置架构规范**——将巨石 Shell 拆分为微内核合成器与纯逻辑窗口管理器，定义 `spatial_applet` 轻量应用、`xr-app-sdk` 零拷贝重应用、`xr-app-control.v1` 智能控制接口及前后端分离的 `xr-settings`。
- [`docs/spatial-aesthetics-lumen.md`](docs/spatial-aesthetics-lumen.md)：**晴空·澄光空间设计美学规范**——去拟人化光影存在感、三级物质密度、球面测地线微错峰编舞、人际距离学护栏与双模环境自适应。
- [`prototypes/`](prototypes/)：供 `L0` 阶段存放独立协议 Schema、解析几何求解器与单遍畸变 Shader 离线验证基准的沙箱目录。

---

## 3. Codex 启动建议顺序

1. 先阅读 [`AGENTS.md`](AGENTS.md) 与 [`ROADMAP.json`](ROADMAP.json)，确认当前处于 `L0`（契约、探针与沙箱初始化）。
2. 按 **`L0` → `L1` & `L2`（可并行） → `L3` → `L4` → `L5` → `L6`** 的拓扑顺序推进：
   - 先用 `L0.2` 固化端到端 GPU/功耗/帧耗时测量工具，并用 `L1.3` 完成单层复用对照实验；
   - 再通过 `L2`（DMA-BUF 零拷贝）与 `L3`（原生 `xr-monado` 替换桌面态 `vrcompositor`）分步兑现确定性收益，每次独立归因；
   - 随后合龙 `L4`（`Vultra-Direct` 单遍畸变直显）与 `L5`（`DSH + AG-XRUI` 智能空间桌面），最终在 `L6` 完成 1.0 发行版闭包验收。
