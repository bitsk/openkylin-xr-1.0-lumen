# openKylin XR 1.0 预研工程 · 代号「澄光」（Project Lumen）

> **代号与产品矩阵释义**
> - **研发代号：`Project Lumen · 澄光`** —— 寓意光子从应用 `DMA-BUF` 经单遍畸变视线投射直达双目面板（零中间巨图损耗）、追求极致每瓦流明能效（`lm/W`），以及澄明无形的空间智能交互。
> - **1.0 五大核心技术品牌（十字无重字命名矩阵）**：
>   - **寰宇 · HyperSpace** · 空间桌面与纯逻辑窗口/工作区仲裁器（`hyperspace-wm`）—— 纳二维与三维万窗于无界寰宇
>   - **曜镜 · Vultra** · 硬实时单遍畸变光线投射直显合成微内核（`vultra-compositor`）—— 如曜石明镜，单次光学采样纤毫毕现
>   - **天象 · Aether** · 全天候连续光谱空间主题系统（`xr-aether`）—— 取代传统明/暗二元开关，涵盖晴空/流霞/星野/灵透/晶透及实时演化
>   - **知微 · Cortex** · 空间认知智能中枢（底层由 **DSH** 引擎与 **AG-XRUI** 协议驱动）—— 见微知著，随视线指代无形编排桌面与自愈系统
>   - **灵犀 · Synapse** · 五域异构空间融合总线（`xr-synapse`，受控于知微插件）—— 心有灵犀，打通本地/云端安卓、实体手机与远程 Win/Mac 万端突触

---

## 1. 从 0.x Alpha 到 1.0 Lumen 的代际跨越

| 核心维度 | 0.x Alpha 预览版现状 | 1.0 Project Lumen（澄光）目标架构 |
| :--- | :--- | :--- |
| **合成与显示链路** | `xr-wayland (SHM 拷贝)` → `xr-shell (画双眼投影缓冲 ~235 ms/s)` → `SteamVR vrcompositor (二次畸变合成 ~303 ms/s)` → KMS | **四频解耦 + 单遍光线投射直显（`vultra-compositor`）**：日常桌面摘除 `vrcompositor`，在最终畸变 Pass 中用视线射线直接采样客户端 `DMA-BUF` 并原位解算光学玻璃 SDF 直写 KMS |
| **`xr-shell` 与组件解耦** | 单仓 `1.38 万行` 巨石进程，强绑 Cairo/Pango C 库，写死 3 个特权角色；系统设置与状态栏混装常驻 | **一拆为四**（`xr-protocols` / `vultra-compositor` / `hyperspace-wm` / `xr-input-avatars`），剥离 Cairo/Pango；重组微常驻三岛 `xr-panel-shell`、独立 `xr-ime-keyboard` 与闲时 `0 MB` 按需 `xr-settings` |
| **Monado 角色定位** | 仅启用 `driver_monado` 给 SteamVR 喂设备数据，原生 OpenXR 与合成能力关闭 | **Monado 为骨，Vultra 为魂**：全面扶正 `xrt_device`（含前向预测与刚体外参）+ `oxr/ipc`（原生承载第三方 3D OpenXR 应用），`Vultra` 接管合成后端；SteamVR 退为按需游戏兼容租约模式 |
| **原生系统工具生态** | `xr-files` 被迫自建 `1.22 万行` 渲染栈并走 `GPU → CPU wl_shm` 回读 | **双层应用 SDK + 统一 `.ctl` 智能接口**：Tier-A 轻量 `spatial_applet`（0 自建 GPU，百行代码写工具）+ Tier-B `xr-app-sdk`（`DMA-BUF` 直出，共享 SIMD/字形/轮盘），标配 `xr-app-control.v1` 供 DSH 直接操控 |
| **空间主题体系** | 静态单一「晴空」贴图 + 割裂的传统 2D 明/暗二元开关 | **「天象 · Aether」连续光谱主题系统**：废除机械明/暗开关，联动远景天穹、光学玻璃、2D Portal 配色与微声场；支持 **DSH 实时主题生成**（经 OKLCH/APCA 对比度编译器兜底，`< 100ms` 生效） |
| **空间智能与桌面管理** | 手动射线摆窗，无系统级 AI 协同 | **DSH（`xros` profile）+ `AG-XRUI` 协议**：快慢双平面硬隔离，支持关系型多窗口球面编舞、即席设置微件、指代消解、虚影预演与系统故障自愈 |
| **openKylin 3.0 系统基座** | 沿用通用 PC UKUI 镜像并默认依赖官方源包，启动 XR 时靠脚本强停 `kylin-wlcom` | **原生空间直启基座 + 自建 `xros-apt` 软件源**：移除 `lightdm`/2D 合成器/屏保锁屏并补齐 2D 兼容桩；**不盲信现有源软件质量**，对存在缺陷或滞后的图形/Wayland/音视频栈直接精选上游独立打包并通过 APT Pinning 强压制 |
| **多硬件形态与部署覆盖** | 逻辑分散在 MIX 单机脚本与早期实验入口，窄视场眼镜无自适应 | **一套核心通吃三大主力形态**：通过 `DeviceCapabilityProfile` 统一驱动 **① 一体机原生直驱**、**② 独立主机 + WiVRn + Quest/PICO（硬编零拷贝 + 物理键鼠空间漫游）**、**③ USB-C DP 光学 AR 眼镜（`90/120Hz` DRM Lease + 晶透加法光学 + 窄 FOV 轨道编舞）** |
| **异构生态与跨端融合互联** | 佩戴头显时与手机/外部电脑割裂，无移动应用与跨桌面融合总线 | **「灵犀 · Synapse」五域异构融合总线（由 DSH 插件统管调度）**：统一将 **① 本地虚拟安卓（Waydroid 多窗口零编码 `DMA-BUF`）**、**② 实体手机**、**③ 云端虚拟安卓**、**④/⑤ 局域网与远程 Windows / macOS（YUV444 高清流 + RDP 单应用无缝窗口）** 融入同一三维空间 |

---

## 2. 目录结构与文档索引

- [`AGENTS.md`](AGENTS.md)：**Codex 必读宪章**——0.x 基线保护规则、`lumen/*` 分支/Worktree 隔离约定、架构红线、上游独立打包授权与跨硬件中立原则。
- [`MILESTONES.md`](MILESTONES.md)：**L0–L6 里程碑与原子任务分解表**——明确每个子任务的仓库落点、输入输出契约、非目标边界与多形态验收标准。
- [`ROADMAP.json`](ROADMAP.json)：**机器可读状态账本**——记录 0.x 实测基线指标、`L0`–`L6` 任务依赖图、多硬件后端矩阵及当前执行状态。
- [`docs/architecture-1.0.md`](docs/architecture-1.0.md)：**XROS 1.0 底层系统与图形架构设计**——四频异步解耦、`Monado + vultra-compositor` 深度融合、单遍畸变光线投射 Shader、DMA-BUF 显式同步与 `cgroups v2` 资源隔离。
- [`docs/multi-hardware-form-factors.md`](docs/multi-hardware-form-factors.md)：**多硬件形态统一架构规范**——一体机直驱、独立主机 + WiVRn 无线头显、USB-C DP 光学 AR 眼镜及 Steam Frame / 分体算力盒 / 超薄 Micro-OLED 适配设计。
- [`docs/cross-device-fusion-bus.md`](docs/cross-device-fusion-bus.md)：**「灵犀 · Synapse」跨设备空间融合总线规范**——手机通知智能分级投射、零拷贝手机真机操控窗、手机化身触控板与电脑键鼠/文件/声场跨端协同。
- [`docs/modular-shell-and-apps.md`](docs/modular-shell-and-apps.md)：**`xr-shell` 深度解耦、桌面壳层组件、双层原生工具 SDK、系统设置与「天象 · Aether」主题管理规范**。
- [`docs/openkylin-base-tailoring.md`](docs/openkylin-base-tailoring.md)：**openKylin 3.0 空间系统基座裁剪、影响评估与传统 2D 应用兼容保障规范**——显示管理器/屏保/锁屏/UKUI 守护进程裁剪矩阵、D-Bus 兼容桩与六大 2D 应用回归基准。
- [`docs/ag-xrui-and-dsh.md`](docs/ag-xrui-and-dsh.md)：**AG-XRUI v0.1 协议与 DSH 认知控制面规范**——五大空间跃迁、空间语义与光学主题编译器（`xr-agxrui-bridge`）、三级权限沙箱与 DSH Cordis 插件体系。
- [`docs/spatial-aesthetics-lumen.md`](docs/spatial-aesthetics-lumen.md)：**澄光美学与「天象 · Aether」空间主题及实时生成规范**——无形光影存在感、三级物质密度、球面测地线微错峰编舞、天象四相基准与 Agent 实时主题合成。
- [`prototypes/`](prototypes/)：供 `L0` 阶段存放独立协议 Schema、解析几何求解器、Aether 色彩对比度编译器与性能采集探针的沙箱目录。

---

## 3. Codex 启动建议顺序

1. 先阅读 [`AGENTS.md`](AGENTS.md) 与 [`ROADMAP.json`](ROADMAP.json)，确认当前处于 `L0`（契约、探针与沙箱初始化）。
2. 按 **`L0` → `L1` & `L2`（可并行） → `L3` → `L4` → `L5` → `L6`** 的拓扑顺序推进：
   - 先用 `L0` 固化 `lumen-bench` 探针、微内核解耦 Trait、`AG-XRUI` 与 `Aether` 主题编译器离线契约；
   - 并行推进 `L1`（`xr-shell` 四拆与单层对照实测）与 `L2`（`xr-wayland` / `xr-files` / `xr-cinema` 全链路 `DMA-BUF` 零拷贝及 `xr-app-sdk` 抽取）；
   - 再经 `L3`（扶正原生 `xr-monado` 去桌面 SteamVR）与 `L4`（`vultra-compositor` 单遍畸变直显与天象动态光学插值）兑现极致能效与画质；
   - 最后在 `L5` 合龙 `DSH + AG-XRUI` 智能编排与实时天象生成，于 `L6` 完成按需 `xr-settings` 与 1.0 GA 发行版总验收。
