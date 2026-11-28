# AG-XRUI v0.1 协议与 DSH 认知控制面设计规范

本文档定义 openKylin XR 1.0 如何基于 **DSH（`@deepseek-ai/dsh`）** 与 **AG-UI（Agent–User Interaction Protocol）** 演进出面向三维空间操作系统的原生智能体交互标准 **AG-XRUI**，并实现系统级智能桌面管理与自治自愈。

---

## 1. 协议定位：为什么需要从 AG-UI 演进到 AG-XRUI？

在现代智能体协议栈中，**MCP** 连接工具，**A2A/ACP** 连接智能体，而 **AG-UI** 解决了智能体与二维前端之间的双向事件流、`STATE_SNAPSHOT / STATE_DELTA` 状态同步、生成式界面（GenUI）与人机回环（HitL）。

然而，直接将二维 AG-UI 搬入三维空间桌面会遭遇五大结构性失效：
1. 大模型直接计算三维笛卡尔坐标 `[x, y, z]` 与四元数必然产生窗口穿模、歪斜或贴脸惊吓；
2. Web 流式输出逐 Token 撑高容器尺寸，在 6DoF 空间中会引发高频几何跳变与纹理重分配抖动；
3. 传统上行输入缺少双目视线与双手 6DoF 射线的“空间指代（Deixis）”上下文；
4. 任意 HTML/WebView 生成式组件内存开销巨大，且极易破坏空间桌面的统一光学材质美学；
5. 操作系统级权限操作不能仅靠网页级普通按钮确认，必须由合成器强制校验真实物理输入。

因此，**AG-XRUI v0.1** 被设计为 **AG-UI 的严格空间超集**（保留全部基础生命周期事件以兼容 2D 调试台与 DSH Web，新增 `xr.*` 空间扩展事件族），并通过独立的 Rust 守护进程 **`xr-agxrui-bridge`（空间语义编译器）** 与 `Vultra-Direct` 对接，保持合成器内部极度纯净。

---

## 2. 系统拓扑与“空间编译器”数据流

```text
+-------------------------------------------------------------------------+
| xr-agent-dsh (@deepseek-ai/dsh --profile xros, 运行于 xr-cognitive.slice)|
|   - Cordis 插件树: vultra-scene / xros-session / xros-doctor            |
|   - Goal 自治循环 + HMR 空间场景胶囊热切换                              |
+---------------------▲-------------------------------│-------------------+
                      │ 1. AG-XRUI 上行流             │ 2. AG-XRUI 下行流
                      │ (语义状态变更 + 空间指代帧)   │ (关系型布局意图 + 原语微件树)
+---------------------│-------------------------------▼-------------------+
|              xr-agxrui-bridge (Rust 空间协议桥接与约束编译器)            |
|   - 高频遥测滑动窗口滤波 → 语义事件降采样（静止态 0 Token 唤醒）        |
|   - 关系型锚点 → 球面人体工学几何求解（防碰撞 ≥3°、俯仰 [-25°,+10°]）   |
|   - 美学 Token 白名单校验 + 单次授权 F_SEAL_WRITE 视觉快照代理           |
+---------------------│-------------------------------│-------------------+
                      ▼                               ▼
     $XDG_RUNTIME_DIR/xr-desktop/          /run/xr-session/controls.sock
   (Vultra-Direct 帧原子场景/插值事务)       (XROS 会话状态机与硬件模式控制)
```

---

## 3. AG-XRUI v0.1 六大核心空间消息契约

### 3.1 上行空间指代帧：`AG_XRUI_DEIXIS_FRAME`
当用户触发语音、快捷键或捏合意图时，随用户请求自动附带经过隐私脱敏的实时空间指代快照：
- `environment_mode`：`"opaque"`（晴空）或 `"passthrough"`（实景透视）
- `active_workspace`：当前工作区与绑定的场景胶囊标识
- `focused_target`：`{ surface_id, app_id, title, focus_epoch }`
- `ray_targets`：左右手/凝视射线当前悬停命中的 `{ pointer_id, target_kind, id, local_px, distance_m }`
- `posture_state`：由头姿运动学滤波得出的离散状态（`"seated"` | `"standing"` | `"walking"`）

### 3.2 下行关系型空间编排意图：`AG_XRUI_LAYOUT_INTENT`
**铁律：Agent 只表达拓扑关系与编舞模板，绝不直接下发裸坐标或四元数。**
- 支持标准空间构型（Formations）：
  - `"cockpit_arc"`：主焦点窗口居中（`1.8m`），关联辅助窗口以 `3.0°` 视角间隙对称排布于两侧等视距圆弧；
  - `"focus_reading"`：主窗口适度拉近并赋予舒适正俯仰角，其余窗口归入远景侧翼或最小化；
  - `"passthrough_hud"`：在透视行走态下，将活动信息收敛为视野侧下方延迟跟随微胶囊，清空正前方安全视野；
  - `"side_by_side_compare"`：将指定的两个窗口按等角宽并排切向对齐。
- `xr-agxrui-bridge` 将上述意图求解为精确目标位姿，连同 `stagger_ms: 40` 与临界阻尼过渡参数原子提交给 `hyperspace-scene`，同时自动生成 `undo_token`。

### 3.3 下行受控生成式空间微件：`AG_XRUI_SURFACE_UPSERT`
用于在空间中生成“用完即散”的原生光学玻璃微件（编译监控卡、传感器状态卡、传统 2D 应用快捷提纯控制板）：
- **受限组件目录（Catalog）**：仅允许映射 `xr-spatial-kit` 原语（`SpatialGroup`, `Card`, `Text`, `Icon`, `Button`, `Slider`, `SurfaceReference`），固定使用 `lumen.mist_card` 样式 Token；
- **定框防抖约束**：微件创建时必须声明预设的 `size_preset`（`compact_pill` | `standard_card` | `tall_inspector`），流式更新期间外框物理尺寸恒定锁定，仅局部刷新文本或数值，彻底杜绝流式长高引发的空间闪烁；
- **关系停靠锚点**：如 `companion_right_of(focused_window)` 或 `above_dock_right_island`，自动避开正中央主视线、下方虚拟键盘（`-11.5°`）与上方应用库（`+8°`）。

### 3.4 空间虚影预演：`AG_XRUI_PREVIEW_GHOST`
在大范围重排桌面或执行需确认的空间变更前，先在目标三维位置投射 `material = "lumen.ghost_wireframe"`（单层 `0.28` 细边轮廓、内部 Alpha `0.10`、零阴影）的几何虚影，让用户先“看见将要发生的变化”，确认后再平滑凝结为实体面板。

### 3.5 合成器级可信门控：`AG_XRUI_TRUSTED_GATE`
针对敏感操作，请求 `xr-system-ui` 在可信独立通道弹出硬件级授权卡片。该卡片拥有受合成器保护的随机 `gate_nonce`，**仅当真实手柄扳机或实体手势命中确认按钮时，合成器内核才签发授权回执**；Agent 连接自身在协议层无权向该节点注入 `InputEvent`。

### 3.6 原生空间撤销：`AG_XRUI_UNDO`
绑定 `hyperspace-scene` 内存中的 `SpatialUndoStack`。用户说出“恢复刚才布局”或做出本地撤销手势时，无需等待大模型推理，1 帧内直接原子还原上一版全部窗口位姿与可见性。

---

## 4. 三级能力与隐私沙箱（Tiered Capability Gate）

| 等级 | 允许的操作集合 | 门控与安全审计机制 |
| :--- | :--- | :--- |
| **Tier 0（静默自治）** | 读取降采样健康遥测、更新 Agent 自有微件文本/进度、触发被指向窗口边框 Fresnel 倾听微光 | 自动放行，受限于 Agent 自有 `component_generation` 场景子树 |
| **Tier 1（可逆空间编排）** | 调整窗口三维拓扑构型、切换工作区场景胶囊、按白名单启动 `.desktop` 应用、调节会话音量 | 自动入栈 `SpatialUndoStack` + 球面平滑插值过渡，随时支持本地零延迟一键回滚 |
| **Tier 2（敏感隐私与系统控制）** | 单帧窗口/透视画面视觉采样（`F_SEAL_WRITE` memfd）、读取剪贴板全文、跨焦点代次提交文本、切换透视/追踪模式、执行系统故障修复动作 | **强制触发 `AG_XRUI_TRUSTED_GATE` 可信物理确认**；视觉快照仅限单帧只读且用完即关 FD，严禁常驻后台录屏 |

---

## 5. DSH 内核化封装：`xr-agent-dsh`（`xros` Profile）

充分利用 `@deepseek-ai/dsh` 的分层 Profile 与 Cordis 动态插件架构，不修改 DSH 上游核心即可构建专属于 XROS 的认知守护服务：

1. **安全裁剪**：在 `xros` profile 配置树中**彻底剔除无限制的通用 `dsh-tool-bash` 与任意文件写插件**，消除幻觉执行高危系统命令的攻击面。
2. **三大原生 Cordis 插件**：
   - `@openkylin-xr/dsh-plugin-vultra-scene`：连接 `xr-agxrui-bridge`，暴露空间快照理解、关系型布局编排、2D 应用快捷面板提纯与生成式微件生命周期管理；
   - `@openkylin-xr/dsh-plugin-xros-session`：对接 `/run/xr-session/controls.sock`，管理 `input_mode`（手柄/手势自动切换）、透视开关及姿态联动随行模式；
   - `@openkylin-xr/dsh-plugin-xros-doctor`：订阅只读诊断指标，结合 `dsh-goal` 多轮闭环实现**自治运维**（如检测传感器服务占用冲突、日志存储逼近 `2 GiB` 保护线、X11/Wayland 应用无响应或温升过高时，自动定位原因并在右侧递交带一键修复按钮的微件卡）。
3. **空间场景胶囊（Context Capsules via `dsh-hmr`）**：
   每个空间工作区关联一份独立的轻量 `cordis.patch.yml`。当用户从「编码联调空间」切入「空间影院」或「沉浸游戏」时，借助 `dsh-hmr` 毫秒级热重载对应空间的 MCP 工具集、通知免打扰策略与算力退让等级，无需重启守护进程。
