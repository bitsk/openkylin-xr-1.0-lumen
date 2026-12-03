# openKylin XR 1.0（代号：澄光 · Project Lumen）— Codex 开发与验收宪章

本目录是 **openKylin XR 1.0（Project Lumen · 澄光）** 下一代架构重构的独立预研与工程分解入口。当前相邻仓库维护的是 **0.x Alpha 预览版** 基线；Codex 在推进 1.0 各里程碑开发时，必须严格遵守以下工程边界与验收铁律。

## 1. 1.0 统一单目录工作区、仓库拆分与 0.x 基线隔离规则

1. **零污染原则**：0.x Alpha 预览版源码保留在 `openkylin-xr-repos/`；在对应里程碑未完成正式 GA 晋升前，**严禁**覆盖 0.x 仓库的 `main` 分支、`xr-image-tools/components.lock.json` 0.x 默认锁或设备上的已验证恢复基线。
2. **唯一 1.0 统一工作区与单集成分支（`openkylin-xr-1.0/` + `lumen/main`）**：
   - 所有 1.0 活跃仓库统一汇聚在 `../openkylin-xr-1.0/` 目录（附 `openkylin-xr-1.0.code-workspace` 与 `repositories.json`），供开发者用 VS Code 单目录总览 1.0 全部仓库状态。
   - **禁止无限堆积按小实验命名的分散 worktree**：每个演进自 0.x 的仓库在 `openkylin-xr-1.0/<repo>/` 下只保留**唯一长期集成分支 `lumen/main`** 的持久化 worktree；如需并行试验切出临时分支，合入 `lumen/main` 后**当场移除临时 worktree**。
   - **已拆出与新建的独立 1.0 仓库**直接以独立 Git 仓库（默认 `main` 分支）维护在 `openkylin-xr-1.0/` 下：包括由原 `xr-shell` 彻底一拆为四的 `xr-protocols`、`vultra-compositor`、`hyperspace-wm`、`xr-input-avatars`，以及新建的 `xr-agxrui-bridge`、`xr-agent-dsh`、`xr-agent-avatar`、`xr-synapse`、`xr-settings`（原 `xr-shell` 退回 0.x 归档）。
3. **单套清洁实现**：在 `lumen/main` 及新独立仓内部践行“单一权威实现”，重构模块直接演进目标接口并同步更新生产者与消费者，不在 1.0 新架构中堆叠临时环境变量开关或双重历史兼容死代码；回退依靠 Git 提交与 0.x 已验证包完成。
4. **1.0 应用范围收敛红线**：原生 XR 扩展桌面应用（如 3D 空间相册、完整产品化空间播放器/影院新特性、`xr-terminal`、`xr-monitor`、计算器/时钟/便签/主题工坊完整应用）**明确列入 1.1+ 下一期开发**，1.0 不展开上述新应用开发；`xr-files` 与 `xr-cinema` 仅保持 L2 零拷贝验证基线。

## 2. 核心架构红线（不可违背）

1. **四频严格解耦**：
   - **认知与意图频段（`0~5 Hz`）**：DSH（`xros` profile）与 `xr-agxrui-bridge` 运行在独立的 `xr-cognitive.slice`，严禁进入渲染循环、姿态预测或缓冲提交路径。
   - **内容生产频段（按需脏区驱动）**：静止窗口必须达到 `0` 字节像素重传与 `0` 应用重绘；GPU 客户端走 `DMA-BUF + explicit syncobj`，SHM 客户端严格按 `damage_rects` 局部更新。
   - **空间几何与交互频段（事件/动画期激活）**：平面（Quad）与柱面（Cylinder）的射线求交和最终合成采样必须共享同一份解析几何定义；窗口搬运与 AI 编舞只更新变换矩阵。
   - **光学直显呈现频段（锁相 `72/90 Hz`）**：`Vultra-Direct` 后端基于 `xr-monado` 的 `xrt_device` 硬件/光学底座，在最终畸变 Pass 中单遍投射视线射线直接采样窗口缓冲并计算晴空 SDF 材质，消灭未畸变双眼投影中间缓冲。
2. **唯一硬件所有权**：继续由 `xr-device-io` 独占相机与 800 Hz IMU 采集，由 `xr-session-manager` 统一仲裁 SDSP/CDSP 生命周期与 DRM Master / Lease 交接（日常桌面跑原生 `Vultra-Direct`，SteamVR 游戏按需移交租约）。Agent 与 UI 组件只允许订阅无阻塞只读 Tap。
3. **空间安全、3D 伴生体与美学门卫**：
   - 严禁让大模型直接输出裸三维笛卡尔坐标或四元数上屏；Agent 仅输出 **A2XRUI / AG-XRUI** 关系型语义意图与受控组件树，由 `xr-agxrui-bridge` 与 `hyperspace-scene` 强制约束在 `[-25°, +10°]` 俯仰舒适区、`>= 0.6m` 安全距离、`>= 3.0°` 视角防遮挡间隙及 `>= 2.2°` 有效命中角尺寸内。
   - Tier 2 敏感操作必须走合成器级 **Trusted Spatial Gate（可信物理输入确认）**，协议层拒绝 Agent 自发事件伪造确认。
   - **可热插拔 3D 空间伴生体（`xr-agent-avatar`）规范**：以独立可选模块承载空间 Agent 的具象存在感——默认「澄光光学晶核」，支持切换高审美「折纸晶鸟 / 瓷釉小宠」3D 桌宠皮肤或「纯光影零形象」模式；强制执行“避让主视窗中心、与当前天象光学材质同频、严禁廉价荧光/霓虹污染、观影与窄 FOV (`<50°`) 自动收敛为微胶囊”四条红线。
   - **`xr-shell` 独立拆仓与零 C 图形库铁律**：1.0 合成微内核 `vultra-compositor` 严禁链接 `Cairo / Pango / librsvg`；原 `xr-shell` 拆为独立仓库 `xr-protocols`、`vultra-compositor`、`hyperspace-wm`、`xr-input-avatars`，所有消费者直接依赖 `xr-protocols`，彻底消灭对 `../xr-shell/` 的目录耦合。
   - **「天象 · Aether」主题与 Codex 图像生成铁律**：全面废除传统 2D 明/暗二元开关，统一由 `xr-aether/1.0` 连续光谱主题系统驱动。需要全景贴图的官方内置天象（**「流霞」「星野」**，以及后续扩展静态天象包）参照现有「晴空 0.1.1」的 **6 方向原图 → 连续球面低频归一化融合（`4096×2048` sRGB）** 管线，**统一由 Codex 图像生成功能产出并锁定 SHA-256**；「灵透」（VST）与「晶透」（OST）严禁生成虚拟天空贴图；任何 Agent 实时生成的空间主题必须经过 `aether-compiler` 的 `OKLCH / APCA (Lc >= 75)` 对比度硬钳位与“面板内部零阴影衰减”校验，严禁引入彩色霓虹外发光、双层脏暗晕或弹性过冲动画。
   - **空间 UI 统一设计标准与禁止擅自发挥铁律（强制遵循 [`docs/spatial-ui-standard.md`](docs/spatial-ui-standard.md)）**：
     - **严禁 Codex 擅自即兴拼装 UI**：禁止在 Dock 左岛（信息岛）或右岛（状态岛）硬塞纯文字方块按钮（如 `"知微"` 文字块挤占并截断日期）；禁止以无设计样式的默认 GTK3/Qt 灰色原生对话框交付知微胶囊或系统一级面板；禁止为 1.0 调试台抛弃 0.x `xr-debug-console/frontend/index.html` 的实用功能界面而另造简陋独立小页面。
     - **全系统面向手柄射线与手势捏合重塑 UI**：应用菜单/应用库必须采用主流 XR 的**大图标网格（5×3 方圆图标 + 底部单行名称）**布局；控制面板必须采用**大瓷贴 + 粗胶囊滑块（高 >= 56 px）+ 天象视觉封面卡**，消灭 `36 px` 级传统鼠标小按钮；知微命令胶囊必须改用 `xr-spatial-kit` 原生无边框澄光玻璃 `spatial_applet`；空间设置采用双栏图标导航 + 完整手柄配对/解绑/电量管理。所有 1.0 壳层与后续 1.1 原生空间应用严格共享同一套 Token、圆角、间距、人体工学命中角（`>= 2.2°`）与触觉反馈标准。
   - **openKylin 3.0 基座裁剪与 2D 兼容红线**：执行系统基座减负（移除 `lightdm`、2D 合成器 `kylin-wlcom`、`ukui-screensaver` 2D 屏保锁屏及冗余后台轮询）时，严禁粗暴卸载 `libkysdk-*`、`qt5-ukui-platformtheme`、`ukui-icon-theme*`、`gvfs`、`xdg-desktop-portal` 或编译后的 GSettings Schemas；必须补齐极简 PAM `logind` 会话登录器、`org.freedesktop.ScreenSaver` 防超时兼容桩与空间 Polkit 鉴权代理，确保 GTK/Qt/X11/WPS/Peony 等传统 2D 应用在空间桌面内零退化运行。
4. **XR 最高优先级与上游独立打包授权（不盲信基础发行版源）**：
   - **一切以服务 XR 系统的稳定性、帧时序确定性、零拷贝能力与视觉质量为最高优先级**。不要默认信任 openKylin 3.0 官方基础源中现有软件包的代码质量、版本新鲜度或下游补丁合理性。
   - 当发现基础源软件包存在崩溃缺陷、版本滞后（如缺少 `linux-drm-syncobj-v1`、DMA-BUF modifier、Vulkan/OpenXR 扩展、V4L2 零拷贝导出）、携带强绑传统 UKUI 守护进程的侵入式下游魔改补丁或引发帧率毛刺时，**严禁在 XROS 核心代码中堆砌扭曲的兼容绕过逻辑（Workaround）**；允许并鼓励直接选取上游干净源码（Khronos / Freedesktop / Mesa / Wayland / PipeWire / Debian Trixie 等），以清晰补丁栈独立打包并纳入 **XROS 自建软件源（`xros-apt`）**，通过 APT Pinning 优先级强制覆盖基础源缺陷包。
   - 每次独立接管上游包时，须在配方中明确记录：基础源缺陷现象、所选上游精确版本与源码 SHA-256、补丁栈及对宿主 `libc6`/基础 ABI 兼容性的核验结果。
5. **硬件解耦、可插拔优化与镜像支持矩阵铁律（严禁单设备硬编码与硬件绑定镜像）**：
   - **MIX / VR700 仅作为研发参考设备，最终 1.0 发行镜像必须脱离特定硬件绑定**。各组件可保留针对性硬件优化（如 Adreno UBWC、SM8250 绑核、A081/VR700 光学网格与 QSP1、Intel QSV / AMD VAAPI / NVENC / V4L2 硬编解），但必须通过运行时能力探测或独立可选板级覆盖包（`xr-board-*`）按需启用，并**确保通用 `amd64` / `arm64` / `riscv64` GPU 与标准 UEFI 设备上的源码可移植性与完整表现**（核心代码严禁无标量回退的 x86/ARM 独占汇编或 SIMD；`riscv64` + WiVRn 纳入目标架构矩阵、后期实机验证）。
   - 上层组件（`hyperspace-wm`、`xr-panel-shell`、`xr-settings`、`xr-agxrui-bridge`、`xr-agent-avatar` 及所有空间应用）**严禁硬编码特定头显型号路径或固定 FOV/分辨率假设**；必须全部通过运行时协商的 `DeviceCapabilityProfile` 动态适配空间构型、输入漫游与天象主题。
   - 最终交付物按 **「镜像形态 × 支持设备矩阵」** 发布：通用空间主机 ISO（`amd64`/`arm64` UEFI）、工作站共生套件 `openkylin-xr-companion`（APT 元包，**WiVRn 首选实机验证目标为 Quest 3**）、通用 ARM64 可启动底包（UEFI/microSD）、参考一体机板级覆盖镜像（通用核心 + `xr-board-{mix,vr700}`）及开发者 QEMU 模拟镜像。
6. **跨端与异构融合总线（`xr-synapse`）隐私隔离与零拷贝约束**：
   - 覆盖五大异构接入域（本地虚拟安卓容器 Waydroid、实体手机、云端虚拟安卓、局域网/远程 Windows 与 macOS 桌面）：本地手机与局域网桌面连接严格走本地蓝牙或点对点双向加密隧道（Noise / TLS 1.3），严禁经外部公网中转通知、验证码或剪贴板；本地虚拟安卓容器须限制在独立 Namespace/cgroup 内且在无活动窗口时冻结回收内存，严禁触碰原始追踪相机或系统启动分区。
   - 本地虚拟安卓走 `xr-wayland` 原生多窗口 `DMA-BUF` 零编码直通；实体手机、云端安卓及远程 Windows/macOS 桌面流统一走硬件解码 `DMA-BUF`（办公桌面优先支持 YUV 4:4:4 保文字锐度）直入 `vultra-compositor` 单遍采样，禁止高开销 CPU 软解或整帧 RGB 内存拷贝。

## 3. 反防御性编程与反过度工程铁律（Codex 专项行为约束）

针对自动化编码 Agent 常见的**“静默吞错、偷偷回退、舍不得删旧代码、塞假桩骗绿灯、偏执重复校验、刷无效单测与改测试降门槛”**七大顽疾，推进 1.0 开发时必须逐条严格执行以下禁令：

1. **严禁静默回退与吞错（Fail-Fast over Silent Fallback）**：
   - **禁止**用宽泛的 `let _ = ...`、`.ok()`、`unwrap_or_default()` 或 `match Err(_) => warn!(...)` 吞掉 IPC、Vulkan、`DMA-BUF` 导入、`drm_syncobj` 同步、KMS 提交或传感器时序错误。
   - 测试或运行零拷贝、硬件解码、姿态预测等目标路径时，若前提不满足或调用失败，**必须立即携带精确上下文返回 `Err` 硬失败**；严禁在代码里暗埋“失败时悄悄退回 CPU `SHM` 拷贝 / 返回单位矩阵假姿态 / 填当前系统时间兜底”的伪装正常逻辑（显式声明在架构规范中的软件渲染回退仅限客户端本身不支持 `DMA-BUF` 时的协议握手阶段，绝不用于掩盖服务端导入 Bug）。
2. **严禁遗留兼容垫片与逃生开关墓地（No Legacy Shims or Flag Soup）**：
   - 在 `lumen/*` 分支重构时，直接原地修改并**彻底删除被替代的旧结构体、旧函数与旧分支**（历史由 Git 保障）。
   - **严禁**因为“怕改坏现有调用”而在新代码外包一层 `CompatAdapter`、`*_v2`、`*_legacy`，或私自发明 `ENABLE_NEW_*`、`FALLBACK_TO_*` 等未列入规范的环境变量开关。
3. **严禁在生产源码中塞入 Mock / Stub / Placeholder 骗取“已完成”**：
   - 非测试源码目录（`src/`）中**绝对禁止**出现硬编码假数组、`todo!()`、空实现（no-op）、`"for now"` 占位逻辑或模拟假读数。
   - 遇到缺少底层接口、硬件未连接、外部依赖缺失或权限受阻等真实阻塞时，**立即停止编码并如实汇报具体阻塞点（Stop & Report Blocker）**，严禁编造假后端绕过问题虚报完成。
4. **“边界一次解析，内部零开销信任”（Parse, Don't Re-Validate）**：
   - 仅在跨进程 Socket 接收、外部配置文件读取、网络包入口处做**唯一一次**边界校验并转换为合法强类型（Newtype / Validated Struct）。
   - 进入 `vultra-compositor`、`hyperspace-wm` 等内部模块与渲染热路径后，**信任内部类型不变量**——严禁层层函数重复判空校验，严禁为逃避生命周期分析而在帧循环中无故 `.clone()` 集合、滥用 `Arc<Mutex<T>>` 或插入非退出路径的 `vkDeviceWaitIdle / vkQueueWaitIdle` 同步阻塞。
5. **拒绝过度抽象神龛（Direct Code over Boilerplate）**：
   - 能用一个直白的 `struct` + 纯函数表达的逻辑，**严禁**堆砌单实现 `Trait`、`Factory`、`Builder`、`Manager` 或多层间接包装。代码行数以最短、最直接、零死代码为准。
6. **高信噪比测试与“测试不可篡改”红线（No Test Bloat or Goalpost Moving）**：
   - **禁止**为凑测试数量编写测结构体字段赋值、测简单序列化、或新建脱离真实业务代码的纯 Mock 模拟测试框架；测试只覆盖真实核心数学不变量（几何求交、OKLCH/APCA 公式、状态机原子性）与真实端到端集成。
   - 当既有测试或门禁（如 `P99` 阈值、相邻按钮命中仲裁、零泄漏断言）失败时，**必须修复生产代码，绝对禁止通过删除断言、放宽误差阈值或修改测试预期来强行刷绿 CI**；任何对已有测试文件的改动必须在提交摘要中单独列出理由。
7. **汇报前强制 `git diff` 自审清单**：
   - 每次提交或汇报完成前，必须自检 `git diff` 确认未引入：`fallback`（未授权隐式降级）、`legacy`、`compat`、`placeholder`、`todo!`、生产路径 `unwrap_or_default` 吞错、热路径多余 `.clone()` 或 `WaitIdle`。

## 4. 分级验收与状态更新纪律

每次完成子任务后，同步更新本目录的 `ROADMAP.json` 与 `MILESTONES.md`，严格区分四个证据等级（**绝不混用或跨级宣称完成**）：

> **默认无人值守、隔离模拟优先铁律**：在推进任何实机功能与交互验收时，**默认处于无人值守状态**。所有桌面菜单导航、应用库/二级文件夹打开、手柄射线点击与滑动滚动、空间键盘输入、窗口抓移、多窗转头帧率基准、双眼读回截图及退场零泄漏检查，**必须优先在显式隔离的虚拟调试会话中利用 6DoF 头姿 + 双手柄模拟全自动跑通**（验收完自动切回干净生产会话并归还硬件窗口），**严禁在中途停下来要求用户拿实体手柄代点可自动化的操作**。仅将真正无法软件替代的事项（物理手柄配对组合键、实体长按/审批手感、声音/震动体感与最终主观佩戴观感）汇总到整轮收尾后一次性交由用户确认。

1. **`spec_and_unit_verified`**：协议 Schema、解析几何、约束求解器与状态机离线单测通过，零编译警告。
2. **`native_isolated_verified`**：ARM64 锁定依赖离线构建通过，在隔离环境开启 `VK_LAYER_KHRONOS_validation` 达到 `0` 错误 / `0` 警告，FD/DMA-BUF/FastRPC 退出引用清零。
3. **`device_ab_verified`**：在目标头显同热稳态下完成 **A（0.x 基线）→ B（1.0 候选）→ A（回退复核）** 对比，用 `lumen-bench` 记录真实 DRM GPU 执行时间（ms/s）、整机输入与电池净功率（W）、帧间隔 P50/P95/P99 与丢帧计数。
4. **`wearer_accepted`**：真人佩戴确认文字锐度、转头停转稳定性、双手操控跟手度与晴空·澄光视觉观感通过。

## 5. 公开仓库脱敏规范

本目录所有文档、配置、JSON 清单与测试脚本均按公开仓库标准维护：保留真实 Git 作者与提交时间，但**严禁写入本机绝对路径、局域网 IP、个人联系方式、具体活动日期、设备序列号或每台设备私有的传感器标定数据**。所有跨仓引用一律使用相对路径（如 `../xr-shell`）与公开包名/提交摘要。

**严禁将实机截图、相机透视画面（VST/Passthrough）或实机录屏视频提交到 Git**：包含 `screenshots/*.png`、`workbench/*.mp4` 在内的一切真机拍摄/读回图像与录屏一律只保存在仓库外的本地忽略目录（例如上级 `reports/device/`），Git 仓库内仅提交脱敏后的 JSON 清单、SHA-256 摘要、逐帧性能指标与报告文本。

## 6. 存储分级、冷盘保护与零冗余构建纪律

1. **三层介质严格分工**：
   - **`/tmp`（内存 tmpfs）**：仅存放运行态 Unix socket 与极小临时文件（单任务峰值 `< 1 GiB`），严禁放置 QEMU 镜像、Cargo `target/`、rootfs 或大日志；任务结束前清空。
   - **高速 NVMe 热构建区（`$LUMEN_BUILD_ROOT`）**：全部高频随机读写（Git worktree、唯一 `CARGO_TARGET_DIR`、CMake/dpkg 编译、离线 `vendor/`、单份只读共享 QEMU 底镜像）留在 NVMe 本地目录，**严禁将高频编译目录或缓存指向机械/氦气冷归档盘**。
   - **机械/氦气冷归档盘**：仅用于里程碑收尾后的低频顺序大文件冷备（最终镜像、已验证基线备份、封存 `.tar.zst`），绝不用于日常编译。
2. **单槽复用 + 即用即收（禁止每实验新建 target / 拷贝 VM）**：
   - 所有分支与实验共享唯一的 `$LUMEN_BUILD_ROOT/target` 与 `$LUMEN_BUILD_ROOT/cmake-active/<repo>`；严禁新建 `l4-*-target`、`*-diagnosis` 等一次性 Cargo/CMake 构建树，严禁复制多份 QEMU 根镜像（统一以只读底包 + `-snapshot` 或临时 qcow2 overlay 启动，用毕即删）。
   - 每轮验收将最小可复现证据摘要归档入仓后，**当场删除**本轮临时诊断输出、过期 debug 产物、已淘汰候选包与不再活跃的旧阶段 worktree（Git 提交均在主仓对象库保留）。`$LUMEN_BUILD_ROOT` 常态总占用控制在 **`<= 20 GiB`**；NVMe 根盘低于 **120 GiB** 时暂停新增大体积构建，先回收中间产物。
   - 严禁触碰或删除受保护基线（当前及上一版 recovery 镜像/模块、私有权重/标定、`hardware-window.json` 与未提交源码）。
