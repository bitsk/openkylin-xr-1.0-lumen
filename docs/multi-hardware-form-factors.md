# 多硬件形态统一架构规范：一体机直驱、独立主机 + WiVRn 无线头显与 DP 光学 AR 眼镜

openKylin XR 1.0（Project Lumen）定位为**跨硬件形态的通用空间操作系统**，绝不绑定死单一头显型号。系统通过统一的设备能力契约（`DeviceCapabilityProfile`）与可插拔呈现/输入后端，使同一套 **HyperSpace 空间桌面、天象（Aether）主题引擎、原生工具生态与 DSH（AG-XRUI）智能体** 在三大主力硬件形态上提供一致且符合各自物理光学特性的最优体验。

---

## 1. 三大一等公民硬件形态全景对比

| 维度 | 形态 A：独立一体机原生直驱<br>（Standalone All-in-One） | 形态 B：独立算力主机 + WiVRn + 头显<br>（Wireless Streaming Host） | 形态 C：主机/笔记本 + USB-C DP AR 眼镜<br>（Tethered Optical AR Glasses） |
| :--- | :--- | :--- | :--- |
| **典型硬件组合** | 奇遇 MIX（A081）、VR700、骁龙 XR2+ / RK3588 一体机 | `amd64` / `arm64` / `riscv64` 台式机、工作站、Mini-PC + Quest 3 / PICO 4 / Vision / Android XR | 轻薄本、掌机、迷你主机 + XREAL / Rokid / VITURE / 雷鸟等 Birdbath 或光波导眼镜 |
| **呈现与传输后端** | `vultra-backend-kms-direct`<br>（单遍镜头反畸变光线投射直写双 DSI） | `vultra-backend-wivrn`<br>（免畸变合成 + `DMA-BUF` 零拷贝直喂 VAAPI/NVENC/Vulkan Video 硬编器） | `vultra-backend-ar-dp`<br>（通过 DRM Lease 独占眼镜 DP 口，`90/120 Hz` 针孔/微畸变高刷直出） |
| **光学混合模式** | `OPAQUE` + 本机相机 `ALPHA_BLEND`（`aether.lingtou` 灵透） | `OPAQUE` + **头显本地全彩透视 `ALPHA_BLEND`**（主机提交透明背景，零隐私相机回传） | **`ADDITIVE` 加法光学混光**（纯黑 `#000000` 即物理全透明，自动启用 **`aether.jingtou` 晶透**） |
| **典型视场角与清晰度** | 宽视场（`95° ~ 110°` FOV），约 `20 ~ 25 PPD` | 宽视场（`95° ~ 115°` FOV），支持注视点编码保锐度 | **窄视场高锐度（`43° ~ 52°` FOV，高达 `45 ~ 55 PPD` Micro-OLED）** |
| **自由度与主力输入** | 6DoF 头姿 + 6DoF 手柄 / 板载光学手势 | 6DoF 头姿 + 远端头显手柄/手势/眼动 + **主机物理键鼠无缝混用** | USB HID 3DoF（或 6DoF）头姿 + **主机物理键鼠 / 触控板空间光标** / 蓝牙指环 + 语音指代 |
| **DSH 智能体算力路由** | `xr-cognitive.slice` 能效核隔离 + 端云/伴侣机协同 | **满血本地算力**：可直接调用主机 GPU/NPU 本地大模型或云端 API | 调用宿主笔记本/主机算力，兼顾移动离电续航控制 |
| **系统基座部署形态** | `standalone-appliance`（裁剪 2D 桌面，开机秒入空间会话） | 支持 `standalone-appliance`（无头空间主机）与 `workstation-companion`（与物理显示器桌面共存） | `workstation-companion`（笔记本内屏正常办公或化身大触控板，DP 眼镜即插即成空间副屏/主屏） |

---

## 2. 零设备硬编码铁律与 `DeviceCapabilityProfile` 抽象契约

**架构红线**：`hyperspace-wm`、`xr-panel-shell`、`xr-settings`、`xr-agxrui-bridge` 及所有上层空间应用**严禁判断具体设备型号名称（如禁止写 `if model == "a081"`）**。底层后端在会话握手时上报标准化的 `DeviceCapabilityProfile`，上层据此动态自适应：

```json
{
  "form_factor": "standalone_hmd | wireless_stream_hmd | tethered_ar_glasses",
  "tracking_dof": "6dof | 3dof",
  "fov_horizontal_deg": 46.0,
  "fov_vertical_deg": 28.0,
  "angular_ppd_estimate": 49.0,
  "supported_blend_modes": ["ADDITIVE"],
  "passthrough_owner": "local_camera | remote_client | optical_see_through",
  "input_capabilities": ["host_keyboard_pointer", "head_ray", "eye_gaze"],
  "panel_tech": "LCD | MICRO_OLED",
  "optics_type": "FRESNEL | PANCAKE | BIRDBATH | WAVEGUIDE",
  "electrochromic_dimming": false,
  "system_controls_scope": ["audio", "network", "aether_theme"]
}
```

*(扩展字段还涵盖：`has_eye_tracking` 硬件眼动能力、`panel_tech` (`LCD` | `MICRO_OLED`)、`optics_type` (`FRESNEL` | `PANCAKE` | `BIRDBATH` | `WAVEGUIDE`) 以及可选的 `electrochromic_dimming` 电致变色镜片档位控制。)*

### 能力诚实暴露原则
- **不伪造不可用开关**：如在 `wireless_stream_hmd`（WiVRn + Quest）模式下，头显自身管理守护边界、本地双敲与手柄配对，`xr-settings` 自动隐藏一体机专属的板载传感器/CDSP 校准页，转而展示 **WiVRn 串流码率、编码格式（AV1/HEVC/H.264）、端到端网络/解码延迟遥测与配对管理**（整合原 `openkylin-wivrn-dashboard` 能力进空间原生设置！）。
- 在 `3dof` 设备上，强制冻结虚拟世界平移偏移，使用经过校准的自然颈部旋转模型（Neck Model）保持面板等距球面稳定，杜绝无位置追踪时的漂移眩晕。

---

## 3. 三大形态的核心工程深度适配

### 3.1 独立主机 + WiVRn + Quest 3 / PICO：无损低延迟无线生产力工作站
WiVRn 服务端与 XROS 同源于 Monado `xrt` 架构，1.0 对其做一等公民级深度整合，并**以 Meta Quest 3 作为 WiVRn 无线串流与全彩透视的首选实机验证头显**：
1. **零拷贝硬编直通管线**：在独立主机（AMD VAAPI / Intel QSV / NVIDIA NVENC / 国产或 ARM Vulkan Video / V4L2 编码器）上，`vultra-backend-wivrn` 跳过一体机专用的面板桶形反畸变步骤，将合成帧通过 `DMA-BUF` 直接送入硬件编码器，压缩运动到光子（MTP）串流延迟；对焦点阅读区域优先保障 1:1 像素采样精度，消除串流文字色度抽样发虚（优先协商 10-bit / 高码率低延迟配置）。
2. **头显端全彩透视无缝联动**：当用户在 Quest 3 上将「天象 · Aether」切至「灵透（`aether.lingtou`）」时，主机立即通过 OpenXR `XR_ENVIRONMENT_BLEND_MODE_ALPHA_BLEND` 输出透明背景与预乘半透窗口，直接唤醒 Quest 3 原生高帧率双目彩色透视，实现“坐在自家书桌前，用真实机械键盘操作悬浮在空中的多块 openKylin 原生空间屏幕”。
3. **物理键鼠一等公民化（Spatial Desk Mode）**：新增**物理鼠标跨三维窗口无缝漫游（Seamless Spatial Pointer）**——当用户手离开手柄握住桌面鼠标时，自动收起空间射线，将二维鼠标增量映射在球面切向虚拟光标上，跨多个 2D/3D 空间窗口平滑穿行，彻底解决重度编码与办公场景下频繁举手柄的痛点。宿主 XR 窗口获焦时自动捕获物理鼠标；失焦时立即解除捕获、归还系统光标，并终止本次捕获的按键和拖动状态。捕获期间的相对运动由拥有该窗口的显示后端提供。

### 3.2 USB-C DP 接口 AR 眼镜：加法光学与窄视场自适应编舞
针对通过 USB-C DisplayPort Alt-Mode 直连的轻量化光学透视眼镜（单目 `1920×1080`、双目 `3840×1080` @ `90/120 Hz`）：
1. **即插即用 DRM Lease 与 USB HID 驱动**：
   - 接入 `xr-monado` 中的 USB HID 眼镜姿态驱动（读取眼镜内置 `500~1000 Hz` IMU 并执行前向姿态预测）；
   - 通过 `udev` 识别眼镜 EDID 并标记 `DRM_MODE_PROP_NON_DESKTOP`，使宿主桌面合成器（若处于伴侣模式）不将其误当作普通扩展显示器拉扯壁纸，而是直接把 DRM Lease 移交给 `vultra-backend-ar-dp` 跑满 `90/120 Hz` 独立空间帧率。
2. **「天象 · 晶透（`aether.jingtou`）」加法光学专属主题**：
   - 在 Birdbath / 光波导半透镜片中，黑色像素不发光即完全透明，而大面积浅白底板会产生刺眼的“白雾挡路效应”。
   - 当 `supported_blend_modes` 为 `ADDITIVE` 时，`aether-compiler` 自动切入 **`aether.jingtou`（晶透）**：天穹背景输出严格 `(0, 0, 0, 0)` 纯黑全透；面板材质转为低底色辉度（防止环境光叠加发白）、高锐度 `1.5px` 亮青白微边框与超高对比度霜白字迹，让窗口宛如悬浮在真实空气中的激光全息晶片，同时大幅降低 Micro-OLED 发热与功耗。
3. **窄视场角（`~46°` FOV）自适应空间编排**：
   - 在 `46°` 窄视场下若照搬 VR 的 `±35°` 三屏平铺，两侧窗口会被视场硬边界切碎。
   - `hyperspace-wm` 与 `xr-agxrui-bridge` 根据 `fov_horizontal_deg < 60°` 自动切换为**“中心聚焦 + 轨道轮转（Orbit Carousel） / 视野角随行（Sideview Pin）”**构型：主窗口精确占满黄金清晰视野的 `75%~85%`，水平 FOV 小于 44° 时只显示主窗，保留轨道轮转。44° 至小于 60° 时，相邻窗口仅在左右边缘露出 `2.5°` 柔和玻璃侧沿提示存在，用户用快捷键、鼠标滚轮侧拨或 DSH 语音即可沿球面轨道丝滑旋入主视野；行走或移动办公时支持一键钉在视野右上角做轻量化随行提词/终端窗。

---

## 4. 脱离硬件绑定、可插拔硬件优化与「镜像形态 × 支持设备矩阵」发布模型

虽然奇遇 MIX（A081）与 VR700 是 1.0 阶段的核心开发与参考验证一体机，但 **openKylin XR 1.0 的最终发行镜像严禁绑定特定芯片或头显硬件**。系统严格分为两层：
- **通用核心层（`openkylin-xr-core`）**：零板级固件、零特定内核/芯片假设，面向 **`amd64` / `arm64` / `riscv64`** 通用 UEFI 主机与标准 Vulkan/Mesa（Intel、AMD、NVIDIA、Panfrost、llvmpipe）及标准 `DRM_FORMAT_MOD_LINEAR` 路径保障完整体验（核心 Rust 栈强制保持无架构锁死的可移植编译，SIMD 路径须带标量/RVV 回退）；
- **可插拔硬件优化层（Runtime Capability + `xr-board-*` 覆盖包）**：各组件保留特定硬件加速能力（如 Adreno `QCOM_COMPRESSED` UBWC、SM8250 大/小核 `cpuset`、A081/VR700 光学网格与 `QSP1`、Intel QSV / AMD VAAPI / NVENC / V4L2 硬编解），全部通过运行时 Vulkan/DRM/内核探测或独立板级覆盖包按需启用。

### 4.1 1.0 最终交付的「镜像形态 × 支持设备矩阵」

| 镜像 / 交付形态 | 目标架构 | 适用设备与连接形态 | 是否绑定特定硬件 | 硬件优化启用方式 | 1.0 支持等级 |
| :--- | :---: | :--- | :---: | :--- | :---: |
| **1. 通用空间主机 ISO**<br>(`openkylin-xr-appliance-iso`) | `amd64` / `arm64` / `riscv64` (UEFI) | 专用 Mini-PC / 空间算力盒 / 工作站 + WiVRn 头显（Quest 3/PICO）或 USB-C DP AR 眼镜 | **否（完全通用）** | 运行时自动探测 VAAPI / QSV / NVENC / Vulkan Video | **Tier 1 主力（`amd64`/`arm64`）**<br>**后期验证（`riscv64` + WiVRn）** |
| **2. 工作站共生套件**<br>(`openkylin-xr-companion` APT) | `amd64` / `arm64` / `riscv64` | 已有 openKylin/Linux PC、笔记本或 RISC-V 主机 + Quest 3 (WiVRn) / DP AR 眼镜 | **否（完全通用）** | 复用宿主内核与 GPU 驱动（RISC-V 外接 PCIe AMD/Intel 独显走标准 RADV + VAAPI/Vulkan Video，SoC 走通用 LINEAR/V4L2），零破坏宿主桌面 | **Tier 1 主力（`amd64`/`arm64`）**<br>**后期验证（`riscv64` + WiVRn）** |
| **3. 通用 ARM64 / RISC-V 可启动底包**<br>(`openkylin-xr-{arm64,riscv64}-generic.img`) | `arm64` / `riscv64` (UEFI / microSD) | 通用 ARM64/RISC-V SBC、工作站主板、分体算力盒、未来开放头显（如 Steam Frame microSD） | **否（通用核心 + 按需覆盖）** | 通过 `xr-board-*` 覆盖包按需附加 DTB/固件/光学标定；`riscv64` 严禁拉入高通 ARM64 板级包 | **Tier 2 通用基线**<br>（`riscv64` 后期实机验证） |
| **4. 参考一体机板级覆盖镜像**<br>(`openkylin-xr-board-{mix,vr700}`) | `arm64` | 奇遇 MIX (A081)、VR700 研发验证机 | **仅覆盖层绑定**（由通用核心 + `xr-board-*` 拼装） | 启用 `xr-kernel`、Adreno UBWC、SM8250 绑核、`QSP1` | **Tier 1 参考验证机** |
| **5. 开发者模拟镜像**<br>(`openkylin-xr-dev-qemu`) | `amd64` / `arm64` / `riscv64` | 无头显宿主桌面开发与自动化 CI 回归 | **否** | Venus / VirGL / llvmpipe 模拟栈 | **Tier 1 开发基线** |

> **RISC-V 64 (`riscv64` + WiVRn) 专项约束（架构兼容先行，实机验证后置）**：
> 1. 所有 1.0 核心 Rust/C 仓库在日常开发中保持对 `riscv64gc-unknown-linux-gnu` 的源码可移植性（如 `xr-app-sdk` SIMD 必须保留通用标量回退、不引入 x86/ARM 独占内联汇编或硬编码预编译二进制）；
> 2. `xr-agent-dsh` 依赖的 Node.js / npm 插件栈须避免绑定仅提供 x86_64/arm64 预编译 native addon 的三方包；
> 3. 首选验证形态为 **RISC-V 主机（配 PCIe 独显或带硬件编码器的 RISC-V SoC）+ WiVRn + Quest 3/PICO**，实机联调安排在 `amd64`/`arm64` 主链路收敛后的后期阶段推进。

### 4.2 双模部署基座（Appliance vs. Companion）

为同时满足“一体机/专用空间主机”与“日常 PC 外接 Quest 3 / DP 眼镜”两类用户，`xr-image-tools` 与 `openkylin-xr-integration` 共享同一自建软件源（`xros-apt`）输出两套运行态配置：

1. **`openkylin-xr-appliance`（原生空间独占基座 —— 面向通用空间主机、一体机与无头算力盒）**：
   - 应用 `openkylin-base-tailoring.md` 全量裁剪：移除 `lightdm`、传统 2D 合成器与 2D 屏保锁屏，开机经 `xr-login@.service` 直接进入空间桌面（或无头启动 `wivrn-server` 等待 Quest 3 连入即唤醒空间会话）。
2. **`openkylin-xr-companion`（工作站共生套件 —— 面向带物理显示器的 PC 与笔记本）**：
   - 不卸载宿主现有的物理屏幕登录与办公环境；
   - HyperSpace、`xr-wayland`（使用独立私有 `WAYLAND_DISPLAY` socket）、`xr-settingsd` 与 `DSH` 运行在完全隔离的空间会话作用域中——**插入 DP AR 眼镜或连上 Quest 3 WiVRn 时秒级激活三维空间工作台，拔下眼镜或断开串流时自动归还资源，宿主物理屏幕上的原有工作毫发无损**。

---

## 5. 面向新一代前沿 XR 硬件的战略延伸与原生架构红利

### 5.1 作为 Valve Steam Frame 的第三方原生空间生产力系统（「双栖工作站」形态）
Steam Frame 具备顶级开放 ARM64 硬件底座（骁龙 8 Gen 3 `SM8650`、16 GB LPDDR5X、`2160×2160` 72~144 Hz、内置硬件眼动追踪、主线化 Linux 驱动与**物理 microSD 卡槽**），但其官方桌面路径采用 `gamescope --backend openvr` 将传统 2D KDE Plasma 整体塞作单个 SteamVR Overlay，并非原生多窗口三维空间操作系统。openKylin XR 1.0 可在其上发挥独特代际优势：
1. **microSD 零刷机双系统即插即启**：依托开放引导与 microSD 卡槽提供独立可启动 `openkylin-xr-appliance` 镜像——不动机内原厂游戏系统，插卡即变身 `120/144 Hz` 原生 Linux 空间智能工作站，拔卡即回原厂游戏环境；
2. **眼动追踪驱动的零抬手 `AG-XRUI` 与注视点单遍投射（Eye-Tracked Foveated Ray-Cast）**：
   - **眼看即指代**：将硬件 `eye_gaze` 接入 `AG-XRUI` 上行指代帧，用户注视目标窗口（边框浮现克制的 Fresnel 微高光响应）配合手指轻捏或语音即可由 DSH 完成操控，彻底解放双手；
   - **注视点单遍采样**：在 `vultra-compositor` 单遍畸变光线投射中，仅对注视点中心 `15°` 锥角执行满分辨率超清各向异性采样，外围余光区平滑降采样，大幅压降像素带宽以稳跑 `120 / 144 Hz`；
3. **16 GB 大内存端侧满血智能体**：充足内存与 NPU/GPU 余量允许在头显本机 `xr-cognitive.slice` 内离线常驻量化端侧大模型，实现断网环境下的全功能 DSH 空间智能。

### 5.2 分体式设备（`<100g` 超轻头显/眼镜 + 口袋算力盒 Compute Puck）
面对行业将电池、散热与主芯片外置为口袋算力盒（Puck）、将面部重量压入 `80g ~ 110g` 的分体式演进趋势：
1. **开放 Linux 空间算力魔盒（Open Spatial Puck）**：任何支持全功能 USB-C（DP Alt-Mode + 高速 USB3 传感器回传）的便携 ARM64 / x86 主机刷入 `openkylin-xr-appliance` 后即成为标准空间算力盒，实现**“算力主机与头戴光学显示器解耦升级”**；
2. **三态热流转与“摘镜无头随身 Agent（Headless Pocket Agent）”**：
   - **移动态**：口袋算力盒直驱 `<100g` 分体头显移动办公；
   - **桌面态**：回工位接入扩展坞，空间窗口不断连，无缝接管桌面机械键鼠与局域网算力；
   - **摘镜伴侣态**：摘下或拔出超轻头显时，口袋算力盒不强制关机中断任务，而是自动关闭图形合成进入极低功耗**无头 DSH 守护态**，后台继续完成编译或 `dsh-goal` 长任务并通过耳机语音交互，重戴头显瞬时恢复最新空间微件；
3. **物理电致变色镜片联动（Electrochromic Aether Sync）**：通过 USB HID 将分体眼镜的电致变色遮光档位（`0% ~ 100%`）纳入「天象 · Aether」统一曲线——切「晶透」自动变透看清现实桌面，切「星野」或打开 `xr-cinema` 自动将物理镜片调至全暗沉浸态。

### 5.3 超薄 Pancake + 双 2.5K~4K Micro-OLED 头显（高 PPD 超轻形态）
针对采用硅基 Micro-OLED（`35 ~ 50+ PPD`）与折叠光路 Pancake 镜头的 `<150g` 超薄头显，`Vultra-Direct` 架构拥有三项物理级先天契合度：
1. **天然免疫双 4K 超采样显存雪崩**：传统两遍合成在双 4K 头显上必须先渲染并读写两张约 `5K×5K` 的未畸变巨图，移动芯片与轻薄主机带宽极易崩溃；而 `Vultra-Direct` 单遍畸变光线投射不分配未畸变中间巨图，按需采样原始窗口 `DMA-BUF`，使双 4K 头显也能轻松跑出视网膜级文字；
2. **Micro-OLED 自发光热控与亚毫米防烧屏（OLED-Aware Aether & Spatial Orbit）**：识别到 `MICRO_OLED` 面板时，默认优先采用低平均图像电平（Low-APL）深邃材质以削减超薄机身前端发热；对常驻三岛 `xr-panel-shell` 启用用户无感的**亚毫米球面慢速呼吸微移（每分钟缓移 `1~2 mm`）**，从物理上消除静态 UI 像素老化烧屏；
3. **Pancake 边缘平场与反偏振鬼影（Anti-Glare Tuning）**：在单遍畸变 Shader 中支持按光学标定补偿 Pancake 边缘亮度衰减（Vignetting），并由 `aether-compiler` 抑制极端纯黑底配刺白块的高反差跳变，显著减轻折叠光路内部的多重偏振眩光（Glare）。
