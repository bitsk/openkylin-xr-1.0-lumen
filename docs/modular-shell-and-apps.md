# `xr-shell` 深度解耦、桌面壳层组件、原生系统工具与系统设置/主题管理规范

针对 0.x 阶段源码审计中暴露出的四大结构性痛点——**① `xr-shell` 单仓突破 1.38 万行且强绑 Cairo/Pango C 库；② `xr-files` 等原生工具因缺少公共应用 SDK 被迫自建 1.22 万行渲染栈并走 `GPU → CPU wl_shm` 回读；③ `xr-system-ui` 将高频状态栏/键盘与低频重型系统设置混装常驻；④ 传统 2D 明/暗二元开关与三维晴空环境割裂**——openKylin XR 1.0（Project Lumen）确立以下模块化拆分与系统服务架构。

---

## 1. `xr-shell` 彻底独立拆仓（一拆为四）与新建独立 1.0 仓库

为消除单仓巨石与 `../xr-shell/protocols` 兄弟目录硬耦合，1.0 不再把四部分混装在 `xr-shell` 单仓内，而是拆为独立 Git 仓库（统一汇入 `openkylin-xr-1.0/` 工作区，原 `xr-shell` 退回 0.x 历史归档）：

| 独立仓库 | 原 `xr-shell` / 对应来源 | 1.0 核心职责与瘦身边界 |
| :--- | :--- | :--- |
| **`xr-protocols`**<br>（独立协议与公共 SDK 仓） | `xr-shell/{protocols,component-ipc}` + `xr-files/crates/xr-app-sdk` | 独立发包，消除所有组件对 `../xr-shell/` 的目录依赖。**废除固定三角色硬编码**，升级为开放能力令牌模型：`shell_chrome`、`spatial_applet`、`surface_provider`、`cognitive_agent`，并统一承载 `xr-app-sdk` 与 `xr-app-control.v1`（`.ctl`）协议契约。 |
| **`vultra-compositor`**<br>（硬实时光学合成微内核与多形态后端仓） | `xr-shell/{vultra-gpu,vultra-compositor,vultra-backend-*,src}` | 持有 KMS 原子直显、WiVRn 零拷贝硬编出口、AR DP 租约后端、800 Hz 晚期姿态锁存、`DMA-BUF` 表面池、`AetherUniformBlock` 实时天象光学插值与单遍畸变光线投射 Shader。**彻底剥离 Cairo/Pango/librsvg 链接依赖**。 |
| **`hyperspace-wm`**<br>（纯逻辑空间窗口与场景仲裁仓） | `xr-shell/{hyperspace-scene,hyperspace-wm,xr-shell-raster}` | 纯 Rust 几何、状态机与纯 Rust 字形/SVG 光栅库（核心 WM 零 Vulkan 依赖，毫秒级离线单测）：管理工作区空间胶囊、全局弹出面板频段槽位分配器、双手抓握/缩放、物理键鼠空间漫游、焦点代次 `focus_epoch` 与 `SpatialUndoStack`（涵盖布局与主题状态）。 |
| **`xr-input-avatars`**<br>（空间输入替身独立仓） | `xr-shell/xr-input-avatars` | 将手柄 GLB 模型与手部关节网格渲染解耦为独立可选模块，无手柄或纯凝视/键鼠模式下零资源驻留。 |
| **新建 1.0 独立子系统仓** | 全新 1.0 架构能力 | `xr-agxrui-bridge`（A2XRUI / AG-XRUI 空间编译器，自预研仓迁出独立）、`xr-agent-dsh`（TypeScript DSH `xros` profile 与 5 大 Cordis 插件）、`xr-agent-avatar`（可热插拔 3D 空间伴生体/桌宠）、`xr-synapse`（灵犀五域异构融合总线）、`xr-settings`（按需空间设置前端）。 |

---

## 2. 桌面壳层组件（Desktop Shell Chrome）：按驻留频率与频段重组

按生命周期与故障隔离原则，将桌面壳层重组为三个轻量 `xr-spatial-kit` 客户端（自身不建 GPU 上下文）：

1. **`xr-panel-shell`（常驻三岛任务栏与快捷浮层，单进程 `< 15 MB`）**：
   - 统一持有 `1.72m` 圆弧上的左岛（时钟/天象相位/胶囊标识）、中岛（固定与运行任务栏 + DSH 静默状态微点）和右岛（真实多电芯电量/网络/音量图标）；
   - 点击右岛仅弹出轻量的**快捷面板（Quick Toggles：音量、「天象 · Aether」四相速切、手柄/手势模式、免打扰）**，并承载按需通知气泡与合成器级 **Trusted Spatial Gate** 确认卡。
2. **`xr-ime-keyboard`（独立空间输入法与虚拟键盘）**：
   - 独占 `-11.5°` 下方舒适俯仰频段，仅在活动窗口请求 `text-input-v3` 或用户显式唤出时展开，深度集成 `fcitx5` 中文预编辑与光标旁候选词微浮层。
3. **`xr-launcher`（按需空间应用库与全局意图栏）**：
   - 独占 `+8°` 上方俯仰频段，闲时休眠；顶部搜索框同时作为 `.desktop` 应用检索器与 **DSH 显式自然语言命令入口（支持应用启动、布局指令与一句话实时主题生成）**。

---

## 3. 原生系统工具（Native Spatial Apps）：1.0 范围收敛与下一期（1.1+）规划

> **1.0 范围边界与 1.1+ 原生替代路线**：1.0 阶段聚焦空间操作系统核心底座、双层应用 SDK 契约与 `.ctl` 智能体接口。除系统壳层必选组件（`xr-panel-shell`、`xr-ime-keyboard`、`xr-launcher`、`xr-settings`）及 L2 已打通零拷贝验证基线的 `xr-files` / `xr-cinema`（不再扩写新产品功能）外，**其余衍生原生 XR 桌面应用统一列入 1.1+ 下一期开发**；1.0 阶段日常轻需求通过传统 2D 应用兼容（20 PPD 一体机按 `1280×800`–`1366×854` + `1.15×–1.25×` 大字号分档）与 DSH A2XRUI 即席微件承接。进入 **1.1+** 后，系统性推进**以轻量、PPD 紧凑分辨率、零 `wl_shm` 拷贝的空间原生应用替代高频传统 GTK/Qt/X11 应用**（第一批：`xr-files` 完整版替代传统文件管理器、`xr-terminal` 替代 X11 终端、`xr-cinema` 完整版替代 2D 播放器、`xr-gallery` 替代看图应用、`xr-reader` 替代高频只读场景下启动重型办公套件；第二批：`xr-monitor`、便签/计算器/时钟/主题工坊/硬件自检向导与轻量 DMA-BUF 空间网页视图），同时保留传统 2D 兼容以承接重度专业桌面软件。

### 3.1 Tier-A：声明式轻量空间应用（`spatial_applet` 模式 —— 零 GPU 上下文）
- **1.0 必选交付**：按需系统设置（`xr-settings`，点开秒启、关闭即退、闲时 `0 MB`）与 A2XRUI 即席微件。
- **移入下一期（1.1+）**：空间任务与能效监视器（`xr-monitor`）、原生轻阅读器（`xr-reader`）、空间主题工坊完整预览器、空间计算器、时钟/番茄钟、空间便签与硬件自检向导独立 App。
- **机制与分辨率约束**：仅链接 `xr-spatial-kit` + `xr-protocols`，直接提交声明式控件树交由 `vultra-compositor` 单遍渲染，自动跟随当前「天象 · Aether」光学主题无缝变色；面板光栅倍率严格按 `DeviceCapabilityProfile` 投影 PPD 预算（~20 PPD 一体机 `1.25×–1.4×`，高 PPD 设备再按需放宽），玻璃底板与边框交由合成器解析 SDF，禁止盲目 `2.0×` 超采样。

### 3.2 Tier-B：自定义 GPU 渲染空间应用（`xr-app-sdk` + `DMA-BUF` 零拷贝模式）
- **1.0 保留与沉淀**：
  1. 将 L2 已验证的 `xr-files` 预乘透明 `DMA-BUF` 零拷贝输出、纯 Rust 字形光栅、NEON/AVX2 SIMD Mipmap、SoA 批量射线求交与径向轮盘沉淀入独立仓库 **`xr-protocols/app-sdk`（`xr-app-sdk`）**；
  2. `xr-files` 与 `xr-cinema` 保留为 L2 零拷贝/V4L2 NV12 硬解参考样板与回归基线，1.0 不展开大型功能扩写。
- **移入下一期（1.1+ 原生替代主力）**：**`xr-files` 完整空间文件管理器**、**3D 空间相册（`xr-gallery`）**、**完整产品化空间播放器/全景球幕影院（`xr-cinema`）**、**原生雾银透明空间终端（`xr-terminal`）**及**轻量 DMA-BUF 零拷贝空间网页/信息视图壳**；全部按投影 PPD 预算输出缓冲分辨率、静止零提交、零 Xwayland 依赖。

### 3.3 全系统标配：`xr-app-control.v1`（`.ctl` 结构化智能体接口）
推广标准化本地控制端点（`$XDG_RUNTIME_DIR/<app>/control.sock`，权限 `0600`），供 **DSH** 自动发现并直接调用原生工具的 `status / search / open / set_view / undo` 事务接口，免除脆弱的屏幕模拟点击。

---

## 4. 系统设置与「天象 · Aether」统一主题管理中心（`xr-settingsd` + `xr-settings`）

采用 **“常驻极简配置与天象守护后端 + 闲时 0 MB 按需空间前端 + AI 即席微件”** 架构：

```text
  [xr-panel-shell 天象速切]      [xr-settings 按需空间设置应用]      [DSH 实时天象生成 / 即席微件]
              │                           │ (spatial_applet, 常驻 0 MB)              │
              └───────────────────────────┼──────────────────────────────────────────┘
                                          ▼
                  +---------------------------------------------------------------+
                  |        xr-settingsd (集成于会话控制层的统一配置与主题权威)      |
                  |  1. 「天象 · Aether」主题引擎 (xr-aether/1.0，替代传统明暗开关):|
                  |     - 管理四大官方天象基准 (晴空 / 流霞 / 星野 / 灵透)         |
                  |     - 校验并持久化 Agent 生成主题 ($XDG_DATA_HOME/xr/themes)   |
                  |     - 联动 vultra-compositor AetherUniformBlock 与大气散射天穹 |
                  |     - 桥接 XDG Portal color-scheme 驱动 2D GTK/Qt 明暗同频     |
                  |  2. 传统 OS 域: NetworkManager / BlueZ / PipeWire / 电芯电源   |
                  |  3. XROS 空间硬件域: 瞳距 / 透视双敲 / 地面归中 / 追踪健康度   |
                  |  4. 空间智能隐私域: DSH 模型路由 / 权限门控 / 视觉快照审计账本 |
                  +---------------------------------------------------------------+
```

### 天象包标准目录与回退保障（`xr-aether/1.0`）
每个空间主题（含内置与 Agent 生成持久化主题）以自包含声明式清单描述，不含可执行代码或外部脚本：
- `theme.json`：记录 schema 版本、语义名称、`sky_field`（等距柱状贴图相对路径 + SHA-256，或纯程序化球面大气散射参数）、`glass_optics`（经 OKLCH/APCA 校验的三级玻璃材质与前景/强调色线性分量）、`app_bridge`（`prefer-light` / `prefer-dark` 与终端调色板映射）及可选 `audio_ambience` 音色 ID；
- **故障零黑屏承诺**：当自定义主题缺失文件、摘要不符或对比度校验越界时，`xr-settingsd` 与 `vultra-compositor` 立即原子回退至内置 `aether.qingkong` 基准，绝不阻塞会话启动或帧提交。
