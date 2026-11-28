# `xr-shell` 深度解耦、桌面壳层组件、原生系统工具与系统设置/主题管理规范

针对 0.x 阶段源码审计中暴露出的四大结构性痛点——**① `xr-shell` 单仓突破 1.38 万行且强绑 Cairo/Pango C 库；② `xr-files` 等原生工具因缺少公共应用 SDK 被迫自建 1.22 万行渲染栈并走 `GPU → CPU wl_shm` 回读；③ `xr-system-ui` 将高频状态栏/键盘与低频重型系统设置混装常驻；④ 传统 2D 明/暗二元开关与三维晴空环境割裂**——openKylin XR 1.0（Project Lumen）确立以下模块化拆分与系统服务架构。

---

## 1. `xr-shell` 本体“一拆为四”：微内核化与零 C 图形库污染

| 拆分后模块 | 原 `xr-shell` 对应代码 | 1.0 核心职责与瘦身边界 |
| :--- | :--- | :--- |
| **`xr-protocols`**<br>（独立零依赖协议与客户端 SDK） | `protocols/` | 脱离 `xr-shell` 独立发包，消除相邻仓库编译期的兄弟目录源码强依赖。**废除固定的三角色硬编码（`dock`/`system_ui`/`window_server`）**，升级为开放能力令牌模型：`shell_chrome`、`spatial_applet`、`surface_provider`、`cognitive_agent`。 |
| **`vultra-compositor`**<br>（硬实时光学合成微内核） | `gpu.rs`、`renderer.rs`、`timeline.rs` + `xr-monado` 直显后端 | **仅保留 `< 3500` 行高可靠硬实时代码**：持有 KMS 原子直显、800 Hz 晚期姿态锁存、`DMA-BUF` 表面池、`AetherUniformBlock` 实时天象光学插值与单遍畸变光线投射 Shader。**彻底剥离 `raster.rs`（移除 Cairo/Pango/librsvg 链接依赖）**，字形与矢量光栅改由客户端纯 Rust 库或独立异步图集服务通过只读缓冲提供。 |
| **`hyperspace-wm`**<br>（纯逻辑空间窗口与场景仲裁器） | `desktop.rs`、`spatial_ui.rs`、`taskbar_follow.rs`、`recenter.rs` | 纯 Rust 几何与状态机库（零 Vulkan 依赖，毫秒级纯离线单测）：管理工作区空间胶囊、全局弹出面板频段槽位分配器（根治键盘与启动器前后遮挡）、双手抓握/缩放、焦点代次 `focus_epoch` 与 `SpatialUndoStack`（涵盖布局与主题状态）。 |
| **`xr-input-avatars`**<br>（空间输入替身插件） | `controller_model.rs`、`hand_model.rs` | 将手柄 GLB 模型与手部关节网格渲染从核心合成循环解耦为按需加载的独立渲染层/数据模块，无手柄或纯凝视模式下零资源驻留。 |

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

## 3. 原生系统工具（Native Spatial Apps）：双层 SDK 与统一 `.ctl` 接口

### 3.1 Tier-A：声明式轻量空间应用（`spatial_applet` 模式 —— 零 GPU 上下文）
- **适用工具**：系统设置（`xr-settings`）、空间任务与能效监视器（`xr-monitor`）、空间主题工坊预览器、空间计算器、时钟/番茄钟、便签与硬件自检向导。
- **机制**：仅链接 `xr-spatial-kit` + `xr-protocols`（二进制 1~2 MB，点开秒启、关闭即退），直接提交声明式控件树交由 `vultra-compositor` 单遍渲染，自动跟随当前「晴空 2.0」或 Agent 实时生成的玻璃光学主题无缝变色。

### 3.2 Tier-B：自定义 GPU 渲染空间应用（`xr-app-sdk` + `DMA-BUF` 零拷贝模式）
- **适用工具**：`xr-files`（空间文件：6 卡货架、3D 星图与全息模型检视）、`xr-cinema`（空间影院：NV12 零拷贝与球幕切换）、`xr-terminal`（原生雾银透明空间终端）、3D 空间相册。
- **1.0 核心升级**：
  1. `xr-files` 的 `wgpu`（Vulkan）画布直接导出预乘透明 `DMA-BUF`，彻底淘汰 `wl_shm` CPU 像素回读；
  2. 将 `xr-files` 已验证的纯 Rust 字形光栅、NEON/AVX2 SIMD Mipmap、SoA 批量射线求交与六扇区径向轮盘沉淀为共享 **`xr-app-sdk`**，并自动订阅 `xr-theme/2.0` 令牌使自定义渲染工具与系统天光色温保持一致。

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
