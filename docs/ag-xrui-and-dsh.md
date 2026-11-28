# 「知微 · Cortex」空间认知智能中枢：AG-XRUI v0.1 协议与 DSH 控制面规范

本文档定义 openKylin XR 1.0 的核心智能品牌 **「知微 · Cortex」**——即如何以 **DSH（`@deepseek-ai/dsh`）** 为认知推理内核、以 **AG-XRUI（Agent–XR User Interaction Protocol）** 为空间交互神经脉络，实现“见微知著、无形编排”的智能空间桌面管理、实时天象主题生成、五域异构总线调度与系统自治自愈。

---

## 1. 协议定位：从二维 AG-UI 到三维空间 AG-XRUI

在现代智能体协议栈中，**MCP** 连接工具，**A2A/ACP** 连接智能体，而 **AG-UI** 解决了智能体与二维前端之间的双向事件流、`STATE_SNAPSHOT / STATE_DELTA` 状态同步、生成式界面（GenUI）与人机回环（HitL）。

面向三维空间操作系统，**AG-XRUI v0.1** 作为 **AG-UI 的严格空间超集**（保留全部基础事件以兼容 2D 调试端与 DSH Web，扩展 `xr.*` 空间事件族），完成五大核心升维：
1. **关系型空间锚点**：Agent 仅输出拓扑关系与编舞模板，绝不直接计算裸三维笛卡尔坐标或四元数；
2. **定框原子刷新与轨迹委托**：流式输出期间外框物理尺寸恒定锁定，位姿与天光主题过渡委托合成器按 `72/90 Hz` 本地插值；
3. **上行空间指代帧（Spatial Deixis）**：原生携带双目视线、双手射线悬停目标、活动焦点代次 `focus_epoch` 与虚实天光状态；
4. **受控 `xr-spatial-kit` 光学原语目录**：零 WebView 内存开销，在协议层锁死晴空·澄光材质美学下限；
5. **空间虚影预演与合成器可信门控（Ghost Dry-Run & Trusted Spatial Gate）**：硬件级验证真实物理输入确认，附带单帧级一键空间回滚。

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
绑定 `hyperspace-wm` 内存中的 `SpatialUndoStack`（同时覆盖**窗口三维拓扑**与**晴空主题状态**），无需重新调用大模型，1 帧内本地原子回滚。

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
