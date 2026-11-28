# `xr-shell` 深度解耦、桌面壳层组件、原生系统工具与系统设置架构规范

针对 0.x 阶段源码审计中暴露出的三大结构性耦合——**① `xr-shell` 单仓突破 1.38 万行且强绑 Cairo/Pango C 库；② `xr-files` 等原生工具因缺少应用级空间 SDK 被迫自建 1.2 万行渲染栈并走 `GPU → CPU wl_shm` 回读；③ `xr-system-ui` 将高频状态栏/键盘与低频重型 Wi-Fi/系统设置混装常驻**——openKylin XR 1.0（Project Lumen）确立以下模块化拆分与生态分层设计。

---

## 1. `xr-shell` 本体“一拆为四”：微内核化与零 C 图形库污染

0.x 的 `xr-shell` 同时承担了底层图形合成、CPU 字形光栅、桌面窗口管理策略、手柄/手势 3D 模型加载以及跨仓私有协议定义五项职责。1.0 将其彻底拆分为四个边界清晰、可独立测试演进的模块/包：

| 拆分后模块 | 原 `xr-shell` 对应代码 | 1.0 核心职责与瘦身边界 |
| :--- | :--- | :--- |
| **`xr-protocols`**<br>（独立零依赖协议与客户端 SDK） | `protocols/` | 脱离 `xr-shell` 独立发包，消除相邻仓库编译期的兄弟目录源码强依赖。**废除固定的三角色硬编码（`dock`/`system_ui`/`window_server`）**，升级为开放能力令牌模型：`shell_chrome`、`spatial_applet`、`surface_provider`、`cognitive_agent`。 |
| **`vultra-compositor`**<br>（硬实时光学合成微内核） | `gpu.rs`、`renderer.rs`、`timeline.rs` + `xr-monado` 直显后端 | **仅保留 `< 3500` 行高可靠硬实时代码**：持有 KMS 原子直显、800 Hz 晚期姿态锁存、`DMA-BUF` 表面池与单遍畸变光线投射 Shader。**彻底剥离 `raster.rs`（移除 Cairo/Pango/librsvg 链接依赖）**，字形与矢量光栅改由客户端纯 Rust 库或独立异步图集服务通过只读缓冲提供。 |
| **`hyperspace-wm`**<br>（纯逻辑空间窗口与场景仲裁器） | `desktop.rs`、`spatial_ui.rs`、`taskbar_follow.rs`、`recenter.rs` | 纯 Rust 几何与状态机库（零 Vulkan 依赖，毫秒级纯离线单测）：管理工作区空间胶囊、全局弹出面板频段槽位分配器（根治键盘与启动器前后打架）、双手抓握/缩放、焦点代次 `focus_epoch` 与 `SpatialUndoStack`。 |
| **`xr-input-avatars`**<br>（空间输入替身插件） | `controller_model.rs`、`hand_model.rs` | 将手柄 GLB 模型与手部关节网格渲染从核心合成循环解耦为按需加载的独立渲染层/数据模块，无手柄或纯凝视模式下零资源驻留。 |

---

## 2. 桌面壳层组件（Desktop Shell Chrome）：按驻留频率重组

0.x 中三岛任务栏被拆散在 `xr-dock`（左/中岛）、`xr-system-ui`（右状态岛）与 `xr-shell`（圆弧跟随计算）三处，而输入法键盘又与 Wi-Fi 扫描绑在同一进程。1.0 按**常驻生命周期与空间频段**重组为三个轻量组件（均基于 `xr-spatial-kit` 保留节点，不自建 GPU 上下文）：

1. **`xr-panel-shell`（常驻三岛任务栏与快捷控制浮层，单进程 `< 15 MB`）**：
   - 统一持有 `1.72m` 圆弧上的左岛（时钟/环境/胶囊标识）、中岛（固定与运行任务栏 + DSH 静默状态微点）和右岛（真实多电芯电量/网络/音量图标）；
   - 点击右岛仅弹出轻量的**快捷开关面板（Quick Toggles：音量、透视/晴空切换、手柄/手势切换、免打扰）**与按需通知/剪贴板气泡，绝不在该进程内执行重型网络扫描或复杂设置页面渲染。
2. **`xr-ime-keyboard`（独立空间输入法与虚拟键盘）**：
   - 独占 `-11.5°` 下方舒适俯仰频段，仅在活动窗口请求 `text-input-v3` 或用户显式唤出时展开，深度集成 `fcitx5` 中文预编辑（Preedit）与光标旁候选词微浮层，输入法异常重启不影响任务栏与状态岛。
3. **`xr-launcher`（按需空间应用库与全局意图栏）**：
   - 独占 `+8°` 上方俯仰频段，平时零渲染开销；顶部搜索框同时作为 `.desktop` 应用快速检索器与 **DSH 显式自然语言命令框（空间版 Spotlight）**。

---

## 3. 原生系统工具（Native Spatial Apps）：双层应用模型与统一 `.ctl` 接口

为避免每个原生工具都像 0.x 的 `xr-files` 一样被迫重写上万行自定义渲染、字形光栅与 `GPU → CPU wl_shm` 像素回读代码，1.0 建立**双层原生空间应用开发模型**，并抽取公共 **`xr-app-sdk`**：

### 3.1 Tier-A：声明式轻量空间应用（`spatial_applet` 模式 —— 零 GPU 上下文）
- **定位**：系统设置（`xr-settings`）、空间任务与能效监视器（`xr-monitor`）、空间计算器、空间时钟/计时器、空间便签与硬件自检向导。
- **机制**：应用二进制仅依赖 `xr-spatial-kit` 与 `xr-protocols`（体积 1~2 MB，平时不运行，点开秒启），通过 `SceneTransaction` 直接提交控件树，由 `Vultra-Direct` 原生单遍渲染。
- **收益**：几百行纯业务逻辑即可交付一个完整空间工具，自动继承晴空·澄光光学玻璃质感、双目 Fresnel 高光、单次采样文字锐度与标准三维按键行程。

### 3.2 Tier-B：自定义 GPU 渲染空间应用（`xr-app-sdk` + `DMA-BUF` 零拷贝模式）
- **定位**：
  - **`xr-files`（空间文件）**：6 卡透明货架、3D 体积星图（`treemap3d`）、GLB/STL/OBJ 全息模型旋转检视；
  - **`xr-cinema`（空间影院）**：V4L2 硬件解码 NV12 零拷贝流、平面巨幕与 180°/360° 球幕切换；
  - **`xr-terminal`（原生空间终端）**：GPU 字形网格直出、支持透明雾银背景与报错行空间指代定位；
  - **空间相册 / 3D 检视器**。
- **1.0 关键升级**：
  1. **消灭 CPU 回读**：`xr-files` 的 `wgpu`（Vulkan）画布直接导出预乘透明 `DMA-BUF` 交由 `Vultra-Direct` 单遍采样，砍掉 `0.x` 的 `wl_shm` CPU 拷贝链路；
  2. **沉淀公共 `xr-app-sdk`**：将 `xr-files` 已验证的纯 Rust 字形 + NEON/AVX2 SIMD Mipmap 生成器、SoA 批量射线求交、六扇区手腕径向轮盘（`RadialMenu`）与跨目录暂存/撤销框架提炼为共享 SDK，供所有 Tier-B 工具直接复用。

### 3.3 原生工具标配：`xr-app-control.v1` 结构化智能体接口
将 `xr-files` 首创的本地控制端点（`$XDG_RUNTIME_DIR/<app>/control.sock`，权限 `0600`）提升为全系统原生工具标准：
- 每个原生工具启动后自动暴露自描述 JSON-RPC / 命令契约（如 `status`、`search`、`open`、`set_view`、`undo`）；
- **DSH（`xros` profile）** 通过文件描述符发现机制自动将其注册为强类型工具——用户发出跨应用指令（如 *“在空间文件里找出今天构建的日志，并在右侧打开终端定位错误”*）时，Agent 直接通过结构化协议驱动应用，**无需脆弱缓慢的屏幕 OCR 与模拟鼠标点击**。

---

## 4. 系统设置（`xr-settings`）：前后端彻底分离与“微件化即席设置”

传统桌面将所有设置面板塞进重型常驻进程，或做成按钮极小、缺乏 XR 硬件能力的传统 2D GTK/Qt 窗口。1.0 采用 **“无头配置守护后端 + 按需声明式空间前端 + AI 微件直通”** 三位一体架构：

```text
   [xr-panel-shell 快捷开关]      [xr-settings 按需空间设置应用]      [DSH / AG-XRUI 即席设置微件]
               │                           │ (用完即退, 常驻 0 MB)                  │
               └───────────────────────────┼────────────────────────────────────────┘
                                           ▼ (强类型事务与状态订阅 IPC)
                   +-------------------------------------------------------+
                   |        xr-settingsd (联合 xr-session-manager)          |
                   |  - 传统 OS 域: NetworkManager / BlueZ / PipeWire / 电源 |
                   |  - XROS 空间域: 光学瞳距 / 透视与双敲 / 地面与归中标定  |
                   |                手柄与手势模式 / 传感器与热控诊断       |
                   |  - 空间智能域: DSH 模型路由 / 权限分级 / 视觉快照审计账 |
                   +-------------------------------------------------------+
```

1. **后端统一收口（`xr-settingsd`）**：将原先耦合在 `xr-system-ui` 内的 `wifi.rs`、`network.rs`、电源电芯聚合逻辑剥离下沉，结合 `/run/xr-session/controls.sock`，提供带 Polkit/PeerCred 鉴权、参数合法性校验与失败自动回滚的统一配置服务。
2. **专属空间硬件与隐私面板**：原生覆盖传统 2D Linux 控制中心缺失的核心头显设置——透视新鲜度与双敲阈值校准、守护边界/地面高度重置、CDSP/IMU 实时健康度，以及 **AI 隐私透明账本**（逐条可查 DSH 何时申请过单帧画面或执行过系统变更，支持一键吊销权限）。
3. **按需前端 + AI 即席微件化**：
   - 完整 `xr-settings` 采用 Tier-A `spatial_applet` 模式构建（双栏雾银卡片导航，平时完全不驻留内存）；
   - 当用户通过语音向 DSH 提出局部设置诉求（如 *“连一下访客 Wi-Fi”* 或 *“校准一下地面高度”*）时，无需打开整套设置中心，DSH 直接通过 `AG-XRUI` 投出一张仅含当前所需控件的 `lumen.mist_card` 轻量微件，交互完成自动消散。
