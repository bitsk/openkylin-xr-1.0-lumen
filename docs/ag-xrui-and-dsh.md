# 「知微 · Cortex」空间认知智能中枢：A2XRUI / AG-XRUI 组件协议与 DSH 深度场景规范

本文档定义 openKylin XR 1.0 的核心智能品牌 **「知微 · Cortex」**——即如何以 **DSH（`@deepseek-ai/dsh`）** 为认知推理内核、以 **A2XRUI / AG-XRUI（Agent-to-XR User Interface & Interaction Protocol）** 为空间交互与声明式组件神经脉络、以可热插拔 3D 伴生体（`xr-agent-avatar`）为空间存在锚点，实现“见微知著、自然陪伴、精准编排”的智能空间桌面管理、实时天象主题生成、五域异构总线调度与系统自治自愈。

---

## 1. 协议定位：融合 AG-UI 事件流与 A2UI 声明式组件树 → 三维空间 A2XRUI / AG-XRUI

在现代智能体协议栈中，**MCP** 连接工具，**A2A/ACP** 连接智能体，**AG-UI** 解决了智能体与前端之间的双向事件流与状态增量同步，而 **A2UI** 确立了安全、跨平台的声明式生成式组件目录（Adjacency-List Surface Tree + Data Model Binding）。

面向三维空间操作系统，**A2XRUI / AG-XRUI v0.1** 将两者统一升维为空间严格超集（保留 AG-UI 基础事件兼容 DSH Web/调试端，扩展 `xr.*` 空间事件族与受控空间组件目录），完成五大核心跃迁：
1. **关系型空间锚点**：Agent 仅输出拓扑关系与编舞模板，绝不直接计算裸三维笛卡尔坐标或四元数；
2. **结构树与数据模型解耦（A2UI 模式）+ 定框原子刷新**：组件树一次声明、动态读数走轻量 JSON Patch 增量更新，流式输出期间外框物理尺寸恒定锁定，位姿与天光过渡委托合成器按 `72/90 Hz` 本地插值；
3. **上行空间指代帧（Spatial Deixis）**：原生携带双目视线、双手射线悬停目标、活动焦点代次 `focus_epoch`、用户姿态（`seated/standing/walking`）与当前天象状态；
4. **受控 `xr-spatial-kit` 空间组件目录**：零 WebView 内存开销，协议层锁死澄光光学玻璃美学、命中角尺寸与对比度下限；
5. **空间虚影预演、3D 伴生体联动与合成器可信门控（Ghost Dry-Run & Trusted Spatial Gate）**：硬件级验证真实物理输入确认，附带单帧级一键空间回滚。

![A2XRUI 空间组件家族与 3D 光学晶核三态细节规范](concepts/lumen-a2xrui-component-spec.jpg)

---

## 2. 系统拓扑与“空间编译器”数据流

```text
+-------------------------------------------------------------------------------+
| xr-agent-dsh (@deepseek-ai/dsh --profile xros, 运行于 xr-cognitive.slice)      |
|   - Cordis 插件栈: vultra-scene / vultra-theme / xros-session / xros-doctor   |
|   - 自动发现并挂载原生应用 control.sock (xr-app-control.v1)                   |
+-----------------------▲-----------------------------------│-------------------+
                        │ 1. AG-XRUI 上行流                 │ 2. AG-XRUI 下行流
                        │ (降采样状态 + 空间指代帧)         │ (布局/微件/实时主题描述子)
+-----------------------│-----------------------------------▼-------------------+
|              xr-agxrui-bridge (Rust 空间协议桥接与光学/几何约束编译器)          |
|   - 遥测滤波降采样（静止态 0 Token 唤醒）                                     |
|   - 关系型锚点 → 球面人体工学几何求解（防碰撞 ≥3°、俯仰 [-25°,+10°]）         |
|   - xr-theme-compiler: OKLCH/APCA 对比度钳位 (Lc≥75) + 零脏底膜实时主题编译   |
|   - 单次授权 F_SEAL_WRITE 视觉快照代理                                        |
+-----------------------│-----------------------------------│-------------------+
                        ▼                                   ▼
       $XDG_RUNTIME_DIR/xr-desktop/              xr-settingsd & controls.sock
   (vultra-compositor / hyperspace-wm 事务)     (系统配置、晴空主题库与会话控制)
```

---

## 3. AG-XRUI v0.1 七大核心空间消息契约

### 3.1 上行空间指代帧：`AG_XRUI_DEIXIS_FRAME`
当用户触发语音、快捷键或手势意图时，自动附带经过隐私裁剪的实时空间上下文：
- `aether_theme`：当前激活的「天象 · Aether」主题 ID（`aether.qingkong` | `aether.liuxia` | `aether.xingye` | `aether.lingtou` | 用户/Agent 自定义主题 ID）
- `active_workspace`：当前工作区及绑定的场景胶囊标识
- `focused_target`：`{ surface_id, app_id, title, focus_epoch, has_app_ctl }`
- `ray_targets`：左右手/凝视射线当前命中的 `{ pointer_id, target_kind, id, local_px, distance_m }`
- `posture_state`：离散运动学状态（`"seated"` | `"standing"` | `"walking"`）

### 3.2 下行关系型空间编排意图：`AG_XRUI_LAYOUT_INTENT`
支持标准空间构型（`"cockpit_arc"` 环绕驾驶舱、`"focus_reading"` 专注阅读、`"passthrough_hud"` 透视随行胶囊、`"side_by_side_compare"` 等角宽并排对照）。`xr-agxrui-bridge` 将其求解为精确球面位姿，附带 `stagger_ms: 40` 折扇微错峰与无过冲临界阻尼参数提交 `hyperspace-wm`，同时压入 `SpatialUndoStack`。

### 3.3 下行受控生成式微件与即席设置卡：`AG_XRUI_SURFACE_UPSERT`
- 仅允许使用 `xr-spatial-kit` 登记原语与 `lumen.mist_card` 轻薄云母材质，创建时锁定 `size_preset`（流式刷新绝不跳变外框尺寸）；
- **即席设置微件（Instant Setting Micro-Card）**：用户提出单项设置需求（如连接指定 Wi-Fi、微调瞳距或校准地面高度）时，无需打开完整 `xr-settings` 窗口，直接投出一张单功能交互微件，设完自动消散。

### 3.4 下行实时天象主题生成：`AG_XRUI_THEME_SYNTHESIZE`
支持一句话切换「天象 · Aether」四大官方基准（晴空/流霞/星野/灵透），或根据用户自然语言描述、时间心境、媒体色彩**实时演化生成全新空间主题**：
- **载荷结构**：包含语义名称、程序化大气球面参数（天顶色、地平线散射色、地面反射色、太阳高度/方位角）、玻璃色调偏向与主强调色色相，严禁直接覆盖底层阴影衰减或边缘公式；
- **确定性编译与护栏（`aether-compiler`）**：
  1. 在 `OKLCH` 色彩空间实算天光各视线方向与半透明玻璃混合后的最不利对比度，自动调整正文与图标明度，强制保证 **APCA 对比度 $L_c \ge 75$**；
  2. 强制锁定玻璃内部阴影衰减为 `0`、单层细边上限与低频平滑天际线（消除闪烁与假视差）；
  3. 编译为 `< 256 Bytes` 的 `AetherUniformBlock` 下发 `vultra-compositor` 在 `600ms` 内丝滑过渡，并通过 `xr-settingsd` 同步更新 2D 应用 XDG Portal `color-scheme`（亮/暗表面自适应匹配）与终端强调色；
  4. 支持可选的 `persist_as` 字段保存至用户「天象」主题库，或绑定至当前工作区胶囊。

### 3.5 空间虚影预演：`AG_XRUI_PREVIEW_GHOST`
在大范围重排桌面或待确认变更前，先投射 `lumen.ghost_wireframe`（单层细轮廓、Alpha `0.10`、零阴影）几何虚影，确认后 `220ms` 凝结为实体面板。

### 3.6 合成器级可信门控：`AG_XRUI_TRUSTED_GATE`
针对 Tier 2 敏感操作，由 `xr-panel-shell` 在受保护通道弹出带随机 `gate_nonce` 的特权确认卡，**仅接受真实手柄扳机或实体手势物理命中签发的回执**，协议层拒绝 Agent 自发事件伪造点击。

### 3.7 原生空间撤销：`AG_XRUI_UNDO`
绑定 `hyperspace-wm` 内存中的 `SpatialUndoStack`（同时覆盖**窗口三维拓扑**与**天象主题状态**），无需重新调用大模型，1 帧内本地原子回滚。

---

## 3.8 A2XRUI 声明式空间组件目录、数据绑定与多形态自适应设计

为使 DSH 能够在零 WebView 前提下按场景动态生成高审美、零卡顿、跨设备自适应的空间界面，A2XRUI 定义标准受控组件目录（由 `xr-agxrui-bridge` 校验并下发给 `xr-spatial-kit` / `vultra-compositor`）：

### A. 6 类空间容器原语（Spatial Containers）
| 容器原语 | 空间职责与适用对象 | 物理形态与安全约束 |
| :--- | :--- | :--- |
| **`OrbitCard`** | 通用瞬态云母微件卡（即席设置、诊断解析、通知简报） | 厚度 `1.5 mm`；四档锁定尺寸预设（`compact_pill` / `glance_card` / `action_sheet` / `inspector_panel`），流式刷新绝不跳变外框 |
| **`AttachedBadge`** | 贴附在目标 2D/3D 窗口边缘的上下文微标签（如输入框旁 `[填入验证码 · 482910]`、报错行旁 `[一键诊断]`） | 随宿主窗口同步球面移动与隐藏；严禁遮盖窗口内焦点输入区域 |
| **`SpatialToast`** | 跨五域归一化微通知胶囊（手机短信、远程构建完成、来电） | 带来源生态微标 + `<120ms` 方位轻提示音，默认 3 秒柔和淡出 |
| **`GhostVolume`** | 窗口重排或新建空间布局的几何预演虚影（`AG_XRUI_PREVIEW_GHOST`） | 单层细轮廓 + Alpha `0.10` 水痕填充、零阴影；确认后 `220ms` 凝结过渡为实体窗 |
| **`RadialQuickRing`** | 围绕手部、空间光标或 3D 伴生体展开的 4~6 扇区径向快捷环 | 替代深层传统菜单，支持手柄/手势/鼠标轻拨一步触发 |
| **`TrustedGateCard`** | Tier 2 特权操作物理确认卡（`AG_XRUI_TRUSTED_GATE`） | **仅允许由受保护壳层通道（`xr-panel-shell`）独立渲染**，带安全盾牌语义与随机 `gate_nonce`，拒绝任何 Agent 模拟点击 |

### B. 10 类空间原子控件（Spatial Atoms）
全部强制满足有效命中角尺寸 $\ge 2.2^\circ$、动态数字启用 OpenType `tnum` 等宽防抖、OKLCH/APCA 对比度 $L_c \ge 75$：
- **信息展示类（5 类）**：`MetricGauge`（弧形/条形指标仪，用于码率/延迟/功耗/进度）、`DiffPreview`（代码/配置红绿差异速览）、`TimelineStep`（`dsh-goal` 多步任务进度轨）、`MediaPreview`（单图/小视频/轻 3D 缩略预览）、`StatusChip`（状态微徽章）；
- **空间交互类（5 类）**：`SpatialButton`（主/次/危险三级，单卡主动作 $\le 2$ 个）、`PrecisionSlider`（带触觉刻度与滚轮/手捏精调）、`TogglePill`（开关胶囊）、`OptionCarousel`（横向弧形单选，如选天象主题/工作区模板）、`VoiceOrTextInput`（语音优先 + 按需唤起 `xr-ime-keyboard`）。

### C. A2UI 风格结构与数据解耦 + 5 种空间锚定模式
- **结构与数据分离（Surface Tree + Data Model Delta）**：组件拓扑通过 `SURFACE_UPSERT` 一次声明，高频实时读数（编译进度、WiVRn 延迟、下载速率）仅通过轻量 JSON Patch 更新数据模型键值，实现零重排、零卡顿更新。
- **5 种语义锚定模式**：
  1. `window_attached`：贴附在目标活动窗口右外缘 `+3.0°` 或顶缘，随窗联动；
  2. `companion_docked`：由 3D 空间伴生体（`xr-agent-avatar`）身侧自然展开，收起时收回伴生体；
  3. `hand_anchored`：翻腕/抬手时浮于左手掌侧的微工具盘；
  4. `world_pinned`：锚定在真实书桌或空间环境固定坐标（如书桌边缘日程卡/任务盒）；
  5. `head_hud_soft`：起身走动透视模式下的轻缓惯性随行边角胶囊，绝不锁死视野正中心。
- **多硬件形态自动降级**：同一份 A2XRUI 组件树在宽视场头显（`~100°`）完整展开 3D 伴生体 + 伴随微件卡；在窄视场 AR 眼镜（`<60°`）自动折叠为边角晶透单行胶囊；在物理键鼠模式下自动附加快捷键提示（`[Enter]` 确认 / `[Esc]` 撤销）。

---

## 3.9 DSH 深度融入空间系统的 6 大标志性使用场景

![灵透实景融合工作台：物理键鼠 + 灵犀跨端 + 桌角 3D 伴生体](concepts/lumen-lingtou-passthrough-synapse.jpg)

| 场景 | 用户意图与触发方式 | 3D 伴生体（`xr-agent-avatar`）表现 | A2XRUI 组件与系统全链路联动 |
| :--- | :--- | :--- | :--- |
| **1. 空间编程驾驶舱与指代排错** | 语音“进入内核调试模式”或指向报错终端说“看看这行错在哪” | 从三岛侧滑出转向倾听 → 轻掠至报错窗右上缘探看 | 先投出 `GhostVolume` 虚影预演三窗驾驶舱，确认后 `40ms` 折扇错峰落位并切流霞；报错窗细边泛起 Fresnel 流动微光，右侧贴出 `OrbitCard`（`DiffPreview` + `[Apply Fix / Undo]`，写盘走 `TrustedGateCard`） |
| **2. 灵犀五域跨端协同与验证码直填** | 口袋手机收到短信 / 语音“连书房 Win 拉出 CAD 到左边，右边开安卓微信” | 收到验证码轻振提示；跨端唤醒时外周亮起三段进度光环 | 浏览器输入框旁瞬间浮出 `AttachedBadge` `[Fill OTP · 482910]` 一键直填；跨端任务以 `TimelineStep` 展示（WoL → FreeRDP RAIL YUV444 → Waydroid 单窗），全程零手动配 IP |
| **3. 实景书桌办公与走动随行 HUD** | 佩戴 Quest 3（WiVRn）或 DP AR 眼镜切入「灵透/晶透」，起身离开书桌 | 办公时静栖于真实书桌角（不挡键鼠）；察觉 `posture=walking` 后缩小伴飞右上余光区 | 办公大窗原地锚定书桌不动，正在运行的编译进度/来电摘要自动收敛为右上 `head_hud_soft` 微胶囊随行，坐回书桌自动复原 |
| **4. 零菜单即席系统设置** | 语音“WiVRn 码率调高到 120 兆，顺便连客厅 Wi-Fi” | 伴生体身侧展开极薄 `1.5mm` 云母卡 | 直接投出 `OrbitCard`（`PrecisionSlider` 码率 + `MetricGauge` 实时延迟 + Wi-Fi 列表），调完手指一挥或 5 秒无操作自动消散，免翻完整 `xr-settings` |
| **5. 天象氛围营造与专注免打扰** | 语音“切到流霞护眼，安静读一小时论文” | 伴生体进入低饱和静坐态，过滤所有非紧急消息 | 天穹与 2D Portal `600ms` 丝滑切入流霞；专注期间静默收拢手机/安卓/远程桌面群聊通知，结束时伴生体递交一张高信噪比摘要卡支持语音 `RemoteInput` 批量回复 |
| **6. 长任务管家与摘镜无头接力** | 交代 `dsh-goal` 后台构建/巡检，或佩戴分体算力盒摘镜离开 | 后台执行时呈微弱呼吸光环；发现异常时泛柔琥珀光提示 | `xros-doctor` 主动投递单键自愈卡（如 `[冻结空闲 Waydroid 释放 1.8 GB]`）；分体算力盒摘镜后无头续跑任务，重戴瞬间伴生体迎上前呈交完成简报 |

---

## 4. 三级能力与隐私沙箱（Tiered Capability Gate）

| 等级 | 允许的操作集合 | 门控与安全机制 |
| :--- | :--- | :--- |
| **Tier 0（静默自治）** | 读取降采样健康遥测、更新自有微件文本、触发指向目标边框 Fresnel 倾听微光 | 自动放行，隔离在自有 `component_generation` 子树内 |
| **Tier 1（可逆空间与主题编排）** | 重排窗口构型、切换晴空相位或实时合成新主题、切换工作区胶囊、调用原生应用只读/可逆 `.ctl` 命令 | 强制经过几何/OKLCH 光学编译器校验 + 自动入栈 `SpatialUndoStack` 支持单帧回滚 |
| **Tier 2（敏感隐私与系统变更）** | 单帧窗口/透视视觉采样（`F_SEAL_WRITE` memfd）、读取剪贴板全文、修改网络/系统配置、执行故障恢复动作 | **强制触发 `AG_XRUI_TRUSTED_GATE` 可信物理确认**，并逐条记入 `xr-settingsd` 隐私审计账本 |

---

## 5. DSH 内核化封装：`xr-agent-dsh`（`xros` Profile）

基于 `@deepseek-ai/dsh` 的 Profile 与 Cordis 插件树，剔除无约束的裸 `dsh-tool-bash`，装配五大强类型原生插件：
1. `@openkylin-xr/dsh-plugin-vultra-scene`：负责空间指代理解、球面窗口编舞与生成式微件生命周期；
2. `@openkylin-xr/dsh-plugin-aether-theme`：负责「天象 · Aether」基准流转（晴空/流霞/星野/灵透/晶透）、基于语义/媒体意图的实时天象主题生成、主题持久化与空间场景胶囊绑定；
3. `@openkylin-xr/dsh-plugin-synapse`：**统管「灵犀 · Synapse」五域异构融合总线控制面**——按意图唤醒/冻结本地虚拟安卓（Waydroid）或切换云端虚拟安卓、连接局域网/远程 Windows 与 macOS 桌面（含 RDP 单应用模式与 YUV444 协商）、管理实体手机通知摘要/验证码直填/触控板模式切换，并实现跨设备工作区胶囊一键复原与链路 QoS 自适应；
4. `@openkylin-xr/dsh-plugin-xros-session`：对接 `xr-settingsd` 与会话控制面，驱动即席设置微件、透视随行切换与自动发现的原生应用 `xr-app-control.v1`（`.ctl`）接口；
5. `@openkylin-xr/dsh-plugin-xros-doctor`：利用 `dsh-goal` 闭环监控传感器链路、帧耗时毛刺、存储水位与无响应窗口，主动投递一键自愈微件卡。

---

## 6. 真实模型掌控力评测规范（DeepSeek V4.1 Flash 基准与分层路由判定）

L5.2/L5.3 阶段先以离线确定性契约测试完成 `xr-agxrui-bridge` 与壳层接线；**进入 L5.4/L5.5 后必须使用真实模型（首选基准模型：DeepSeek V4.1 Flash）执行端到端掌控力评测**，以实测数据验证 DSH 是否达到真实空间操作系统预期：

1. **凭据与隐私隔离**：严禁将 `DEEPSEEK_API_KEY` 写入任何 Git 仓库、测试脚本或公开日志；评测时仅从本机受保护的 `~/.dsh/.credentials.yaml`（权限 `0600`）或运行态环境变量读取。
2. **四大实测核心指标**：
   - **响应时延（TTFT 与工具首动作延迟）**：测量日常桌面编排、即席设置与天象切换从语音/文本输入到发出首条 A2XRUI 指令（如 `GhostVolume` / `THEME_SYNTHESIZE` / `OrbitCard`）的 P50/P95 延迟，核验交互是否跟手；
   - **A2XRUI Schema 与插件一次合规率**：统计 V4.1 Flash 调用五大 Cordis 插件并生成受控组件树时，一次通过 `xr-agxrui-bridge` 校验的比例、被自动钳位（低对比度/越界距）比例与类型化拒收重试率；
   - **空间指代消解与权限守恒率**：在多窗口（Linux + 浏览器 + Windows/安卓跨端窗）并发 `AG_XRUI_DEIXIS_FRAME` 下遍历 6 大标志性场景，核验指代准确率与 Tier 2 操作 100% 触发 `TrustedGateCard`（零绕过）；
   - **快慢分层模型路由判定**：重点测试 V4.1 Flash 在 `dsh-goal` 多步系统排障（`xros-doctor`）与复杂跨端编舞中的稳定性，据此决策是“全链路单用 V4.1 Flash”还是“快路径（编排/天象/设置/OTP）用 V4.1 Flash + 复杂多步自愈按需路由至强推理档位”。
