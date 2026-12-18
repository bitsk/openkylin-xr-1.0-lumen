# openKylin XR 1.0「澄光 · Lumen」里程碑与任务分解（L0–L6）

本文档定义交由 Codex 推进的 **openKylin XR 1.0（Project Lumen）** 研发路径。所有任务按依赖有向无环图（DAG）编排，每个任务均明确**唯一归属模块、具体交付物、禁止越界项与量化验收门禁**。

---

## Direct 桌面裸手交互

在「控制中心 → 交互与透视」启用手势识别。选择「自动」后，已连接的手柄静置 3 秒、裸手稳定可见 0.3 秒即可切到手势。移动手柄或按键可切回。需要设备已配置实时手追踪服务、私有模型和标定，手势默认关闭。

- 食指与拇指捏合可点按，保持捏合可拖动。握拳抓移窗口，双手抓住同一窗口可缩放。
- 中指与拇指捏合后上下移动，应用窗口支持惯性滚动，支持翻页的系统面板每次手势翻一页。
- 距眼睛 45 厘米内的面板按钮可用伸直的食指戳按。先接近，触碰后撤回，侧移离开按钮会取消。
- 张开左手，指尖向上，翻掌朝向自己并稳定保持 0.6 秒。桌面切换控制中心，沉浸应用切换系统菜单。

追踪失效、生产者变更和手柄接管都会取消未完成的手势，恢复后需松手再操作。受保护的确认仍需实体手柄。Direct 订阅现有手追踪服务，沿用头部跟踪的相机所有权。

组件锁 `0f07fb3` 的 MIX 与 VR700 配方各完成 6 个组件、18 个 ARM64 构建包的离线校验。两端的 Direct 桌面、控制中心和会话包摘要一致。Direct 运行库沿用各自板级构建配方，必须按型号选包。VR700 核对了 5 项运行库文件，其中 xr36 的 Direct 库和头文件为新候选，原 xr34 实机记录保留在路线图。未更新头显。待验证隔离会话中的画面与资源回收、实机切换延迟、误触率和佩戴手感。

## 空间设置与设备管理

「我的设备」汇总系统版本与存储。关于本机分列 XR 版本、代号、基础发行版、运行内核、组件和硬件信息。发布信息由发行记录生成，静态组件版本随构建写入。其余字段读取当前系统和活动显示配置。未上报的显示参数保留为未提供。个人文件仅在点选统计后读取。

**空间设置 1.0.20**（`bebd5e3`，构建锁 `2e53a51`）已单独升级至 MIX 和 VR700。窗口距离保持 1.65 米，宽高由 0.94 × 0.62 米调整为 1.34 × 0.79 米，正文宽度从 578 增至 876 个逻辑像素。首页采用设备插图、容量条和双列快捷入口，关于本机将五项系统信息合并成表。容量条和布局预览的装饰图形不再遮挡射线点击。

两台设备各校验 30 个安装文件及 12 项组件版本，在隔离会话用模拟射线逐页取得 28 张双眼帧，实测窗口尺寸符合预期。临时用户配置中完成新窗口大小从大到标准的切换。正常桌面与跟踪均已恢复，无新增 GPU 故障。实机抓图未覆盖真人佩戴和实体手柄操作。

首轮按组件锁 `6f559f0` 将空间设置 1.0.18 及配套桌面、窗口服务和会话软件包部署至 MIX 与 VR700。每台校验 277 个文件，逐项核对系统发行信息、运行内核、十项已安装软件包版本与两项静态组件版本。主机隔离桌面另验证了分层返回、应用自启和默认应用、窗口大小、任务栏与空间键盘，退出后窗口管理器的连接数和文件描述符增量均为零。

两台头显分别在隔离会话中以模拟输入导航，读取 28 张 KMS 双眼帧。正常桌面下复核内核内存、主目录文件系统容量、每眼视口和显示配置。两台均为每眼 1920 × 1832，垂直同步实测分别为 71.986 Hz 和 72.003 Hz。水平视场角来自运行时配置，未做光学测量。抓图时手柄页显示空状态，正常会话恢复后两端均返回左右手柄记录。桌面与跟踪已恢复，无新增 GPU 故障。尚未做佩戴验收或性能对比。

**默认应用。** 组件锁 `6ca3dd4` 对应空间设置 1.0.23，配套会话服务 0.3.42+lumen21 与窗口服务 0.1.17+lumen3。MIX 补齐桌面类型索引，候选同时核对已安装应用声明，音频入口依赖本机可执行的播放器。正常桌面按网页、视频、音频、图片、PDF 顺序分别读到 MIX 1、1、1、1、2 个和 VR700 1、3、3、2、1 个候选。两台设备在临时目录完成五类关联设置、独立进程回读和自启动配置回读。通过系统文件关联打开临时 MP3 并解码，使用静音输出。完整重新登录、自启动执行和其他文件类型的打开效果待验。

**第二阶段。** 加入字号、设置距离、动效、首页快捷项、输入偏好、音频设备、免打扰、按应用门户权限、闲置时间、语言与时间。两台设备均验证免打扰往返、门户授权存取、缓存清理、移除测试快捷方式和测试应用包移入回收站。系统应用受保护，重复确认被拒绝。应用授权只约束使用对应门户的客户端。当前电源服务未直接授权休眠。实体输入、音频切换、门户客户端实际访问、用户 Flatpak 卸载及休眠唤醒待验。

**第三阶段。** 账户页显示登录身份与主目录权限。访客编辑器在隔离的临时文件系统、网络和会话总线中打开和退出，仍共享桌面和剪贴板。两端都在临时用户目录验证了还原偏好、重置布局及清除空间设置个人数据，保留测试文档。MIX 的签名目录检查比对 119 个已安装包，拒绝改动后的副本。VR700 缺少信任密钥。两机都是单系统根目录，未执行整机升级或擦除。独立系统用户登录、可恢复的整机更新和整机个人数据清除仍待系统集成。

MIX 校验 303 个安装文件，VR700 校验 291 个。两端分别核对 12 项组件版本，隔离会话用模拟射线逐页抓取 47 张双眼帧。正常桌面和跟踪已恢复，实测垂直同步分别为 71.993 Hz 和 72.010 Hz，未发现新增 GPU 故障。尚未进行佩戴验收或性能对比。

## 知微语音、空间任务与共享设置

[知微交互与配置](docs/zhiwei.md)已部署到 MIX 和 VR700，首轮双机语音实测组件锁为 `f19ab588ec92`。DSH 默认执行任务，Codex 与 Antigravity 需要独立登录和能力检查。可选语音包提供连续对话、朗读回复和开口打断。

VR700 更新至组件锁 `d37c29167d14`。按住麦克风后在按钮上松手可直接发送指令，移出再松手取消。进度只在胶囊内更新。空桌面上，快捷操作和 DSH 工具 `xros_set_theme` 均切换到了星野。隔离桌面另验证了模拟手柄按下与松开、无视场时切换及撤销。本次未升级 MIX。

两机对七条固定音频的空间专名纠正均从逐字命中 1 条提升到 7 条。同机外放经物理麦克风回录的四条连续语句中，MIX 命中 2 条，VR700 命中 1 条。改用暂停后确认插话的策略后，两机各播完三条预设回复。使用新合成的独立音源测试插话，两机各停播 2/3，逐字命中分别为 1/3 和 0/3。MIX 仍有回声引起的短暂停顿。插话识别仍不稳定，尚未进行真人佩戴验收，精确操作可用键盘输入。

在隔离桌面用模拟手柄验证空间键盘、密钥加密与删除，设置退出后 WM 的连接和文件描述符增量均为 0。浏览器验证跨页面读取本次会话模型与恢复默认。三种渠道各加载 25 个工具，单射线聚焦、撤销与双目标不足时拒绝布局均通过。胶囊、设置与调试服务已交叉编译为 ARM64。MIX、VR700 与 AR 伴侣完成构建计划检查，VR700 仍沿用不预装调试台的配方。

MIX 与 VR700 已验证本地 Paraformer 口述草稿、加密凭据读写与删除、DeepSeek Flash 和 Pro 在线切换，以及临时签名源的 DSH 升级和复查。两机均在原生桌面注册并释放设置页、胶囊和伴生体。VR700 口述与连续聆听使用经校准的麦克风通道。外部播报有问候语误识。真人佩戴、辅助引擎授权、常设更新源与性能对照仍待验证。

## 返回、页面布局与公共滚动（UI.P10.1–P10.3）

系统返回键和页面返回键按同一路径逐层退出。通知确认、剪贴板预览、知微回复与键盘切页保留所属面板。设置分页复用当前数据，已保存主题翻到第二页时仍显示可用的预设封面。[页面规范](docs/spatial-ui-standard.md)记录公共页头、内容区、页脚、分页和长文本阅读规则。

MIX 和 VR700 均升级七个共享软件包，最终使用 `xr-shell-direct 0.3.28+lumen49` 和 `xr-settings 1.0.17`。在两台真机的隔离 KMS 会话中模拟输入，剪贴板、通知、设置、知微、键盘五组操作通过。每台核验 21 张双眼读回图，其中 3 张是设置修复后的复测。沿用各设备上次验收的黑色边缘区域，双眼均无新增异常像素。生产桌面和跟踪已恢复，未发现新增 GPU 故障。

主机通过 73 项 Rust 测试和 19 项镜像工具测试。连接 AR 眼镜的电脑端软件包完成 amd64 构建。此轮未做佩戴、眼镜实机或持续帧率验收。

## 系统窗口与交互统一（UI.P9.1–P9.3）

HyperSpace 统一管理窗口归属、焦点与返回，Spatial Kit 提供面板、返回、确认和提示控件。控制中心的二级页共用一个窗口，应用库与控制中心互斥。键盘打开时隐藏 Dock 三岛及其命中区域。详见[空间 UI 规范](docs/spatial-ui-standard.md)。本节编号与 L6 的蓝牙里程碑分开记录。

82 项 Rust 测试通过，含独立 X11 和 Wayland 输入验证。四项发布输入测试通过。MIX、VR700 和 AR 伴侣构建计划使用相同上层提交。ARM64 公共组件与 amd64 伴侣包均已构建，伴侣包在隔离主机会话跑通控制中心打开设置和返回。VR700 在隔离直显会话中通过模拟射线、扳机和返回完成十组双眼读回，覆盖控制中心、Wi-Fi、原位返回、蓝牙、键盘、应用库、设置、网络与蓝牙、通知、桌面。首轮发现键盘遮挡 Dock，修复后复测通过。隔离会话的 Wi-Fi 操作受权限限制。

MIX 使用与 VR700 摘要相同的五个程序和同一套模拟操作，两轮各读回十组双眼画面。控制中心切页和返回保持原位，键盘打开时三岛隐藏、收起后恢复，应用库和设置均与控制中心互斥。逐张比对左眼时钟上方的区域，20 组画面中有 3 组出现块状花屏，分别为两轮的「设置 → 网络与蓝牙」和第二轮控制中心的蓝牙页。原始读回与导出图的异常区域像素一致，未记录到 GPU 故障。当时导航通过，画面问题在 UI.P9.6 修复并复测。测试后已核验生产桌面和跟踪服务，恢复原 Android B 并核对启动和恢复分区摘要。眼镜直显与佩戴观感待验，生产系统未升级。

## 应用返回、第三方子窗口与验收（UI.P9.4–P9.6）

**UI.P9.4 已实现。** 通知、剪贴板、键盘、知微、文件和影院按[共同的返回顺序](docs/spatial-ui-standard.md)逐层退出。在 MIX 上复现了知微关闭后最后一次悬停事件导致桌面退出的问题。修复后，两个机型均能关闭知微、回到桌面并继续提交画面。

**UI.P9.5 已实现。** Wayland 和 Xwayland 对话框与父窗口共用任务，弹出菜单保留父窗口内的相对位置。隔离主机会话使用真实 GTK 客户端，分别验证两种后端的对话框输入、Esc 和父窗口焦点恢复。

**UI.P9.6 双机验收通过。** 主机覆盖五种主题的 38° × 22° 和 100° × 90° 布局，每组连续 240 次空闲更新均未重新栅格化。前期 104 项 Rust 测试和 2 项影院 Vulkan 软件读回通过。本次通过 35 项 Direct 测试、18 项发布检查和 amd64 伴侣包隔离桌面验证。MIX 和 VR700 使用同一份组件锁，`xr-shell` 与 `xr-shell-direct` 从 `0.3.28+lumen44` 依次升级至 `+lumen45`、`+lumen46`。

**双眼画面。** 旧版在不透明窗口与部分分段相交时切换到裁剪网格，镜片边缘依赖局部清除。Vultra 改为在规则面板的所有分段覆盖完整光学网格。首轮修复消除了预览的大块花屏，VR700 的通知确认页仍在第 1207 像素分界处留下每眼 76 个异常像素。最终版将固定注视点渲染的内部分界对齐至 4 像素采样网格，保留物理端点、分色校正和注视点渲染。

两台设备各读回 24 组双眼图，覆盖晴空、流霞、星野、通知、剪贴板、键盘、文件与知微多窗口、蓝牙和网络设置。其中剪贴板预览和通知确认各重复四次。以旧版第 6、7 组双眼画面共同的纯黑区域为固定掩膜，旧版预览任一颜色通道超过 3 的像素数，MIX 左右眼分别为 2075、1814，VR700 为 11697、8178。最终版全部 48 组在同一掩膜内均无非零像素，逐眼检查未再见花屏。

**无截图持续帧率。** 另启无截图进程，隔离直显会话回放头姿和双手柄输入。每段 60 秒，以 DRM 刷新序号匹配 DPU 翻页完成及送达事件。每台各段均提交 4320 帧，4320 次刷新全部完成翻页，跟踪记录无溢出。显示帧包含异步时间扭曲，场景源帧数单列于 [ROADMAP.json](ROADMAP.json)。

| 场景 | MIX 显示帧率 | VR700 显示帧率 | MIX GPU P95 / P99（ms） | VR700 GPU P95 / P99（ms） |
| --- | ---: | ---: | ---: | ---: |
| 桌面 | 72.000 | 71.997 | 5.573 / 11.860 | 6.122 / 12.240 |
| 剪贴板预览 | 72.000 | 71.998 | 10.572 / 13.909 | 10.816 / 14.573 |
| 文件和知微静止 | 72.000 | 71.998 | 6.887 / 12.447 | 7.121 / 12.484 |
| 文件和知微模拟转头 | 72.000 | 71.999 | 12.974 / 13.140 | 12.568 / 12.988 |

截图流程首张至末张的提交频率为 MIX 70.617 Hz、VR700 70.535 Hz，无截图各段均为 72 Hz。剪贴板预览中，MIX 有 50 帧、VR700 有 48 帧 GPU 耗时超过一帧预算（1000/72 ms）。MIX 转头段有 4318 个有效 GPU 样本，显示次数按独立的 DRM 事件统计。回放调度分别错过 58 和 71 个时钟节拍，未发生背压丢样。

本轮未新增 GPU 故障。接手前 VR700 在旧版上曾发生 Adreno 挂起，原始转储已过期，保留了可用日志，原因仍待独立排查。两台已核验生产桌面、跟踪、程序文件和启动分区摘要。验收范围为 UI 布局、双眼读回与实机显示节奏。实物 AR 光学、影院 V4L2 硬解、长期稳定性和佩戴体验均未验证。

## MIX 手柄 Home 视野归中

MIX 生产桌面已恢复双手柄 Home 长按一秒归中。归中按当前头部朝向重设水平原点及正前方，保留地板高度和自然俯仰。MIX 上的三项 ARM64 回归共通过 80 个断言，覆盖实体按键数据的处理及空间变换。生产进程已记录右手实体 Home 归中。佩戴者确认左右手分别长按后，桌面均回到正前方。日志中这次归中与随后一次 Adreno GPU 挂起相隔约 136 秒。桌面已恢复，挂起原因待查。 [实机与软件验收记录](prototypes/l5-cognitive/device-acceptance/direct-controller-home-mix.json)

## MIX 佩戴体验与全功能复验

MIX 唯一生产根通过签名离线 APT 更新，整机重启后逐项核对了 119 个已安装包版本和 45 个交付文件摘要。工作台六个面板在局域网浏览器打开，空载 2888 KiB RSS、CPU 0.0%，GPU、相机及编解码设备句柄共 0 个。两手柄的 20 ms 轻振各对应一次无线发送，体验者确认两只手均有轻振。扬声器和麦克风完成声学回录，知微命令胶囊完成一次真实星野编舞，临时凭据已移除。

在带颈部平移、双 Pluma 窗和双手柄的实机测试中，两轮 72 Hz 慢速入窗均命中 252/252，快速扫窗均命中 180/180。正面阅读首轮命中 285/288，其中 219 个原生帧、66 个重投影帧，三次漏帧分别发生在从重投影切回原生的第一帧。复测命中 288/288，其中 281 个原生帧、7 个重投影帧。90 Hz 正面阅读命中 355/360。首轮 72 Hz 正面阅读的原生 GPU P50/P95 为 12.13/12.92 ms，距 8–10 ms 目标仍有差距。

Turnip 实际使用三档着色密度，中心图卡 18 个测点的双眼 RGB 斜边 MTF50 均与关闭 FFR 时相同。天空分类 GPU P50/P95 从 5.43/6.20 ms 降至 3.92/3.98 ms，仍高于 2.5 ms 目标。冷启后 Pluma、Xwayland MATE 终端和 1280×720 Venus 硬解影院均从空间桌面正常打开、退出。体验者在冷启后的生产桌面用实体手柄点中 3D 伴生体，确认看到「知微」命令胶囊。隔离空间射线也能从 Dock 点开同一胶囊，生产会话的真实 DSH 编舞另行验证。图像仅保存在本机，公开记录含逐帧数值和摘要。[本轮实机验收](prototypes/l5-cognitive/device-acceptance/experience-mix.json)

## MIX 1.0 生产根升级

MIX 的唯一生产根已通过签名离线 APT 升级。发布源的 58 个包逐个匹配锁定摘要，ARM64 镜像通过离线安装和 14 个 ELF 依赖闭包检查。升级后 dpkg 审计通过，标定、手柄锚点与网络配置的摘要一致。工作台、主题主按钮、Dock 玻璃背景及灵透 GTK 深色联动已进入同一组件锁。

冷启后，MIX 从唯一生产根进入 Vultra-Direct --atw 桌面。48 个有效头追包的首包包龄为 0.276 ms，P95 为 2.318 ms。两轮 72 Hz 实机隔离动态复验中，入窗分别命中 252/252 与 252/252，快扫分别命中 180/180 与 180/180。正面阅读首轮漏了两个不相邻的 VBlank（286/288），复测为 288/288。归还桌面时头追首包为 0.181 ms，P95 为 1.478 ms。逐帧记录、对照组与回退统计见 `dynamic-motion-mix.json`。

工作台随桌面启动。局域网浏览器通过令牌打开六个面板，生产会话拒绝虚拟输入。退出光学与相机预览后，工作台 RSS 为 4312 KiB，空载 CPU 为 0.0%。窗口缓存已按空间深度绘制并拾取。双眼读回确认主按钮、Dock 图标与电量可读。图像仅留本机，公开清单记录摘要。隔离回放已停止，硬件窗口已归还。

MIX 已恢复本机出厂 Wi-Fi 地址。重连及整机重启后，网卡地址与路由器 DHCP 租约一致，局域网工作台通过令牌访问，头追首包包龄为 0.671 ms。机内 recovery 保持原验证摘要。单机 recovery 打包已用历史输入重新封装并解包，核对了出厂地址、内核和 ramdisk。公共镜像的 WLAN 节点不携带单机地址。

## MIX 动态转头与图集复审

MIX 已在真实 KMS 面板上完成带颈部平移的双 Pluma 转头对照。注入目标为 800 Hz，交付版本在 72 Hz 与 90 Hz 两次回放中实测为 793.04 Hz 和 795.08 Hz。72 Hz 的背向、入窗、快速扫窗和正面阅读四段全部命中物理 VBlank。90 Hz 入窗命中率由 92.675% 提高到 98.095%，快速扫窗由 89.778% 提高到 95.556%，正面阅读由 100% 降至 98.333%。交付版本在两档刷新率下均未出现连续两次漏帧、跟踪空帧或历史复用失败后的同步重绘。四种皮肤的原生 GPU 净增量为 0.078–0.430 ms，晶核上叠加工作光环另增 0.248 ms。

实机光学图板 18 个 RGB 通道的 MTF50 一致。晴空、流霞和星野之间的三次 600 ms 过渡中，双 Pluma 提交、面板上传及全景上传增量均为零。星野下 GTK 文本区实测为 RGB(45,45,45)。冷启动 Pluma 后立即切换的另一组测量中，每段另有 1 次客户端提交及 240 字节上传。前述零增量测量在双窗内容静止后开始。最终录像头 110 帧中，边缘近黑区域超过整帧 0.1% 的采样由 30 帧降至 0 帧。五张双眼读回和单眼 30 秒 Venus 录像仅在本机保存。受保护卡片记录的是隔离演练，物理授权与佩戴舒适度仍待确认。

[逐帧动态数据](prototypes/l5-cognitive/device-acceptance/dynamic-motion-mix.json) · [五张图的摘要](prototypes/l5-cognitive/device-acceptance/screenshots/manifest.json) · [演示录像指标](prototypes/l5-cognitive/device-acceptance/workbench/acceptance.json) · [离线安装闭包](prototypes/l5-cognitive/device-acceptance/mix-cold-root.json)

真人终审约 15 分钟。先用 5 分钟在 72 Hz 慢速入窗、快速扫窗和双窗阅读中检查卡顿与边缘闪烁。再用 5 分钟检查星野文字、晴空焦点窗、透视下的 Dock、伴生体与工作光环。最后用 5 分钟比较 90 Hz 快扫，并以真实手柄完成一次保护卡确认和一次拒绝。

## MIX Direct 实体手柄

左右实体手柄分别使用原厂 3D 模型、握持标定和瞄准射线。MIX 上采样的 7 张原生帧、424 张 ATW 帧均在左右眼测到两个模型和两条射线的可见片元。两张交换链双眼读回已在本机核图，完整验收会话 Vulkan Validation 错误与警告均为零。正常生产桌面已恢复。真人终审保留双手自然握持方向与实际点击落点。[实机验收与图像摘要](prototypes/l5-cognitive/device-acceptance/direct-controllers-mix.json)

Direct 已接回两只手柄的桌面操作。实体扳机能点 GTK 与 Dock，握把能抓移窗口。最终版本在 MIX 的 5,358 次扫描中记录到 15 对命中目标的扳机按下／松开、4 对握把按下／松开、3 次 GTK 按钮回调，期间手柄席位断开与输入路由错误均为 0。体验者确认抓移后可以继续点击。双手缩放、辅助键和滚动的覆盖范围见[手柄交互验收](prototypes/l5-cognitive/device-acceptance/direct-controller-input-mix.json)。

## MIX 流霞与星野全景

`1.0.3~lumen1` 使用十二张独立的 1254×1254 方向原画，生成两张 4096×2048 全景。按照晴空原版的上空环带统计，90° 周期明暗幅度从 0.309 降至 0.050（流霞）、从 5.760 降至 0.172（星野）。同视角局部亮度细节的八方向中位数分别由 1.43 提高到 4.11、由 1.33 提高到 2.91。两套素材的反经线和极点误差均为零。此处数值来自离线纹理。

MIX 生产桌面已加载两套新纹理，已核对摘要、原生天空像素、过渡完成、面板计数推进和真实头追首包，归还时停留流霞。真人终审保留斜向转头、抬头看云纹和银河，以及阅读距离下的清晰感。完整系统根已在主机使用签名源离线安装；此次实机更新范围为两份环境数据包。[纹理、MIX 与镜像验收数据](prototypes/l5-cognitive/device-acceptance/aether-panorama-mix.json)

## 里程碑依赖拓扑

```text
                    ┌──► L1 (HyperSpace 场景解耦 + 单层复用上限实测) ──► L3 (扶正原生 Monado · 去桌面 SteamVR) ──┐
L0 (契约与测量探针) ─┤                                                                                          ├──► L4 (Vultra-Direct 单遍畸变直显) ──► L5 (DSH + AG-XRUI 智能空间桌面) ──► L6 (1.0 发行版总验收)
                    └──► L2 (Wayland DMA-BUF + UBWC + 视频零拷贝) ─────────────────────────────────────────────┘
```

> **并行调度提示**：完成 `L0` 后，`L1`（`xr-shell` 内部解耦）与 `L2`（`xr-wayland` / `xr-cinema` 零拷贝数据面）互不阻塞，Codex 可在两个独立 `lumen/*` worktree 中并行推进。

---

## L0：契约冻结、性能探针与预研沙箱

**阶段目标**：在不触碰任何 0.x 运行组件的前提下，建立统一的端到端实机能效/帧耗时自动化采集探针，并冻结 1.0 核心 Rust Trait 与 `AG-XRUI v0.1` 机器可读 Schema。

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁（`spec_and_unit_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L0.1** | `openkylin-xr-1.0-lumen` | 编写 Worktree 与外部构建脚手架说明，登记相邻 0.x 仓库当前锁定基准提交摘要（只读引用 `../xr-image-tools/components.lock.json`）。 | 严禁修改相邻 0.x 仓库分支或工作树。 | 基准快照记录与锁文件一致，相邻仓库 `git status` 保持原状。 |
| **L0.2** | `prototypes/lumen-bench` | 实现统一性能与能效采集工具 `lumen-bench`：按固定采样窗口读取 DRM per-client GPU 累计耗时（ns → ms/s）、电源接口输入功率与电池净放电功率（W）、帧间隔 P50/P95/P99、VBlank 错过计数及进程 FD/DMA 计数，输出标准化 JSON。 | 采集探针自身 CPU 占用须 `< 0.5%`，不打开相机或图形上下文。 | 离线自测通过；可在现有 0.x 环境无侵入运行并产出完整基线 JSON。 |
| **L0.3** | `prototypes/scene-contract` | 定义 `CompositorBackend` Rust Trait、跨设备能力协商结构 `DeviceCapabilityProfile`（覆盖一体机直驱、WiVRn 无线头显、DP 光学 AR 眼镜的 FOV / DoF / BlendMode / 输入源）、平面/柱面统一几何结构 `SpatialSurfaceDesc` 与 `SpatialUndoStack` 原型及单元测试。 | 严禁出现具体设备型号字符串分支；不在此阶段接入 Vulkan 或 OpenXR 实例。 | `cargo test --offline` 100% 通过，宽视场（`100°`）与窄视场（`46°` AR 眼镜）构型求解断言全通，零编译器警告。 |
| **L0.4** | `prototypes/ag-xrui-schema` | 编写 `AG-XRUI v0.1` 与 `xr-aether/1.0` JSON Schema 及 Rust 校验/编译器原型（覆盖 `DEIXIS_FRAME`、`LAYOUT_INTENT`、`SURFACE_UPSERT`、`THEME_SYNTHESIZE`、`PREVIEW_GHOST`、`TRUSTED_GATE`、`UNDO` 七类核心载荷，以及 `aether-compiler` 的 OKLCH/APCA `Lc >= 75` 对比度硬钳位与人体工学越界拦截）。 | 协议中禁止出现裸四元数、任意脚本、荧光脏暗晕或未登记样式路径。 | 正反例契约测试（合法意图放行、低对比度配色自动校准、越界仰角/过近距离钳位或拒绝）100% 通过。 |

---

**L0 进度**

- L0.1 已核对组件锁的全部 20 个提交与相邻仓库状态。复核命令见 `prototypes/README.md`。
- L0.2 已在 VR700 当前 Alpha 双眼桌面与相机头追会话完成采集。专用 OpenVR 后台观察器按批读取成熟帧。30 / 60 秒两个独立窗口分别采到 2,701 / 5,398 帧，探针与观察器合计占单核 0.2578% / 0.1885%，均通过原定 < 0.5% 门槛。已从逐帧历史独立重算分位数与掉帧数。[VR700 基线](prototypes/lumen-bench/baselines/vr700-alpha.json) 保留两窗功率、各 DRM 客户耗时、进程句柄及原始 JSON 摘要。L0 四项完成；MIX 空闲后独立补测。
- L0.3 已通过离线几何、100° / 46° 构型、阻尼过渡及布局与主题原子撤销测试，证据等级为 `spec_and_unit_verified`。
- L0.4 七类消息的正反例已通过 Rust 编译器与 Draft 2020-12 Schema 核验。低对比度校正、人体工学边界、指代帧方向和可信确认请求均通过离线测试，证据等级为 `spec_and_unit_verified`。

## L1：HyperSpace 场景内核解耦与单层复用上限实测

**阶段目标**：实现“内容更新频率”与“空间位姿频率”在 `xr-shell` 内的彻底解耦，并在现有运行时上用同热态 A/B/A 实测回答“仅减少一遍窗口重绘能省多少 GPU 时间”。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L1.1** | `xr-shell` (`lumen/l1-scene-core`) | 将 `xr-shell` 拆解为独立公共协议包 `xr-protocols`（开放 `shell_chrome` / `spatial_applet` / `surface_provider` / `cognitive_agent` 角色）、纯逻辑状态机 `hyperspace-wm`（含全局弹出频段槽位分配器）与合成微内核 `vultra-compositor`；剥离合成器内的 Cairo/Pango/librsvg 依赖，实现位姿更新与内容更新彻底解耦。 | 保持既有组件握手与 `focus_epoch` 语义不退化。 | 静止窗口连续拖拽 60 秒，客户端零 `configure` 风暴、零纹理重传；`vultra-compositor` 二进制不再链接 Cairo/Pango。 |
| **L1.2** | `xr-shell` (`lumen/l1-geometry`) | 统一平面（Quad）与柱面（Cylinder，覆盖 `1.72m` 三岛胶囊及曲面窗口）解析几何：双目射线求交、法线对齐准星与渲染变换共用同一数学函数；实现**主机物理鼠标/触控板跨空间窗口无缝漫游（Spatial Pointer）**、3DoF 球面防漂移锚定、窄 FOV（`<60°`）轨道轮转构型及无过冲临界阻尼球面插值器。 | 严禁引入弹性过冲（Overshoot）；保留扳机/抓握迟滞与双击稳定器全部回归测试。 | 解析求交与曲面像素往返误差 `< 0.5 px`，手柄射线与物理键鼠空间漫游切换无抢焦点冲突，单元测试全通。 |
| **L1.3** | `xr-shell` (`lumen/l1-ab-layer`) | 实现受控对比模式：针对单个无前景遮挡的大面积平面窗口，支持直接将复用窗口纹理作为单一运行时图层提交（不附带冗余全幅前景层），与常规双眼投影路径同二进制切换。 | 曲面窗口与互穿半透明组件自动走投影合成，不强行拆碎图层。 | `VK_LAYER_KHRONOS_validation` 0 错误 / 0 警告。 |
| **L1.4** | 实机对照评估 | 使用 `lumen-bench` 在目标头显执行热稳态 **A（全投影）→ B（单大窗图层直通）→ A（回退全投影）** 采样（静止转头、单窗抓握拖动两类负载）。 | 不跨热态比较，不把单次采样宣称为通用提速比。 | 产出双方进程（Shell 与合成器）各自 GPU ms/s、整机功率 W 与 P99 原始对照证据，归档为 `L3/L4` 推进依据。 |

**L1 进度（VR700）**

VR700 采用同一份 `xr-shell@dd0180f` ARM64 二进制切换投影与单 Quad，窗口服务为 `xr-wayland@bd0cfb4`。首次 A1 静止采样遇到短生命周期 FD 在读取 fdinfo 前关闭，缺少该窗口的探针报告。修正探针后完整重跑，以下六个采样窗口均正常结束。[实机命令与原始逐帧数据](prototypes/lumen-bench/baselines/vr700-convergence/README.md)

| 区段 | 实际图层帧 | 60 秒移窗 P50 / P95 / P99（ms） | 漏 VBlank | validation 错误 / 警告 |
| --- | ---: | ---: | ---: | ---: |
| A1 · 投影 | 7,125 | 7.484 / 8.985 / 9.756 | 1 | 21 / 0 |
| B · 单 Quad | 7,104 | 4.372 / 6.195 / 7.582 | 6 | 45 / 0 |
| A2 · 投影 | 7,122 | 7.475 / 9.079 / 10.009 | 1 | 21 / 0 |

在上述 60 秒移窗中，按实际 PID 与 DRM 客户归属核对，A1/B/A2 的 shell GPU 分别为 177.24 / 3.01 / 177.19 ms/s，vrcompositor 分别为 317.64 / 413.01 / 317.70 ms/s。输入功率分别为 2.206 / 2.206 / 2.207 W，电池净放电功率为 4.837 / 4.665 / 4.862 W。单 Quad 减轻了 shell 的绘制负担，运行时 GPU 耗时在这一组上升。

- **L1.1** 真机双端就绪时 Dock 与 System UI 分别发布 16、31 个节点，同时打开应用库与键盘后增至 46、81。两个状态均取得左右眼交换链图像，能看到中文字、图标和分开的弹出面板。文字锐度及佩戴观感待真人确认。Rust 光栅与无 Vulkan 的 WM、可选手部模型均已完成 ARM64 构建，shell 的 ELF NEEDED 为 libgcc_s、libm、libc。[场景与双眼读回摘要](prototypes/lumen-bench/baselines/vr700-convergence/scene-readiness.json)
- **L1.2** 平面与柱面世界坐标往返误差小于 0.5 px。测地线过渡、多窗原子撤销、双击与双手缩放，以及 44° 以下仅主窗仍可轮转的构型，通过既有主机及 QEMU 回归。主题撤销和宿主 XR 窗口获焦捕获、失焦释放物理键鼠仍待接入。[ARM64 来宾记录](prototypes/qemu/shell-arm64.log)
- **L1.3** 全程使用 Vulkan validation。B 只更新一次 Quad 纹理。每段关闭后两端 SHM 快照 FD 均为零，B 段 shell 总 FD 从 72 到 93。修复在失焦或关窗时释放 Quad 交换链后，QEMU 连续三轮均回基线；VR700 三轮对照中 shell 额外 FD 从 21 降至 15，余下均为 SteamVR 命名共享内存，三轮数量持平。窗口服务每轮回基线。[实机关闭后 FD 分类](prototypes/lumen-bench/baselines/vr700-convergence/quad-retire.json)最小 OpenXR 会话在应用尚未创建 shader、image 或 swapchain 时，在 `xrCreateSession` 内复现两种 shader module 错误各 10 条，调用栈经过 `vrclient.so`。独立程序再提交 32 帧，以 STOPPING → xrEndSession 正常退出。未创建应用 semaphore 的投影程序复现 21/0，包括销毁设备时报出的 VkSemaphore；单 Quad 复现 44/0，包括运行时图像布局与 BlankEyeBuffer 残留。完整复跑 B 另有一条名为 `Scene create Vulkan, 1` 的图像布局错误，记录的布局为 GENERAL，barrier 声明的旧布局为 SHADER_READ_ONLY_OPTIMAL，归属待确认。[投影归属](prototypes/lumen-bench/baselines/vr700-convergence/projection-ending.json) · [Quad 归属](prototypes/lumen-bench/baselines/vr700-convergence/quad-ending.json)[六窗摘要](prototypes/lumen-bench/baselines/vr700-convergence/repeat/single-window-bench.json)
- **L1.4** 每段有 15 秒静止窗口与 60 秒协议移窗，三段各执行 97 次真实移窗，内容提交始终为 1。采样覆盖每进程 DRM GPU 耗时、输入功率、电池净功率和运行中 GPU 温度。各运动窗 GPU 顶部温度中位数为 60.8、59.3、60.5 °C。实机候选投影→Quad→投影的完整六窗采集为 1 组。真实转头、控制器抓握以及等热稳态比较仍待完成；活动 VR700 profile 缺少 grip/aim 标定。L1 的正式 `device_ab_verified` 与 `wearer_accepted` 仍为 false。

---

## L2：窗口与视频通路全链路 DMA-BUF 零拷贝化

四棵 L2 工作树与磁盘构建缓存已持久化。宿主、QEMU ARM64 系统来宾与 VR700 实机证据分别记录。[统一离线构建入口](prototypes/README.md)

**阶段目标**：打通 Linux GPU 应用与硬件视频解码器到空间合成器的零拷贝导入链路，消灭高频滚动与视频播放时的 CPU `wl_shm` 内存搬运。*(注：若 openKylin 3.0 基础源中的 `mesa`、`libdrm`、`wayland-protocols`、`xwayland` 或 `gstreamer1.0-*` 存在版本滞后或缺陷，直接按 `AGENTS.md` 第 2.4 条选取干净上游独立打包进 `xros-apt` `lumen-upstream-override` 池，不在合成器内写劣化绕过代码。)*

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L2.1** | `xr-wayland` (`lumen/l2-dmabuf`) | 基于 Smithay 接入 `zwp_linux_dmabuf_v1`，查询目标 Vulkan 物理设备支持的 DRM fourcc 与 format modifier（优先打通 Adreno `DRM_FORMAT_MOD_QCOM_COMPRESSED` UBWC 无损块压缩），扩展窗口传输协议支持多 plane DMA-BUF FD 传递。 | 格式或 modifier 未经导入验证前不默认向客户端广播；保留 SHM 作为软件渲染兜底。 | 原生 Wayland GPU 客户端（如硬件加速终端/浏览器）成功协商 DMA-BUF 提交，无回退软件渲染。 |
| **L2.2** | `xr-wayland` + `xr-shell` (`lumen/l2-syncobj`) | 实装 `wp_linux_drm_syncobj_v1` 显式同步闭环：合成器通过 `VK_EXT_external_memory_dma_buf` 原位导入图像，等待客户端 acquire timeline 点到达后采样；GPU 采样结束后推进 release timeline 点，窗口服务据此安全归还 `wl_buffer`。 | 严禁在 GPU 尚未完成采样前提前释放应用 `wl_buffer`，严禁依赖未验证的隐式同步。 | 连续 10 分钟高频窗口重绘与开关窗压力测试：0 画面撕裂、0 Vulkan 同步警告、0 FD/DMA-BUF 泄漏。 |
| **L2.3** | `xr-wayland` + `xr-shell` (`lumen/l2-shm-damage`) | 优化遗留 `shm.v1` 与 Xwayland 路径：严格解析 `damage_rects` 执行局部 staging `vkCmdCopyBufferToImage`，且仅对包含脏区的窗口纹理重算受影响层级的 Mipmap。 | 无脏区帧不得触发任何 staging 分配或 GPU 拷贝命令。 | 静止 SHM/X11 应用窗口在转头或移动位姿时，CPU/GPU 像素上传字节数严格为 `0`。 |
| **L2.4** | `xr-cinema` + `xr-files` (`lumen/l2-app-dmabuf`) | 打通原生系统工具零拷贝通路：`xr-cinema` 实现 V4L2 硬解 NV12 `DMA-BUF` + `VkSamplerYcbcrConversion` 直采；`xr-files` 切换为 `wgpu` Vulkan 预乘透明 `DMA-BUF` 直出（淘汰 `wl_shm` CPU 回读），并将 SIMD 字形 Mipmap、批量射线求交与径向轮盘抽离为公共 `xr-app-sdk`，标准化 `xr-app-control.v1` 本地控制 socket。 | 保持私有音频同步、文件撤销栈与退出清理策略不变。 | 视频播放与 `xr-files` 空间交互期间实现 0 字节 CPU 像素回读拷贝，GPU 占用实质下降，退出无句柄残留。 |


**L2 生产通路与实机门禁**

| 任务 | 实现与实测 | 仍待验收 |
| --- | --- | --- |
| L2.1 · DMA-BUF | 合成器仅发布用实际 Vulkan 设备成功导入的 fourcc、modifier、memory-plane 数和 render node。IPC 以显式 plane 索引、pitch、offset 及 FD 索引表达共享或独立内存。Files 经 Mesa Vulkan WSI 在 Intel 导出 LINEAR，在 VR700 导出 QCOM_COMPRESSED AR24。 | 实际桌面窗口使用单 memory plane；多独立内存 FD 窗口仍需设备样本。 |
| L2.2 · 显式同步 | Vulkan 等待 acquire，采样后将完成 fence 关联到 DRM release 点；Smithay 等内核通知后归还 wl_buffer。Intel 实际 52 次提交、导入与释放，validation 0/0、两端 FD 恢复。VR700 私有 XDG 会话中 3 次导入和释放，0 SHM，关闭后 shell 73→73、窗口服务 12→12、DMA-BUF FD 均归零。 | VR700 开窗、缩放、关窗的短测仍有 21 条验证错误，0 警告。623.042 秒高频长测覆盖 16 次开窗、缩放、关窗，21,584 次 DMA-BUF 导入与归还逐一匹配，0 SHM、0 协议错误，每轮关窗均恢复 73/12 个 FD。左右眼各提交 56,715 帧；肉眼撕裂仍待确认。 |
| L2.3 · SHM | 生产协议按矩形行紧凑传输。ARM64 来宾实测首帧 307,200 字节、两块脏区共 64 字节，空 damage 无新快照或上传。已移除窗口的两条在途输入按原焦点归属取消，协议错误 0，验证 0/0。宿主另复现了确认晚于焦点切换的关窗顺序，窗口服务可继续工作。 | 真实转头与 X11 软件窗的局部上传仍待量测。 |
| L2.4 · Files 与 Cinema | Files 直接绘入预乘色 Vulkan Wayland 交换链图像。Cinema 以 v4l2h264dec 解码真实 SMPTE170M H.264，36 帧 NV12 硬解、85 帧提交，两 plane 共享 FD，零 CPU 像素字节。双眼各 8 × 8 像素的独立色卡实测为 RGBA (192,54,156,255) 与 (81,189,68,255)，全部落入按输入量化计算的范围，色卡用例 validation 0/0。另在完整 XR 会话中完成暂停、seek、恢复、状态查询与退出。[色卡读回](prototypes/lumen-bench/baselines/vr700-convergence/cinema-color.json) | Cinema 验证 39 错误、0 警告；两次播放后 Cinema 进程与 socket 均正常消失。第二次退出后 vrcompositor 和 Gamescope 各保留同一共享内存的一个额外 FD，DMA-BUF 数量持平（20/5）。严格零残留、音画同步和佩戴观感仍待验收。[FD 分类](prototypes/lumen-bench/baselines/vr700-convergence/cinema-fds.json) |

[VR700 十分钟逐轮统计](prototypes/lumen-bench/baselines/vr700-convergence/soak.json) · [逐次 DMA-BUF 导入](prototypes/lumen-bench/baselines/vr700-convergence/soak-imports.tsv.gz) · [目标发行版 GLX 缩放](prototypes/lumen-bench/baselines/vr700-convergence/x11-glx.json) · [宿主 Intel 零拷贝](prototypes/lumen-base-audit/intel-dmabuf.json) · [VR700 原生 Files](prototypes/lumen-bench/baselines/vr700-convergence/chain-session.json) · [ARM64 紧凑 SHM](prototypes/qemu/packed-shm-arm64.log) · [关窗回归](prototypes/lumen-base-audit/focus-ack.log) · [影院硬解](prototypes/lumen-bench/baselines/vr700-convergence/cinema-sdr.json)

**基础软件归属。** XR 窗口服务将两份公开补丁应用于验证过摘要的 Smithay 0.7.0 原始 crate，修复 plane 顺序、timeline 接口与 Xwayland 重复回收子进程。宿主 Xwayland 24.1.10 的 GLX/glamor 实际提交缺少 acquire/release 点，服务明确拒绝该提交，随后仍能接受原生窗口。VR700 发行版 Xwayland 24.1.12 的真实 GLX/Turnip 窗口先成功显示并归还 60 帧，第一次调整到 640 × 420 后提交缺少 acquire 点，窗口服务拒绝提交，Zink 报 surface lost，GLX 客户端收到 SIGSEGV。上游源码版本、SHA-256、重现条件与独立打包及 ABI 核验方案保存在 `xr-wayland/upstream/xwayland-explicit-sync.md`。Cinema 中的图像布局诊断也在同机无视频的单 Quad 场景复现，获名对象为 FragmentDensityMap 和 BlankEyeBuffer，Cinema 自身日志的同类图像无对象名。[X11 回归](prototypes/lumen-base-audit/xwayland-glamor.log) · [VUID 对照](prototypes/lumen-bench/baselines/vr700-convergence/cinema-vuid-comparison.json)

**L3 架构放行。** 已获授权启动原生 Monado，状态为 in_progress。投影与单 Quad 的 SteamVR 运行时基线分别为 21/0、44/0，生产 DMA-BUF 链的应用增量为 0/0；完整复跑 B 的 1 条额外布局错误继续追踪。原始诊断保留，L3 执行原生运行时完整 0/0 门禁。L1 等热稳态、实际运动负载及佩戴验收继续登记。L1/L2 的候选源码与试验均使用隔离工作树和会话，默认组件锁继续沿用原值。

---

## L3：扶正原生 `xr-monado` 骨架与桌面去 SteamVR 化

**阶段目标**：解封 `xr-monado` 的原生 OpenXR 服务端与硬件预测骨架，将日常空间桌面从闭源重型 `SteamVR vrcompositor` 迁移至自主可控的轻量原生运行时，同时通过 DRM Lease 保留 SteamVR 游戏兼容模式。

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`device_ab_verified`） |
| :--- | :--- | :--- | :--- | :--- |
| **L3.1** | `xr-monado` (`lumen/l3-native-xrt`) | 新增原生运行时构建与独立二进制包（启用 `XRT_FEATURE_OPENXR=ON`、`XRT_FEATURE_SERVICE=ON`、`XRT_MODULE_IPC=ON`、`XRT_MODULE_COMPOSITOR=ON` 及 `service-lib` 目标），与既有 `xr-monado-steamvr-driver` 分包并存。 | 安装包不自动篡改全局默认 OpenXR runtime JSON，由会话 profile 显式选择。 | ARM64 离线锁定编译打包通过；原生 OpenXR Loader 可枚举并连接该运行时。 |
| **L3.2** | `xr-monado` + `xr-head-tracking` (`lumen/l3-pose-predict`) | 闭环 A081 运动状态与单一预测链路：校准并接入实测 `tracker-to-eye` 刚体平移外参；核实陀螺仪角速度参考系与单位后，在 `a081_device.c::get_pose(at)` 对有效新鲜样本启用有界一阶前向预测（`m_predict_relation`）。 | 失效或陈旧样本严禁外推；严禁在追踪服务、设备驱动与上层应用之间重复积分预测。 | 真实快速转动与急停采样无过冲反跳、无时间倒退；样本年龄与预测残差日志完整可查。 |
| **L3.3** | `xr-session-manager` (`lumen/l3-session-handoff`) | 升级会话管理器支持双模式无损切换：默认桌面会话直接拉起原生 XRT + HyperSpace（不启动 `vrserver`、`vrcompositor`、`gamescope`）；用户启动传统 OpenVR/SteamVR 游戏时，安全排空并释放原生 DRM Master，交由 SteamVR 接管，游戏退出后自动恢复原生空间桌面。 | 严禁两个合成器同时争抢 DRM Master 或 SDSP/相机句柄；退出后 FastRPC/CDSP 引用须归零。 | 原生桌面 ↔ SteamVR 应用 ↔ 原生桌面连续往返 5 次，100% 干净恢复，无句柄或内存泄漏。 |
| **L3.4** | 实机去 SteamVR 基准核验 | 在目标头显同场景下用 `lumen-bench` 对比“0.x SteamVR 路径”与“L3 原生 Monado 路径”的 GPU 总执行时间与整机热稳态功耗。 | 独立原生 OpenXR 测试客户端（如 `hello_xr`）同步验证接入可用。 | 桌面态彻底消除 `vrcompositor` 的 `~303 ms/s` 进程开销，系统总 GPU ms/s 与整机瓦数显著下降。 |
| **L3.5** | `openkylin-xr-integration` + `xr-session-manager` (`lumen/l3-base-tailor`) | 改造 openKylin 3.0 空间系统基座：移除/屏蔽 `lightdm`、`ukui-greeter`、`kylin-wlcom`、`ukui-screensaver*`（2D 屏保与锁屏）、`ukui-panel`、全局 `/etc/xdg/autostart` 隐式自启及 `apt-daily`/`packagekit` 后台突发轮询；实现极简 PAM `logind` 空间直启会话登录器，保留 `libkysdk-*`、`qt5-ukui-platformtheme`、`ukui-icon-theme*`、`gvfs`、`xdg-desktop-portal` 与 `gschemas.compiled`，并在 `xr-settingsd` / `xr-panel-shell` 补齐 `org.freedesktop.ScreenSaver` 防超时兼容桩与空间 Polkit 鉴权代理。 | 严禁卸载麒麟/UKUI 共享运行库、图标字体或 GSettings Schema；锁屏改由头显近距检测与空间锁承载。 | 开机无需经过 2D 桌面直接进入空间会话（`logind` active seat、`user@$UID.service`、PipeWire 均正常）；GTK、Qt、`libkysdk` 原生应用（Peony）、WPS（X11 含放映防休眠）与浏览器在 `xr-wayland` 内图标完整、无双边框、0 阻塞超时、Polkit 空间弹窗授权通过。 |


**L3 当前进度**

| 任务 | 已取得证据 | 剩余门禁 |
| --- | --- | --- |
| L3.1 | Linux 原生 OpenXR 与 service-lib 已分包，使用系统 Turnip 的真实 VK_KHR_display。最小客户端进入 FOCUSED 并提交 32 帧双眼投影。最终版本实机五轮完整原生生命周期 validation 均为 0/0；UBWC Files 正常恢复。父会话退出后所属 DMA-BUF/SHM、FastRPC/CDSP 引用归零。 | 原生隔离运行门禁通过；光学目视与等吞吐性能分别归 L3.2/L3.4。 |
| L3.2 | 按实际显示模式将单次预测限制在两个周期，VR700 为 22.226 ms。头显预测通过主机及 ARM64 QEMU 的 46 项断言。连续接收器使用真实 SOCK_SEQPACKET 接收两手各 350 包，覆盖前台未轮询、订阅端主动停止和远端断连。原生双手柄读取 R3.2 的 SDK 数据与 grip/aim 标定，模型角度独立。 | 原生双手柄实机动作、逐台眼位外参与快速转头急停待验。30 秒采集入口已就绪。 |
| L3.3 | 最终版本五轮往返均恢复原生桌面及 DMA-BUF Files，五个 OpenVR 客户端各提交双眼 48 帧，原生关闭无 validation 诊断，每轮 shell/provider 都回到 11/19 FD。 | R3.2 Gamescope 第 1、2 轮正常退出，第 3、4、5 轮在退出时收到 SIGSEGV。五轮退出后 Steam 均无进程残留；R3.2 的 ELF 缺少此前在后端销毁前释放直显帧缓冲的修复。本轮无可用栈，退出门禁重新开放。[二进制比对](prototypes/l3-native/gamescope-exit-identity.json) |
| L3.4 | MIX 的 Adreno 图形网格在实际直显中启用最终附件与两眼中间附件 UBWC。完整投影加 Quad 的 GPU P99 为 7.001 ms，实机双端 Vulkan 校验 0/0。 | 正式等热功耗门禁开放，默认分辨率活跃 Files 的应用帧率仍低于 90 Hz。VR700 目前保留已有的 compute 基线。L4 Phase 1 已获授权启动。 |
| L3.5 | ARM64 全系统 QEMU 的真实 seat0、PAM 与 polkitd 通过请求绑定及取消负例。VR700 上 Pluma 与 Firefox 通过 SHM 映射和关闭，X11 计算器经 Xwayland 提交 3 次 DMA-BUF、0 次 SHM。 | 上游 Qt 修正后，默认计算器完成 3 次 SHM 提交和归还，Peony 完成 26 次并依次关闭提示框、主窗，均无协议错误。退出盘点中五种应用的窗口消失后，shell 与 provider 均有回到各自基线的记录。Firefox 两次返回状态 11，独立进程跟踪在主程序退出前捕获到空地址 SIGSEGV。浏览器干净退出、硬件加速及空间可信授权待验。 |

在 R3.2 上，1,200 帧最小双眼客户端的冷启动实测为 89.81 Hz（双图像）和 89.88 Hz（三图像）。双图像实际锁存 P50/P95/P99 为 11.119/11.283/11.343 ms。修复前有 4.48 秒暖机空闲被计入帧周期，修复后通告 11.113 ms。

相同每眼 1552×1628、同一 320×240 窗口、每段 97 次移窗的 SteamVR / 原生 / SteamVR 实测为 487.51 / 763.20 / 489.33 GPU ms/s，净放电为 2.815 / 3.055 / 3.141 W。原生段 5,226 个 present ID 全部完成，锁存了 5,046 个不同应用帧。两侧 SteamVR 记录 5,396 / 5,405 帧；对应 60 秒 GPU 温度曲线和逐帧时间戳均已归档。原生段的资源消耗与有效吞吐未通过 L3.4。[完整 A/B/A](prototypes/l3-native/same-size-aba.json) · [冷启动时间戳](prototypes/l3-native/per-frame/epoch-2-timing.json) · [双槽五轮归还](prototypes/l3-native/feedback-handoffs.json)

生产直显 FIFO 默认选择三图像后，匹配分辨率移窗的应用/合成为 89.93/89.96 Hz，锁存 P50/P95/P99 为 11.131/11.243/11.970 ms；5,398 个 present ID 全部完成，实际锁存 5,373 个新应用帧。同一段 GPU 结果为 SteamVR 489.16、原生 789.08、SteamVR 489.03 ms/s。默认分辨率的活跃 Files 为 38.72 个应用帧/s、89.87 次合成提交/s，实际 GPU 计数为运行时 619.76、shell 340.87、Files 13.65 ms/s。五次会话往返全部完成。该版本的 KHR 完成区间与独立 vblank 对应时，匹配移窗的候选显示边沿晚于原调度目标约 22.13 ms。[三图像 A/B/A](prototypes/l3-native/direct-same-size-aba.json) · [Files 的 GPU 与资源曲线](prototypes/l3-native/per-frame/direct-full-ubwc-resources.json) · [shell 栅栏实测](prototypes/l3-native/direct-full-ubwc-shell.json) · [五轮释放](prototypes/l3-native/direct-handoffs.json)

加入 present ID 与独立 vblank 实测反馈后，按三段相同的 90 秒预热、30 秒静置和 60 秒正式窗重测，每段 100 次移窗、0 次客户内容提交。原生合成 89.98 Hz，应用 88.90 Hz；锁存间隔 P50/P95/P99 为 11.154/11.293/11.369 ms，5,399 个 present ID 全部完成。SteamVR / 原生 / SteamVR 分别用 488.07 / 785.85 / 488.35 GPU ms/s，净放电 2.920 / 3.228 / 3.826 W。正式窗 GPU 时钟均为 587 MHz，上部温度范围分别为 56.2–58.1、59.3–61.6、57.0–58.5 °C。三段热态有差异，原生 GPU 开销超过两个基线，L3.4 继续开发。[分段温度、功率与日志摘要](prototypes/l3-native/phase-thermal-aba.json) · [原生逐帧统计](prototypes/l3-native/per-frame/therm-b-motion-timing.json)

再将目标提前一个 FIFO 显示边沿后，结合 FIFO 顺序可唯一定位 5,173 个提交，其中 4,723 个跨一个边沿、450 个跨两个边沿。整体提交至候选 CRTC 的 P50/P95/P99 为 7.574/18.566/19.119 ms，合成降至 86.24 Hz，应用降至 85.76 Hz；锁存 P99 升至 21.93 ms。该方案未通过 90 Hz 验收。一次独立 Turnip 离屏试验合并了红、绿通道校准纹理，两眼输出逐像素一致，GPU 中位数由 6.748 变为 6.752 ms，生产着色器保留原实现。[FIFO 顺序和逐帧结果](prototypes/l3-native/fifo-ordered-presentation.json) · [畸变纹理逐眼读回与 GPU 时间戳](prototypes/l3-native/distortion-packed-lut.json)

最后按过去一秒已完成帧的 GPU 预算提前唤醒，在相同预热、静置和移窗操作下完成了 5,348 个 present ID。合成 89.13 Hz、应用 88.78 Hz，52 个调度间隔为双周期。按顺序关联的 5,346 帧中有 112 帧跨两个显示边沿、1 帧跨三个。锁存 P50/P95/P99 为 11.116/11.220/13.063 ms。该分支保留用于复测，正式分支沿用上表已测的相位反馈调度。[独立峰值预算逐帧统计](prototypes/l3-native/per-frame/pk-motion-timing.json)

最终原生发行二进制在 VR700 上完成已知像素最小客户端的 1,200 次双眼提交，应用 89.95 Hz；同一套运行时搭配最新仲裁器又完成五次往返和 30.070 秒窗口验证。该窗口有 2,438 次 `xrEndFrame` 完成，最后一轮原生接收端左右手各收到 1,718 包。佩戴者尚未操作，四组 grip/aim 位姿有效帧数均为零。[最小客户端与逐帧时刻](prototypes/l3-native/release-min-client.json) · [逐轮退出、FD 与输入](prototypes/l3-native/release-handoffs.json)

共享 Vulkan 提交助手保留十秒等待期限。超时后记录错误并持有命令缓冲及其引用，等 GPU 完成或设备丢失后再清理。真实 timeline 阻塞队列的回归在主机和 QEMU ARM64 均通过。两套离线测试各执行 26 个程序、55 个用例、4,285 个断言。[生命周期回归](prototypes/l3-native/immediate-submit-retirement.json)

图形网格路径已通过主机 llvmpipe 的裁剪双眼投影、投影叠加 Quad、空图层各 400 帧。双端 Vulkan validation 为 0 错误、0 警告。单投影直接画入 sRGB 目标；多层先分别合成两眼，再由一次网格 pass 同时输出双眼。[逐眼颜色计数与分阶段时间戳](prototypes/l3-native/graphics-host-layers.json)

两款头显从各自的 RGB 光学多项式生成每眼 164×164 格、边缘加密的网格。匹配尺寸下左右眼全屏最大坐标误差均为 VR700 0.288 源像素、MIX 0.288 源像素；在 2564×2688 下分别为 0.475、0.483 源像素。Intel GPU 离屏运行 24 组 production shader，校验 0/0，图形路径在打包子矩形中采到邻眼颜色的像素数为零。[逐眼逐色误差与边界](prototypes/l3-native/graphics-optics.json) · [中心采样密度](prototypes/l3-native/optical-sampling-density.json)

MIX 在 1920×3664 内屏运行最终 ARM64 候选。单投影网格 pass 的中位耗时为 2.844 ms；投影加 Quad 时，每眼合成 pass 的中位数为 3.097 ms，最后双眼网格 pass 为 4.718 ms。主机上的独立 Shell 和 Wayland 回归亦达到双端 validation 0/0，关窗后服务、Shell、窗口服务均恢复初始 FD 数。[MIX 原始分帧](prototypes/l3-native/mix-graphics-layer-sequence.json) · [Shell 生命周期](prototypes/l3-native/graphics-shell-host.json)

MIX 每眼 1532×1604、587 MHz、原生 90 Hz 模式下，60 秒移动同一窗口 100 次，客户内容新增提交为零。5,399 个 present ID 全部完成，锁存 5,398 个不同应用帧，锁存间隔 P50/P95/P99 为 11.119/11.197/11.257 ms。单投影整帧 GPU 中位数 1.769 ms；服务与 Shell 分别使用 159.89、215.22 GPU ms/s，双端 Vulkan 校验 0/0。MIX 原系统 SteamVR 扫描模式为 72 Hz，跨刷新率的两段数据独立归档。[逐帧锁存与提交](prototypes/l3-native/per-frame/mix-mb-motion-timing.json) · [运行时资源](prototypes/l3-native/per-frame/mix-mb-motion-resources.json) · [校验层与退出盘点](prototypes/l3-native/mix-graphics-validation.json)

MIX 改用同一块面板的 72 Hz 模式，按同一配方连续实测 SteamVR → 原生 → SteamVR，总 GPU 为 435.249 → 297.687 → 436.582 ms/s。原生较两侧均值降低 31.71%，其中 Shell 为 169.74、Monado 为 127.94 ms/s。三段各移窗 100 次，客户 SHM 新增提交均为零。原生 4,319 个 present ID 全部完成，锁存 4,316 个不同应用帧。电池净放电为 0.277 → 0.025 → 0.260 W。原生与两次 Steam 的 GPU 温区无交集，整机输入功率缺测，L3.4 的等热与整机能耗门禁继续开放。[完整对照与分段原始数据](prototypes/l3-native/mix-graphics-motion-aba.json)

MIX 的 Turnip 跟踪记录了 1,206 次最终面板绘制，全部启用 UBWC，全部由驱动选择 sysmem。806 次中间眼缓冲绘制均在 sysmem，未启用 UBWC。在默认每眼 2564×2688 的 62 秒活跃 Files 窗口中，2,424 次 UBWC DMA-BUF 内容提交、零次 SHM 提交，5,579 个 present ID 完成。合成为 89.98 Hz，实际锁存的不同 Shell 帧为 55.34 Hz。同机旧 compute 的相同 Files 场景为 40.92 Hz，合成整帧 GPU 中位数从 6.883 降到 2.697 ms。默认缩放保持 140%。[驱动逐附件跟踪](prototypes/l3-native/mix-turnip-renderpasses.json) · [Files 与分帧资源](prototypes/l3-native/mix-default-files.json)

同一 MIX、每眼 1532×1604、90 Hz、100 次移窗，旧 compute 与新 mesh 的合成整帧 GPU 中位数为 6.752 与 1.769 ms，锁存的不同 Shell 帧分别为 86.55 与 89.97 Hz。两段各完成 5,399 个 present ID。独立三色图集在同一 Turnip 跟踪配置中测得，投影加 Quad 的整帧 GPU 中位数从 27.244 降至 10.989 ms，新路径仍有 106/403 帧超过 90 Hz 周期。VR700 的旧 compute 数据与 MIX 的这些结果分案归档。[旧 compute 逐帧](prototypes/l3-native/per-frame/mix-cm-motion-timing.json) · [单层与多层分解](prototypes/l3-native/mix-graphics-compute-layers.json)

图形模式的每眼中间图像现只申请 sRGB 颜色附件、采样和窗口预览确实需要的 transfer-source 用途。最终分支 `f799514e` 在 MIX 的 800 次中间绘制和 1,204 次面板绘制均启用 UBWC，Turnip 继续选择 sysmem。投影加 Quad 的整帧 GPU P50/P95/P99 从 10.989/11.256/11.329 降到 6.825/6.938/7.001 ms。400 个系统帧全部在 90 Hz 的 GPU 预算内，400 次应用提交中实际锁存了 399 个不同帧，双端校验 0/0。单投影 P99 为 2.899 ms。[同一图集逐帧对照](prototypes/l3-native/mix-graphics-scratch.json) · [候选产物与主机逐眼核验](prototypes/l3-native/scratch-host.json)

最后按正式发布 ELF 再做 MIX 72 Hz、每眼 1532×1604、587 MHz 的三段独立复测。SteamVR / 正式原生 / SteamVR 的 GPU 为 435.687 / 295.983 / 436.526 ms/s，原生较两侧均值低 32.13%。各段均移动窗口 100 次、零次 SHM 重绘。原生 4,320 个 present ID 全部完成，不同应用帧 4,319 个，锁存间隔 P50/P95/P99 为 13.894/13.977/14.056 ms。电池净放电为 0.255/0.025/0.248 W。各段 GPU 顶部温度分别为 53.5–55.4、49.2–50.8 和 53.9–55.0 °C，外部输入瓦数缺测。[正式版 A/B/A 与分段原始包](prototypes/l3-native/mix-final-motion-aba.json)

正式版在默认每眼 2564×2688 的 Files 场景中运行 62 秒。1600×900 窗口新增 2,426 次压缩 DMA-BUF 提交，同窗 SHM 提交与协议错误均为零。合成 89.98 Hz，实际锁存 3,706 个不同 Shell 帧，达到 59.77 Hz。同机旧 compute 为 40.92 Hz。关窗后 Shell 与窗口服务持有的窗口 DMA-BUF 和 SHM 快照均为零。[正式 Files 资源与分帧数据](prototypes/l3-native/mix-final-files.json)

MIX 对修复版 Gamescope 单元隔离提供 pixman 0.46.4 后，实测首轮完成左右眼各 48 帧、48 个有效头姿。SteamVR 合成器在一次 GPU fence 报错后意外断开，vrserver 发出 Quit，约 5.006 秒后向场景和 Gamescope 发出 SIGKILL。PID 1 确认 Gamescope 由信号终止，原生桌面自动恢复。该修复版的 MIX 五轮门禁为 0/5。合成器退出码与 fence 报错的因果关系仍未知。Gamescope 输出记录 9 错误/4 警告，SteamVR 服务输出记录 40/10。VR700 R3.2 的 SIGSEGV 保持独立待验。[逐进程退出与校验回执](prototypes/l3-native/mix-gamescope-handoff.json)

正式版另在 90 Hz 模式移动窗口 100 次，应用 89.95 Hz、合成 89.98 Hz。5,399 个 present ID 全部完成，5,397 个不同应用帧，锁存间隔 P50/P95/P99 为 11.123/11.212/11.270 ms。所有试验结束后，MIX 已恢复原桌面、跟踪、手柄 socket、Gamescope、pixman 及 GPU 策略，候选进程、单元、drop-in 和暂存目录均已清理。[90 Hz 逐帧](prototypes/l3-native/per-frame/mix-s9-motion-timing.json) · [MIX 交还回执](prototypes/l3-native/mix-final-hardware-return.json) · [原始包索引](prototypes/l3-native/mix-raw-archive-digests.json)

[原生复现入口](prototypes/l3-native/README.md) · [最终源与产物](prototypes/l3-native/artifacts.json) · [五轮交接及退出盘点](prototypes/l3-native/five-handoffs.json) · [逐帧记录](prototypes/l3-native/per-frame/index.json) · [最终 60 秒](prototypes/l3-native/final-motion.json) · [调度根因](prototypes/l3-native/cadence-diagnosis.json) · [完整性能样本](prototypes/l3-native/native-performance.json) · [姿态来源](prototypes/l3-native/pose-source.json) · [原生实际样本](prototypes/l3-native/pose-sample.json) · [Xwayland 完整闭环](prototypes/l3-native/xwayland-glx.json) · [直启草案](prototypes/l3-native/appliance-draft.json)

---

## L4：`Vultra-Direct` 单遍畸变光线投射直显引擎与真空间多任务

L4.1、L4.2 与 L4.3 进行中。L3 的佩戴、快转、旧 Gamescope 退场与等热功耗继续独立登记。

当前三色候选在 164×164 网格上分别读回两眼的红、绿、蓝平面与柱面交点，对照 WM 几何的最大误差为 0.0168 个源像素。真实 Wayland SHM 共面双窗中央透明孔内，左右眼分别有 6,808 和 6,779 个像素保持底窗纯蓝。两个独立断网构建的 ARM64 软件包逐字节一致。静止部件合并后的版本在宿主与 ARM64 全系统各通过 42 项工作区测试。[逐通道几何](prototypes/l4-direct/rgb-geometry.json) · [采样控制流](prototypes/l4-direct/rgb-optical-spirv.json) · [构建与双窗读回](prototypes/l4-direct/rgb-build-readback.json)

MIX 的 14 种颜色与叠窗场景各执行生产和计数读回，28 次验证均为 0/0，17,657,762 个参考通道像素的来源顺序全部相符，最大颜色误差为 1 个 sRGB 码值。中心绿色 MTF50 从原双遍左/右眼 0.2197 / 0.2178 提高到 0.3242 / 0.3255 周期/面板像素。图卡左侧的 1 px 绿色线对对比度从 0.6254 / 0.6174 提高到 0.8135 / 0.7284，右侧从 0.6322 / 0.6199 提高到 0.7284 / 0.8135。原始校正网格的光线在同一面板像素可分别命中两个独立窗口和天空。[MIX 三色叠窗和原图](prototypes/l4-direct/rgb-alpha-readback.md)

实机 KMS 的三色读回版本 `761e786` 从九个独立 Wayland 窗口导入 UBWC 图像，半透明红色覆盖蓝色时双眼均读回 RGB (188, 0, 187)，八个叠色用例的最大偏差为 0.551 个 sRGB 码值。Turnip 在分区版 `b9e3f4b` 的 686 个有绘制帧中，每帧均只有一个 1920×3664 UBWC 图形 Pass。另一次同一 ELF 的 115 个图像创建事件中，中间颜色附件数为零。五次开启和关闭 Files 共归还 385/385 个缓冲，退出后直显进程及其持有的 DMA-BUF、FastRPC、CDSP 引用归零。[实机叠色与双眼原图](prototypes/l4-direct/mix-rgbp2-alpha.json) · [逐帧 RenderPass 与图像清单](prototypes/l4-direct/mix-opt-live-trace.json) · [五次退场](prototypes/l4-direct/mix-optc-close.json)

#### 三色直采的实机性能

相同运动配方包含 90 s 预热、30 s 静止与 60 s 的 100 次移窗。独立桌面帧表示不同的合成结果，CRTC 表示物理扫描。SteamVR 的 P99 来自 OpenVR 整机帧间隔，其余 P99 来自相邻锁存。净放电值是在 USB 连接期间随工作负载采集的电池端功率。

| MIX，GPU 587 MHz | GPU ms/s | 独立桌面帧 Hz | CRTC Hz | 间隔 P99 ms | 电池净放电 W |
|---|---:|---:|---:|---:|---:|
| SteamVR 移窗 A1 / A2，历史 72 Hz | 435.69 / 436.53 | 未提供 | 72.00 / 72.00 | 14.05 / 14.05 | 0.255 / 0.248 |
| L3.4 移窗 A1 / A2，历史 90 Hz | 372.51 / 372.65 | 89.82 / 89.77 | 89.98 / 89.98 | 11.35 / 11.39 | 0.193 / 0.134 |
| L3.4 移窗 A1 / A2，本轮 | 338.12 / 349.15 | 69.37 / 74.32 | 89.98 / 89.98 | 13.22 / 13.00 | 0.139 / 0.255 |
| L4 三色单遍移窗，A/B/A 的 B | 297.37 | 89.99 | 89.99 | 11.43 | 0.021 |
| L4 三色单遍移窗，全眼版本复测 | 298.14 | 89.99 | 89.99 | 12.63 | 0.038 |
| L4 三色单遍移窗，分区版本复测 | 297.97 | 89.99 | 89.99 | 12.69 | 0.030 |
| L3.4 活跃 Files，双遍 | 748.67 | 59.77 | 90.00 | 11.53 | 0.183 |
| L4 活跃 Files 与天象，全眼单窗着色 | 987.78 | 83.30 | 89.99 | 21.22 | 0.070 |
| L4 活跃 Files 与天象，单窗和天空分区 | 620.95 | 88.68 | 89.99 | 12.06 | 0.047 |

本轮 A/B/A 的 B 段较两段 L3 的 GPU 均值减少 13.46%。三段的独立帧率与温区均有差异，外部输入功率未测。62 s 的活跃 Files 负载覆盖 2,426 次客户端主动更新和 600 ms 主题切换。分区版在 5,481 帧中每眼有一半区域只运行天空着色器，GPU 中位数 6.584 ms。开头 6 帧的全景淡出仍使用通用着色器，GPU 中位数 138.82 ms。静止窗的独立主题切换区间连续 138 帧，客户端提交、窗口与天空上传字节和拷贝数的增量均为零。

同一分区版还在另一实际视角复测了完整 Files 负载。两眼的窗口保守包围区均覆盖整个视口，得到 83.57 Hz、985.75 GPU ms/s、latch P99 20.968 ms 和净放电 0.041 W。该次使用独立 FIFO 调度候选，全部 5,173 帧的额外等待均为零。不同视角的窗口覆盖率影响 GPU 开销。[全视口覆盖复测](prototypes/l4-direct/mix-fifof-ubwc.json)

正式分区版在可见窗口的 100 次移动中完成 5,400/5,400 次呈现，真实 latch P99 为 12.690 ms，11.5 ms 门槛仍开放。实测抖动集中在显示图像获取。独立调度候选只在已确认双周期 FIFO 且剩余绘制预算足够时延后取姿。候选的长测移窗阶段仍有已跟踪的朝向，位置的 tracked 位为零。5,399 帧的可见表面和绘制数均为零，清屏原因未能由这组姿态标志确定，该段排除于移窗对比。继续使用原直显库。交还时原 XR 场景 ready，十个视频节点仅由原追踪进程持有，姿态套接字和首个头姿包均已确认。L4.3 和 L4.5 可开始隔离开发，正式设备 A/B 门禁和佩戴验收仍开放。[逐帧图像就绪诊断](prototypes/l4-direct/fifo-ready-diagnosis.json) · [候选 F 后接 M 的原始实测](prototypes/l4-direct/mix-final-fifo-fm.json) · [全景慢帧的定界](prototypes/l4-direct/panorama-fade.md)

[同轮 A/B/A 与已匹配呈现](prototypes/l4-direct/mix-rgb-motion-aba.json) · [全眼移窗复测](prototypes/l4-direct/mix-glsm-motion.json) · [单窗与天穹分区的实机逐帧结果](prototypes/l4-direct/mix-optf-ubwc.json) · [复验命令与历代基线](prototypes/l4-direct/board-verification.md)

以下共同绿色 UV 版本的数据保留为历史对照。三色独立求交候选单独验收。

MIX 的直显进程在实际三图 FIFO 显示面板上通过 Khronos 0/0。双窗、Dock、应用库和键盘共 147 面时，每个稳态帧只写一次 1920×3664 sRGB UBWC 图形附件。API 审计看到了 163 次应用图像创建，未畸变眼图创建与渲染各为 0。来源和真实控制实验见[直显验收](prototypes/l4-direct/README.md)。

同机同频黑底移窗 A/B/A 的 GPU 为 372.507 / 134.467 / 372.652 ms/s，B 较两个 A 的均值低 63.91%。合流版曾复现 GPU 收益但 latch P99 为 12.642 ms。将图像准备与提交前真实取姿分开后，M8 在 60 s 内完成 100 次移窗、5,399/5,399 次呈现，客户端零重绘，达到 89.989 Hz、133.818 GPU ms/s、latch P99 11.395 ms。F4 中 1600×900 UBWC Files 主动更新 2,426 次，5,579/5,579 次呈现完成，达到 89.981 Hz、400.808 GPU ms/s、latch P99 11.449 ms。两个正式负载的渲染主线程分别占用单核的 21.69% 和 26.24%。F4 的独立天象过渡区间包含 246 个连续帧，客户重绘、窗口及天空上传、拷贝均为零。整段温区与外部输入功率不足以核定严格等温整机能效。[移窗](prototypes/l4-direct/mix-m8-motion.json) · [活动 Files](prototypes/l4-direct/mix-f4-ubwc.json) · [原始同轮 A/B/A](prototypes/l4-direct/mix-motion-aba.json)

在 1,800 s 连续运行中，静态 Files 窗口叠加 4096×2048 全景，全部 155,546 次带跟踪姿态的呈现均完成，内核 CRTC 计数连续，验证 0/0。桌面独立提交为 86.415 Hz，物理扫描为 89.988 Hz。147 表面的双窗、Dock 与双弹窗在最终组合上达到 24.70 Hz。371 个重载帧的 GPU 中位耗时 40.408 ms，全部在资源就绪时立即取姿，附加等待为 0。两项重负载仍超出全帧预算。[长跑逐帧数据](prototypes/l4-direct/mix-endurance.json) · [同温多窗对照](prototypes/l4-direct/mix-multiscene-comparison.json)

最新 xr-shell 修复了共面静态窗口透明处漏绘底窗的问题，图形管线初始化完成后才开放组件握手。生产入口的五轮 Files 测试完成 385 次导入与释放，退出后候选进程、socket、DMA-BUF、FastRPC 与 CDSP 持有均为 0，原系统服务、场景和首包头姿已确认。[最终组合关闭计数](prototypes/l4-direct/mix-k3c2-close.json) · [交还回执](prototypes/l4-direct/mix-final-handoff.json)

单遍读取中心 1 px 线对的左右眼对比度为 0.906 / 0.897，原双遍为 0.605 / 0.637。共同绿色 UV 的几何回读与 WM 拾取最大差 0.019 个源像素以内；红、蓝边缘色差另计。复杂弹窗场景、绝对发光时序和佩戴验收独立追踪。L4.3 与 L4.5 可以开始隔离开发，实景/立体来源与目标显示硬件仍各需独立验收。

### Phase 2 全景、界面合批与混合来源

MIX 的 587 MHz 对照中，全眼场景的全景淡出六个初始帧从最高 176.33 ms 降至 24.29 ms，窗口和天空上传增量均为零。Intel 逐眼读回在三组权重下最大差 0/1/1 码。全视口 AR24 Files 保留透明边距与半透明像素的关联色彩处理，实测 83.94 Hz、988.16 GPU ms/s。第二阶段的全景与全视口帧预算继续开放。[MIX 逐帧对照](prototypes/l4-direct/phase2/mix-graphics-ab.json) · [全景读回](prototypes/l4-direct/phase2/panorama-sampling.md)

同一复杂配方包含两个窗口、Dock、应用库和键盘。两组首次对照的可见表面从 141–147 个降至 27 个，GPU 单帧中位数从 233.12 ms 降至 71.06 ms，独立呈现从 4.29 Hz 增至 13.74 Hz。候选的 165 个关联帧均为一个 1920×3664 UBWC Graphics Pass，Vulkan 校验 0/0。各向异性 4×、8×、16× 的九次 MIX UBWC 读回逐字节一致，绿色 MTF50 中心为左 0.32422、右 0.32549 周期/面板像素，保留 16×。[按档计时和逐眼 MTF](prototypes/l4-direct/phase2/mix-anisotropy.json)

窗口控制条图集候选降至 12 或 20 个表面，GPU 中位耗时落在 89.56–133.87 ms。撤回图集后，保留岛与弹窗合批及双纹理专用路径。最终分支的 27 面复杂桌面复验为 13.31 Hz、单帧 GPU 中位数 70.01 ms、999.40 DRM GPU ms/s。Turnip 跟踪的 160/160 帧每帧一个 1920×3664 UBWC Pass，Vulkan 校验 0/0。独立 60 s 可见移窗的 100 次操作完成了 5,400/5,400 次呈现，89.98 Hz，latch P99 11.429 ms，客户端没有新增 DMA-BUF 或 SHM 重绘。首轮窗口不在视域的样本单列记录。[追加场景数据](prototypes/l4-direct/phase2/mix-graphics-followups.json)

L4.3 已接入受保护 QSP1 双目读取、采集时刻姿态和 150 ms 熄灭边界，以及原生 OpenXR 双眼投影与可选深度来源。采用同一 NVMe Cargo 槽构建，两组宿主测试各通过 43 项，立体与相机分支的 ARM64 共享只读 QEMU 来宾通过 43 项。实景标定、目标帧率、双源共同渲染与资源交还以专门的实机记录认定。[构建与 QEMU](prototypes/l4-direct/phase2/offline-verification.json) · [输入与所有权](prototypes/l4-direct/scene-inputs.md)

MIX 首轮 OpenXR 独立客户端的 2,419 个投影帧已全部关联实际呈现，其中 585 帧同时绘制可见桌面几何。纯投影与混排的 GPU 单帧中位耗时分别为 122.94 和 186.56 ms。客户端的首轮采集在 330 s 时保留了 1,163 个帧时序，正常与强杀退场需要独立复验。验证层未报错误或警告，原会话场景、跟踪套接字和首个头姿包均恢复。[原生客户端首轮逐帧数据](prototypes/l4-direct/phase2/mix-native-first-run.json)

增加外部 GPU 同步准入后，MIX 的实际立体应用与活动 Files 完成 245 个同场呈现帧，混排 GPU 中位耗时 226.71 ms。随后内核记录 Adreno ring 0 fault 和 hangcheck 恢复，直显返回 `VK_ERROR_DEVICE_LOST`；验证层记录两条设备丢失警告。原会话及头追已恢复。真实活跃窗口的长稳门禁开放，GPU fault 根因仍待定位。[并发故障、相对逐帧数据与交还](prototypes/l4-direct/phase2/mix-native-files-gpu-fault.json)

同一显式同步运行时的静态 Wayland 对照完成了 1,200 个应用帧并正常退出，独立重启后的立体客户端实际提交图层后做了 SIGKILL。两次退场前后的 shell 与 Wayland 服务 FD、DMA-BUF 计数逐项相同，随后 Wayland 窗口重开且收到图像。2,447 个实际呈现帧含立体投影，其中 684 个同时绘制桌面几何。自然退出时双端验证 0/0，强杀阶段无新增验证诊断，隔离会话最终无候选资源残留。活跃 Files 的故障继续独立追踪。[静态窗口、两种退场与重开](prototypes/l4-direct/phase2/mix-native-external-sync.json)

QSP1 首次实机读取确认了环槽预分配文件的全零头会随真实采集发布为合法 QSP1。消费端按大小和全零头识别这项生产者状态，其余畸形头继续传播错误。专用主组试验已证实同 UID 的普通桌面应用对相机目录的读取及遍历失败。[帧头与访问实测](prototypes/l4-direct/phase2/mix-qsp1-ring-startup.json)

修复后 72 Hz 物理模式下的纯透视完成 1,062/1,062 次实际呈现，稳定区间 68.48 Hz、latch P99 27.22 ms。与 Files 混排的五轮完成 60 次 DMA-BUF 提交和零 SHM，独立采样为 9.44–12.03 Hz、latch P99 112.65–124.97 ms。普通应用无法打开合成器内存或解析相机描述符。暂时独占两个眼的六个环槽约 420 ms 时有八帧关闭透视且继续绘制桌面，随后恢复，同时记录首次熔断相对封锁的实际延迟。五次关闭均已释放相机请求，盘点候选进程、socket、DMA-BUF 与 FastRPC/CDSP 退出引用为零，Vulkan 校验 0/0。72 Hz 时序与物理佩戴门禁保持开放。[双目、权限、超时与交还数据](prototypes/l4-direct/phase2/mix-qsp1-device.json)

单窗专用路径在同一 72 Hz 模式达 22.30–26.30 Hz。相机滤波固定在双线性单级图像的 LOD 0 后，72 Hz 模式的五轮混排达 48.78–52.06 Hz，latch P99 为 28.99–59.26 ms。90 Hz 物理模式的五轮为 50.08–54.09 Hz，latch P99 为 24.44–25.41 ms。90 Hz 模式下暂封快照约 420 ms，首个熄灭帧在封锁后 128.34 ms，26 帧期间保持桌面绘制，解锁后恢复实际双目。各轮真实 Files、验证层与退场状态分别计入原始对照。[同机各阶段结果](prototypes/l4-direct/phase2/mix-qsp1-device.json) · [双宿主 LOD 0 图卡](prototypes/l4-direct/phase2/raw/qsp1-lod0-host.json.gz)

MIX 的隔离服务与数据已清理，原会话场景和头追首包已复核。L4.5 可使用冻结的后端边界开始隔离开发。L5 的正式放行仍依赖 L4 的设备性能与长稳门禁。[交还和存储回执](prototypes/l4-direct/phase2/mix-final-handoff.json)

**阶段目标**：将桌面场景图与最终光学畸变合成合二为一，彻底消灭“未畸变双眼投影中间缓冲”的全屏离片读写与双重重采样模糊，实现 2D Wayland 窗口与 3D OpenXR 应用同场 72/90 Hz 单遍直出。

### Phase 3 单遍多次绘制、逐色混色与多形态后端

MIX Turnip 帧追踪确认直显保持一个 1920×3664 UBWC 单颜色附件 Pass。R、G、B 继续使用独立光学视线。可证明的窗口遮挡顺序由 CPU 组织，相交的几何仅在所在组内按通道判定深度。每个窗口只绑定自己的颜色源。Khronos 读回在 Intel 与 llvmpipe 均为 0/0，透明叠窗、解析玻璃、交叉平面和色散边界的逐眼最大误差为 1 个 sRGB 码值。MIX Turnip 使用 QCOM_COMPRESSED DMA-BUF 重放这四个场景，Vulkan 0/0，两眼最大误差也均为 1 码。MIX 固定图卡两眼中心绿色 MTF50 为 0.3242／0.3255 周期／面板像素，候选与 Phase 2 逐字节相等。[宿主光学读回](prototypes/l4-direct/phase3/host-optics.json) · [MIX 光学读回](prototypes/l4-direct/phase3/mix-optics.json)

同一 587 MHz 下，27 面复杂桌面从 Phase 2 的 13.74 Hz／71.06 ms 改进到 27.96 Hz／35.74 ms，335 帧全部确认呈现，Vulkan 0/0，Adreno ring fault 为 0。Phase 3 的早期实现出现过 GPU fault 与布局变化时的描述符生命周期错误。按完成围栏回收旧槽的描述符后，第三方 OpenXR 投影、深度、Alpha 与活跃 Files 已连续同场呈现 1,601 帧，观测活动窗口 62.02 秒。GPU P50 为 39.13 ms，合成 26.04 Hz。自然退出、SIGKILL、重开 Wayland 窗和隔离退场均验证，运行时和客户端 validation 为 0/0，候选进程、套接字、DMA-BUF、FastRPC、CDSP 残留为 0。平面窗口深度插值的后续短测在 12.06 秒内完成 349 次混合呈现，GPU P50 34.45 ms、合成 28.94 Hz，Vulkan 0/0。62 秒长稳证据属于前一版本。实时帧率门槛仍开放。[复杂桌面与逐帧记录](prototypes/l4-direct/phase3/mix-complex-desktop.json) · [第三方混排与退出记录](prototypes/l4-direct/phase3/mix-third-party-openxr.json)

587 MHz 的活跃全视口 Files 在 62.02 秒内确认 4,778 次呈现，2,426 次 DMA-BUF 更新与零 SHM，合成 77.07 Hz、GPU P50 12.62 ms、DRM 996.08 ms/s、latch P99 23.09 ms。同轮重建的 Phase 2 在同一 587 MHz 配方为 83.76 Hz、GPU P50 11.47 ms、DRM 988.17 ms/s、latch P99 21.57 ms。两轮 GPU 温度分别为 64.3–67.4°C 与 63.2–65.1°C，全视口吞吐回退。相同场景的全景淡出前 6 帧由 21.40–24.35 ms 降至 15.71–15.78 ms，窗口与天空上传增量为 0，Vulkan 0/0。10 ms 和 90 Hz 门槛继续开放。MIX 全景独立离屏 Pass 约 5.07–5.12 ms，0.05 与 0.5 混合权重的两眼最大差为 1 码，0.95 权重下两眼各 9 个像素达到 2 码，色差门槛继续开放。[全视口和全景实测](prototypes/l4-direct/phase3/mix-fullscreen-files.json) · [MIX 全景独立读回](prototypes/l4-direct/phase3/mix-optics.json)

QSP1 逐眼相机投影移到校准网格顶点。公开 TUM-VI 相机参数按 MIX ring 的 1728×1728 尺寸换算，与原片元实现比较的最大误差为 0.0752 相机像素。测量使用实际 MIX 光学网格，设备专有相机参数的逐眼误差继续单独验收。MIX 两档物理模式各完成五次开关，均为 Vulkan 0/0。72 Hz 模式的四段稳定区间为 71.07–71.61 Hz，latch P99 为 17.48–19.90 ms。90 Hz 模式达 80.07–81.84 Hz，latch P99 为 22.60–24.38 ms。两轮故意冻结时首次过期发生在封锁后 106.08／113.37 ms，首个拒绝呈现的双眼采集年龄分别为 153.31／148.62 ms 和 152.07／144.32 ms。活跃 Files 保持显示，解锁后相机恢复。关闭后快照更新停止，应用直接访问私有相机目录被拒，退出资源归零。[数值复算](prototypes/l4-direct/phase3/qsp-fixture-summary.json) · [MIX 双档位逐帧与权限证据](prototypes/l4-direct/phase3/mix-qsp1.json)

L4.5 的 WiVRn 输出在 Intel GPU 验证双目 SBS、Alpha、AR24 DMA-BUF 导出和显式围栏交接，Khronos 0/0，FD 增量为 0。AR DP 骨架通过 NON_DESKTOP 租约、90/120 Hz SBS 时序规划、纯黑增透和伴侣态等离线验证。宿主 Spatial Pointer 在 Xvfb/XTEST 验证获焦捕获、两空间窗口的输入归属及失焦释放，合流工作区离线 46 项通过，宿主集成单独复验通过，ARM64 锁定构建通过。实际 WiVRn 编码器与 Quest/PICO 串流、DP 眼镜扫描输出与 HID 仍开放。MIX 原 XR 与首个头姿包已在清除隔离运行目录和试验单元后复核。L5 保持计划状态。统一 NVMe 构建区收回至 7.14 GiB，根盘可用 542.63 GiB。本轮临时及调试目录已清理，冷盘零写入，12 个 0.x 仓库和默认组件锁核对通过。[MIX 交还回执](prototypes/l4-direct/phase3/mix-final-handoff.json) · [存储与隔离账目](prototypes/l4-direct/phase3/storage-and-isolation.json)

**Stage 3 Intel 零拷贝硬编门禁**。独立宿主回归将 320×240、单平面 Intel tiled AR24 DMA-BUF 通过显式围栏交给 VAAPI VPP，输出 NV12 后由 `vah264lpenc` 编码出 188 字节 H.264 Annex B。跟踪中未见 DMA-BUF CPU 映射，Vulkan 错误和警告均为 0，FD 增量为 0。正式 WiVRn 外部帧入口、服务端闭包、远端 Alpha 与 Quest 3 仍待验。[Quest 3 联调](prototypes/l4-wivrn/QUEST3-QUICKSTART.md)

**L4.5 连续编码与宿主配对预检**。Intel Vulkan 的双槽 tiled AR24 输入，经 VAAPI VPP 连续输出 H.264、H.265 各 64 帧（11,776 和 6,440 字节）。128 帧均解出双眼有效像素，两种编码的错误、警告及 FD 净增量均为 0，系统调用跟踪中的源 DMA-BUF 映射为 0 字节。上游 WiVRn 26.9 在私有用户总线上启动，OpenXR loader、runtime 和五个桌面程序通过预检。头显连接为 false。原生码流直入服务端、远端 Alpha 与佩戴验收仍开放。[快速联调入口](prototypes/l4-wivrn/QUEST3-QUICKSTART.md)

**L4.5 光学眼镜主机窗口实测**。openKylin XR 1.0 的 `xr-shell-ar` 使用眼镜当前模式、晶透背景和 USB HID 3DoF。XREAL Air 2 同像 240 帧、雷鸟 Air 3 同像 360 帧，两副各测双目 150 帧。四段均有有效朝向，双目分别有 146 和 145 帧左右眼同时绘制桌面，Khronos 验证层均为 0 错误、0 警告。两副双目输出均为 3840×1080、59.96 Hz。刷新率取自显示模式，不代表持续帧率。雷鸟恢复 119.93 Hz 同像。Air 2 切回同像时控制口超时，重新插拔后恢复 59.96 Hz。后续验证了 F12 水平回正和 Esc 退出，连续重启时又遇到控制口超时。已构建等待首个有效姿态、停流后读取回执的 amd64 包，连续启停待复测。独占 DRM 租约、光学校准和真人佩戴仍开放。WiVRn 任务保持暂停。

### Phase 4 单遍深度、柱面排序与投影混排

MIX 587 MHz 最终候选使用同一 1920×3664 UBWC 图形 Pass 和瞬态 D16 深度附件。27 面桌面从 125 次左右绘制降到双眼合计 82–93 次，GPU P50 从 35.74 ms 降到 25.12 ms，显示 38.40 Hz。OpenXR 深度与 Alpha 投影和活跃 Files 融合后，GPU P50 从短测的 34.45 ms 降到 14.95 ms，最终长测 62.02 秒确认 4,110 个混合帧。自然退出、强杀、重开 Wayland 窗均通过，双端正常退出 validation 为 0/0，未观察到 GPU fault 或候选进程持有的 DMA-BUF、FastRPC、CDSP 残留。[工作负载与逐帧数据](prototypes/l4-direct/phase4/mix-workloads.json) · [Turnip 分阶段计时](prototypes/l4-direct/phase4/mix-turnip-timestamps.json)

全景在 0.05、0.50、0.95、1.00 四个权重下逐眼最大差均为 1 码。四个窗口光学用例、带前后透明层的 D16 实心核也均在 1 码内，固定文字图卡逐字节相同。全视口 Files 为 73.08 Hz、GPU P50 13.02 ms，较 Phase 3 的 77.07 Hz、12.62 ms 回退，淡出前六帧 14.89–15.96 ms、纹理上传增量为零。AR24 内容的 Alpha 随纹素变化，当前只有来源能证明不透明的表面使用硬件 sRGB 实心核。OpenXR 投影采样器改为 LINEAR 后中心 MTF50 持平，边缘纹素取样结果有变化。[MIX 逐眼误差与 MTF](prototypes/l4-direct/phase4/mix-optics.json)

QSP1 两档各通过五次开关、过期熔断与恢复，关闭后快照停止，普通应用访问被拒。四段无故障注入的 72 Hz 区间为 70.88–71.50 Hz，latch P99 为 17.31–20.07 ms。90 Hz 区间为 77.20–83.91 Hz，P99 为 22.73–23.91 ms。五次 Files 正常关窗后 FD 均回到基线。直接对 Files 发送 SIGTERM 再以同一控制端点启动，第二个实例报告 ECONNREFUSED，已单独登记。上述实时预算仍开放，L5 保持计划状态。MIX 交还已复核原系统首包头姿。[Phase 4 复现和门禁](prototypes/l4-direct/phase4/README.md) · [设备交还](prototypes/l4-direct/phase4/mix-final-handoff.json)

#### 单颜色附件与同会话重启

MIX 587 MHz 的 611 个全视口 Files 追踪帧全部使用单颜色附件、零加载的单一 UBWC Pass。draw IB 与实际 draw 的差从 1.506 降至 0.002 ms，整帧 GPU P50 从 13.02 降至 12.72 ms。OpenXR 与 Files 的 61.93 秒混排确认 4,249 个混合帧，GPU P50 14.47 ms，仍超过 72 Hz 预算。四组窗口光学和四个全景权重的逐眼最大误差均为 1 码，文字图卡逐字节相同。Files 的 TERM 正常退出、同端点重启与 KILL 后回收陈旧 socket 均已在 MIX 验证。27 面桌面和 AR24 不透明区域证明转入 L4/L6 持续优化。[实机数据与逐帧记录](prototypes/l4-direct/phase4/closeout/README.md)

同 Pass 分区的最终版本在 QSP1 + Files 的 72 / 90 Hz 模式分别达到 71.20–71.76 / 85.30–88.29 Hz。72 Hz 的相邻新鲜帧 latch P99 为 16.79–21.62 ms。943/943 个追踪帧均为一个颜色 Pass，窗内和窗外合计 draw 中位数分别 9.537、0.874 ms，MIX 和宿主的合成测试图与全眼融合逐字节一致。最终 OpenXR 混排确认 4,287 个混合帧，GPU P50 14.35 ms。两项实时门禁继续开放，MIX 原 XR 已恢复并验证首包头姿。[最终分区实测](prototypes/l4-direct/phase4/closeout/partition-mix-workloads.json) · [设备交还](prototypes/l4-direct/phase4/closeout/mix-handoff.json)

| 任务 ID | 归属目录 / 仓库 (`lumen/*`) | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L4.1** | `xr-shell` + `xr-monado` (`lumen/l4-direct-kms`) | 基于 Monado `xrt_device` / `service-lib` 实现 `Vultra-Direct` KMS 直显引擎：直管头显双 DSI 面板原子提交（Atomic KMS），建立硬件 VBlank 锁相环与 `SCHED_FIFO` 合成线程；在距发光前 `2.5~3.0 ms` 直接从 800 Hz 姿态环执行 **Late Latching**，并按实测面板滚动扫描参数插值起止姿态。 | 未取得面板发光脉宽光电实测证据前，不盲写低余晖 DCS 寄存器。 | 连续运行 30 分钟无撕裂、无 KMS flip 超时；应用渲染帧率波动时，晚期锁存依然保持头动平滑补偿。 |
| **L4.2** | `xr-shell` (`lumen/l4-multidraw`) | 以 164×164 边缘加密网格插值逐眼 R/G/B 光学视线。各色对平面或柱面独立求交，使用各自 UV 和梯度直接采样原始窗口 `DMA-BUF`。同一 Pass 先绘制背景，随后按深度由远到近逐表面绘制，使用 Vulkan 双源混色逐通道累积预乘色。可能反转深度顺序的局部组逐色判定。使用 `AetherUniformBlock` 原位计算玻璃 SDF 圆角、单层细边与逐眼 Fresnel，背景支持等距柱状全景与程序化大气散射之间过渡。 | 严禁在玻璃 Shader 内跨后方窗口假采样天空盒；活跃表面数超出单遍阈值时按遮挡裁剪或将远景静止层归并降级。 | 彻底省去未畸变双眼投影中间缓冲的写出与读回；天象主题切换 `600ms` 过渡期间 0 次纹理重传；同字号终端文字边缘清晰度（MTF）显著优于双遍重采样基线。 |
| **L4.3** | `xr-shell` + `xr-monado` (`lumen/l4-passthrough-multitask`) | 在 `Vultra-Direct` 单遍管线中集成两类混合源：① 实景透视（直接消费 `QSP1` 双目新鲜帧做标定投影与出队时间旋转补偿，超时 `>150 ms` 熔断）；② 第三方原生 OpenXR 客户端（经 Monado `oxr/ipc` 提交的 3D 图层/空间体）与 Wayland 2D 窗口同空间混排。 | 关闭透视后立即停止相机快照读取；不开放普通应用直读原始相机流。 | 实景透视桌面态稳定跑满目标刷新率（72 Hz 下 P99 `< 13.89 ms`）；Godot / 原生 OpenXR 3D 程序可与 Linux 终端窗口同场共存交互并独立退出。 |
| **L4.4** | 一体机实机佩戴与防抖验收 | 在独立一体机（如 MIX / VR700）执行多窗口办公、快速转头停转、双手抓握搬运缩放与透视切换综合测试。 | 必须包含真人佩戴主观眩晕度、边缘色差与文字锐度核验记录。 | 佩戴无果冻摆动（Swim）与边缘拉扯，GPU 占用、整机功耗与帧间隔 P99 全面达到 1.0 目标门限。 |
| **L4.5** | `vultra-compositor` + `xr-monado` (`lumen/main`) | 打通多形态呈现与前沿硬件适配：<br>1. **`vultra-backend-wivrn`（独立主机 + WiVRn + Quest 3 / PICO）**：跳过面板反畸变，合成帧经 `DMA-BUF` 零拷贝直喂主机硬编器，接通远端 `ALPHA_BLEND` 彩色透视与主机物理键鼠协同（**首选实机验证设备：Meta Quest 3**）；<br>2. **`vultra-backend-ar-dp`（USB-C DP 光学 AR 眼镜与分体式算力盒 Puck）**：基于 `NON_DESKTOP` + DRM Lease 独占 `90/120 Hz` 输出，接入 USB HID IMU 与可选**电致变色镜片联动**，启用 `aether.jingtou`（晶透）与窄 FOV 轨道构型，支持摘镜转入低功耗无头 DSH 伴侣态；<br>3. **高阶光学与新旗舰预留（Steam Frame / 超薄双 4K Micro-OLED Pancake）**：预留硬件 `eye_gaze` 注视点单遍采样（Foveated Ray-Cast）、Micro-OLED 亚毫米防烧屏微移与 Pancake 边缘平场/反鬼影 Shader 通道。 | 伴侣模式严禁破坏宿主物理显示器现有会话；未实测标定的硬件特性保持能力门控关闭，不凭空伪造眼动或变色开关。 | 1. 主机连 Quest 3 WiVRn 零 CPU 拷贝、全彩透视与物理键鼠跨窗流畅；<br>2. DP 眼镜与分体连接即插即亮、摘镜平滑退入无头态；<br>3. 模拟/实测眼动注视点采样与 Micro-OLED 防烧屏轨道回归通过。 |

---

### MIX 双窗稳帧与读回

MIX 在 Adreno 650 上以每眼 1920 × 1832 分辨率完成了逐 draw 归因、独立 RGB 光学读回和隔离会话回退。原生单遍重绘两个并排 GTK 窗、桌面壳层和晶核时，GPU 中位数 / P95 为 19.32 / 19.76 ms。真机实心窗口覆盖裁剪保留了文字、圆角和透明洞。四种可见伴生体相对同一场景隐藏对照的 GPU 中位增量最高 0.36 ms，独立工作光环增加 0.23 ms。

隔离候选通过 `--atw` 启用分层呈现，保留完整分辨率的成熟场景，扫描阶段重新采样原焦点纹理。90 Hz 锁定候选的认知满载段观测到 269 次物理刷新和 258–259 次新呈现。真实 OpenXR 深度应用与两 GTK 窗混排段为 359 次物理刷新和 314 次新呈现。四次 600 ms 天象过渡的 GTK 重绘、面板与天空纹理上传增量均为 0。焦点直采区的 18 项 MTF50 与原生参照一致，0.5° 转动后的整视场最大误差为 128 码值。稳帧总验收保持开放，五张正式实机图集与真人佩戴观感待验。内核强杀后，认知 slice 人口归零，微件已回收。隔离候选已清理，0.x 桌面恢复，从其跟踪 socket 收到包龄 0.51 ms 的新鲜首包。[真机验收](prototypes/l5-cognitive/device-acceptance/steady-mix.json) · [逐帧、光学与归因](prototypes/l4-direct/steady/README.md)

**阶段评审与放行口径**：MIX 在 `--atw` 分层扫描下已达成空桌面 `1.70 ms` / 双窗 `3.01 ms` 扫描中位数、72 Hz 常态双窗零漏帧（`129/129`）、90 Hz 可读双窗零漏帧（`269/269`）、全部 4 种伴生体与工作光环 `<= 0.36 ms`（瓷釉小宠由 `+2.58 ms` 压至 `+0.32 ms`）以及焦点直采区 18/18 MTF50 零退化。因“非零转角全视场 ATW 历史图误差 `<= 1` 码值”属于视差遮挡边界的物理固有差异，不再以此阻塞 1.0 高清实机图集采集与实机镜像组装；**放行进入 L6 实机镜像组装、5 张高清实机图集与 `xr-debug-console` 1.0 工作台阶段**（同步持续收口认知满载极少数单队列重叠漏帧）。WiVRn / Quest 3 线按用户决策暂缓，待后续专项恢复。

## L5：`A2XRUI / AG-XRUI` 空间编译器、3D 伴生体与 DSH 智能体原生桌面闭环

**阶段目标**：在零拷贝保留场景底座之上，接入基于 `@deepseek-ai/dsh` 的认知控制面、`A2XRUI / AG-XRUI` 声明式空间组件体系与可热插拔 3D 伴生体（`xr-agent-avatar`），实现高审美、零帧率抖动、具备硬件级安全边界的智能空间操作系统。

L5 已开始接入 1.0 独立仓。第一阶段的 MIX 隔离试验覆盖了认知平面打满 150% CPU 配额和重复强杀，直显分别确认 865/865、147/147 帧。标定和原始相机目录均拒绝访问。七类 AG-XRUI 消息通过主机与 ARM64 QEMU 用户态回归。[L5 第一阶段证据](prototypes/l5-cognitive/phase1/README.md)

- **L5.2 第一阶段主机离线**。真实 WM socket 提供按变化投递的只读场景语义，频率上限 5 Hz。静止 450 ms 无新增语义包。40 ms 错峰事务通过已有窗口几何验证，撤销在一次 WM 更新中恢复布局与天象。被动 `OrbitCard` 和 `StatusChip` 的增量更新保持原几何，桥接连接断开后回收节点与栅格。独立 D-Bus 会话通过真实 XDG Portal 验证晴空切换星野时 `color-scheme` 由 2 变为 1，并发出 `SettingChanged`。完整控件目录、受保护面板身份、可信物理回执、单次视觉授权、认知服务隔离部署与头显验证待完成。
- **L5.3 第一阶段资产与 OpenXR 接入**。流霞和星野全景通过 SHA-256、接缝和极点检查，最大 U 接缝差为 1 个 sRGB 码值。星野按 72 Hz、180°/s 软件转头代理测得帧间亮度差 P99 为 2.14、最大 7.27 个码值。五项主题的正文与强调色最低 APCA `Lc` 为 78.33。资产已从锁定提交打包。伴生体的晶核、折纸晶鸟、瓷釉小宠及纯光影模式接入 OpenXR 双目绘制，真实 WM socket 测试覆盖状态切换和断连恢复。直显/WiVRn 伴生体、真实扫描输出、光学透视下的可读性及佩戴观感待验。[天象资产与验收方法](../xr-environments/README.md) [伴生体组件](../xr-agent-avatar/README.md)
- **Stage 0 流霞连续性修订**。重烘焙使用周期低频经度曝光和色度均衡，并平滑六向采样权重。以 6° 经度跨距计，`U=0.375` 内部面带最大 RGB 阶跃由 28 降到 14，最大 R−B 暖度阶跃由 30 降到 17。全周最大邻接 RGB 阶跃由 9 降到 3。新门禁覆盖全周、四条内部面边界及星野顶盖。星野顶盖邻接最大值为 1，五套主题最低 APCA `Lc=78.33`。[烘焙与验证](../xr-environments/README.md)
- **Stage 1 控件与快照**。5 类普通容器、10 种原生控件和 5 种锚定模式已接入。真实 SeqPacket 验证了受控交互事件、增量更新、到期释放输入捕获及断连回收。合成器内部 `xr-panel-shell` 为可见焦点 SHM 窗口签发一次性快照回执。协议回归覆盖批准前拒绝、过期、重放及只读密封 FD。腕部、眼动和实体审批仍待头显验证。`VoiceOrTextInput`、动态媒体预览、DMA-BUF/透视授权读回与其他 Tier 2 服务操作仍需各自提供方。[桥接与可信快照](../xr-agxrui-bridge/README.md)
- **Stage 1 光学伴生体**。OpenXR、Direct 与 WiVRn 导出共用模型和双目放置规则。Intel 验证层下的 9 帧双目读回覆盖三种皮肤、任务光环、两种收敛条件和纯光影，Vulkan 错误和警告均为 0，FD 增量为 0。Direct 实际扫描输出与 XR 佩戴观感仍待验。[伴生体组件](../xr-agent-avatar/README.md)
- **Stage 2 DSH 实际模型预检**。原生 `dsh 0.2.2-rc.3` 的 `xros` 配置加载了四个 XROS 插件和七项允许调用。DeepSeek V4.1 Flash 使用官方 ID `deepseek-flash`，通过纯文本连通性及真实隔离 WM 的 `xros_diagnose_scene` 只读调用。一次已核对的首工具完成耗时 797 ms。Headless 仅报告已提交消息，TTFT、六场景统计、复杂诊断和路由结论待测。Synapse 后端与空间胶囊 HMR 门禁仍开放。[真实模型记录](prototypes/l5-cognitive/deepseek-v4.1-flash-eval.json)
- **L5.4 / L5.5 真实桌面评测**。四个 XROS 插件提供 16 项工具，原生目标管理再提供 3 项。真实系统壳层、三窗 WM 和 `deepseek-flash` 完成 18/18 次闭环；六场景各三次，指代 3/3、受管控制器单次门控 3/3。首调合规 54/54，全部 73 次调用拒绝 0 次。窗口 SHM 重绘增量为 0。三轮各切换胶囊三次，FD、连接数净增量为 0。真实 `xr-files` 只读控制探测通过。现阶段云端延时仅如实观测记录、不作硬门禁。DSH 原生 TTFT 为 null，首工具 P50/P95 为 974.57/1368.23 ms。Flash 可承担状态可观察的日常空间操作；排障验证覆盖一次故障类型，尚无慢模型对照。原始轮次中的收尾失败与并发订阅拒绝一并保存在评测记录中。组件锁 `f76ca2301f9e`。[六场景及离线时序](prototypes/l5-cognitive/deepseek-v4.1-flash-eval.json)

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L5.1** | `xr-session-manager` (`lumen/main`) | 建立快慢双平面内核硬隔离：配置 `xr-realtime.slice`（绑定高性能核，保障追踪与 `Vultra-Direct`）与 `xr-cognitive.slice`（运行 DSH 守护进程，限制能效核、`CPUQuota` 与 `memory.high`）；启用 `ProtectSystem=strict` 与 `InaccessiblePaths` 隔离启动分区与私有标定。 | 认知平面任何崩溃、OOM 或死循环不得影响实时平面帧提交。 | 对 `xr-cognitive.slice` 注入 CPU 100% 满载与 `SIGKILL` 故障时，`Vultra-Direct` 呈现 0 掉帧，微件树自动回收。 |
| **L5.2** | 独立仓 `xr-agxrui-bridge` | 用 Rust 实现 `A2XRUI / AG-XRUI` 空间协议桥接与编译器：① 只读订阅场景 `Snapshot` 与会话状态，将高频遥测滤波降采样为低频语义事件（静止 0 Token 唤醒）；② 实装 6 类空间容器原语（`OrbitCard` / `AttachedBadge` / `SpatialToast` / `GhostVolume` / `RadialQuickRing` / `TrustedGateCard`）、10 类受控原子控件与结构树/数据模型解耦增量更新；③ 将关系型布局意图求解为符合人际距离（`>=0.6m`）、舒适俯仰（`[-25°,+10°]`）与 `>=3.0°` 防遮挡间隙的目标位姿，下发 `40ms` 微错峰临界阻尼过渡事务；④ 实现单次授权 `F_SEAL_WRITE` memfd 视觉快照门卫。 | 默认态严禁抓取任何窗口像素或透视画面；拒绝一切非法几何与未登记样式。 | 离线模糊测试（1000 组随机/对抗性 LLM 输出）100% 被安全钳位或类型化拒绝，零穿模、零贴脸生成。 |
| **L5.3** | `vultra-compositor` + `xr-spatial-kit` + `xr-environments` + 独立仓 `xr-agent-avatar` | 实装「天象 · Aether」连续光谱主题体系、Codex 图像生成天象资产与可热插拔 3D 空间伴生体：① 移除传统 2D 明/暗二元开关，保留「晴空 0.1.1」，**参照晴空 6 向连续球面归一化管线由 Codex 图像生成「流霞」「星野」`4096×2048` 全景图与全部主题封面**（灵透/晶透禁止生成背景图），并桥接 XDG Portal `color-scheme` 驱动 2D 应用同频；② 落地三级物质密度 Token、边框 Fresnel 微高光流动与可热插拔 3D 空间伴生体 `xr-agent-avatar`（默认澄光光学晶核 + 可选折纸晶鸟/瓷釉小宠皮肤 + 纯光影零形象模式，含观影/窄 FOV 自动收敛）；③ `xr-panel-shell` 独立渲染 **Trusted Spatial Gate** 特权确认卡。 | 严禁加彩色霓虹光晕或廉价荧光卡通塑料感；伴生体严禁遮挡主视窗文本；Agent 通道发出的模拟点击必须被门控 100% 拒绝；主题损坏自动回退 `aether.qingkong`。 | 全景接缝与低频闪烁检查通过；视觉截图通过无灰底膜与 APCA `Lc >= 75` 对比度检查；渗透测试验证 Agent 无法自批准 Tier 2 操作；`SpatialUndoStack` 支持 1 帧内回滚布局与主题。 |
| **L5.4** | 独立仓 `xr-agent-dsh` | 构建受管 `@deepseek-ai/dsh` 的 `xros` profile：移除通用裸 `dsh-tool-bash`，开发五大强类型 Cordis 插件：`dsh-plugin-vultra-scene`（空间拓扑编舞、3D 伴生体三态联动与 A2XRUI 微件卡片）、`dsh-plugin-aether-theme`（`< 100ms` 实时天象主题生成、持久化与胶囊绑定）、`dsh-plugin-synapse`（统管五域异构融合总线控制面、容器与远端会话按需调度、通知摘要与验证码直填）、`dsh-plugin-xros-session`（即席设置微件、透视随行及原生工具 `.ctl` 自动挂载）、`dsh-plugin-xros-doctor`（基于 `dsh-goal` 的系统诊断自愈）。 | 支持离线规则反射与局域网/云端模型混合路由；头显高温时自动调低巡检频率。 | DSH `--dump-config` 校验通过，HMR 切换空间胶囊（同步流转窗口布局、天象主题与跨端连接）无内存泄漏、无需重启会话。 |
| **L5.5** | 端到端智能空间、3D 伴生体与 DeepSeek V4.1 Flash 实测验收 | 使用真实模型（首选 **DeepSeek V4.1 Flash**，凭据仅从本机 `~/.dsh/.credentials.yaml` 或环境变量注入，严禁入仓）实机验证 `docs/ag-xrui-and-dsh.md` 定义的 6 大深度空间场景，并采集四大掌控力指标：① TTFT 与首工具动作延迟；② A2XRUI Schema 与 5 插件一次调用合规率；③ 多窗指代消解准确率与 Tier 2 100% 门控守恒；④ `dsh-goal` 复杂排障是否需要快慢双模型分层路由。 | AI 编排与主题过渡全过程客户端重绘次数须为 `0`；严禁泄露或提交 API Key。 | 六大场景实机流畅闭环，V4.1 Flash 真实掌控力指标与模型路由结论归档，3D 伴生体避让与退让自然克制，佩戴体验通过。 |
| **L5.6** | 独立仓 `xr-synapse` + `dsh-plugin-synapse` | 实现「灵犀 · Synapse」五域异构融合总线并接入 DSH 控制面：① 本地虚拟安卓（Waydroid 多窗口模式经 `xr-wayland` 零编码 `DMA-BUF` 直通，无活动窗口由 DSH 自动冻结回收内存）与云端虚拟安卓弹性挂载；② 实体手机双轨接入（iOS BLE ANCS/AMS/HFP 免装通知通话 + Android 局域网 `< 30 ms` 硬解 `NV12 DMA-BUF` 熄屏操控窗、验证码本地直填、手机化身空间触控板）；③ 局域网/远程 Windows 与 macOS 桌面接入（硬解 `DMA-BUF`、YUV 4:4:4 文字保真、RDP `RAIL` 单应用无缝窗口、`libei` 电脑键鼠跨屏飞入与跨五域拖拽投送）。 | 本地通知/验证码/剪贴板严禁经外部公网中转；外发文件、新设备配对与麦克风透传必须走 Tier 2 `Trusted Spatial Gate` 确认。 | 五域表面均以零拷贝 `DMA-BUF` 合入 `vultra-compositor` 单遍采样；DSH 一句话跨端唤醒排布、验证码直填、双手触控缩放与容器空闲零残留内存验收通过。 |

---

### ARM64 隔离实机验收

MIX 的 Adreno 650 上，双 GTK 窗口场景共 2,371 帧，每帧一个 1920 × 3664 UBWC 图形 Pass，Vulkan Validation 错误和警告均为零。四次 600 ms 天象过渡的两窗重绘、天空和面板纹理上传均为零。灵透区间有 56/64 帧使用新鲜 QSP1。双眼交换链读回覆盖四种伴生体、工作态和全屏。色调、视差与佩戴观感待实测。[逐帧 GPU 与 Portal 数据](prototypes/l5-cognitive/device-acceptance/mix-final-gpu.json) · [双眼读回](prototypes/l5-cognitive/device-acceptance/mix-stereo.json)

MIX 通过隔离的真实 DeepSeek 工具链应用布局和天象、撤销并显示微件。两只控制器均未提供有效跟踪，受保护快照请求被拒绝，返回零个 FD。同机 ARM64 socket 用例使用合成控制器输入，验证密封 FD 和重放拒绝。认知负载达到配额的 97.61%，274 次刷新中有 170–171 次没有新的呈现完成；强杀后四个节点与一个微件面均回收，伴生体回到停靠态。原桌面、头追首包及用户窗口均已恢复。VR700 仅枚举为 USB 大容量存储，尚无可用 Linux 通道。当前优先级为参考一体机，WiVRn 工作暂停。[设备与退场](prototypes/l5-cognitive/device-acceptance/mix.json) · [负载逐帧结果](prototypes/l5-cognitive/device-acceptance/mix-final-fault.json) · [VR700](prototypes/l5-cognitive/device-acceptance/vr700.json)

### L5.6 五域调度与第五个 DSH 插件

Synapse 已通过本机真实 Unix 包套接字连接受管 DSH 和 WM。配对、文件外发、麦克风和敏感剪贴板四类操作均验证了未批准拒绝、受保护输入授权和回执重放拒绝。通知与一次性验证码仅走本地适配器。真实 systemd 用户服务验证了启动、冻结和唤醒；Waydroid 使用私有 D-Bus 测试服务，手机和远端桌面仍待接入真实终端。第五插件经三次 DeepSeek Flash 实调验证状态查询及未授权外发拒绝。[Synapse 验收、计数与复现入口](prototypes/l5-cognitive/device-acceptance/synapse.json)

## L6：openKylin XR 1.0「澄光」通用发行版矩阵、闭包与长稳总验收

**阶段目标**：消除开发态临时构建豁免，落地脱离特定硬件绑定的 **「镜像形态 × 支持设备矩阵」**（通用核心 + 可插拔硬件优化覆盖包）与干净可复现的软件包体系，通过通用设备与参考一体机长时烤机总验收。

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁（`wearer_accepted`） |
| :--- | :--- | :--- | :--- | :--- |
| **L6.1** | `xr-image-tools` + `openkylin-xr-integration` | 建设自建分层签名软件源 **`xros-apt`**（`Pin-Priority: 995` 与全离线快照锁 `repo.lock.json`），并落地 **硬件解耦的「镜像形态 × 支持设备矩阵」**：① 通用空间主机 ISO（`amd64`/`arm64` UEFI）；② 工作站共生套件 `openkylin-xr-companion`（APT 元包，经 Quest 3 WiVRn 与 DP AR 眼镜验收）；③ 通用 ARM64 可启动底包（UEFI/microSD）；④ 参考一体机板级覆盖镜像（通用核心 + `xr-board-{mix,vr700}`）；⑤ 开发者 QEMU 模拟镜像。所有包在干净环境下不带 `-d` 通过完整 `dpkg-buildpackage` 依赖闭包检查。 | 通用镜像严禁绑定特定芯片/头显固件；保留组件级硬件优化但须按运行时能力自动协商；包安装阶段不自启相机或破坏宿主桌面。 | 自建源签名与离线快照复现通过；通用 `amd64`/`arm64` 设备与参考一体机矩阵项安装/升级/卸载全绿，六类标准 2D 应用兼容基准集 100% 通过。 |
| **L6.2** | 全栈桌面组件与系统设置集成 | 落地重组后的微常驻三岛壳层（`xr-panel-shell`）、独立空间键盘（`xr-ime-keyboard` + fcitx5 预编辑跟随）、前后端分离的按需空间系统设置（`xr-settingsd` + 独立仓 `xr-settings`，平时常驻 `0 MB`，覆盖网络/音频/电源/XROS 光学追踪标定/WiVRn 串流配置/DSH 隐私审计账本）、PipeWire 三维点音源、Xwayland 应用兼容，以及 openKylin XR ↔ SteamVR ↔ Android 原槽位安全往返检查。 | 不写入 boot/ABL/DTBO/userdata；空间相册、完整空间播放器、`xr-terminal`、`xr-monitor` 等扩展原生应用顺延至 1.1+，不纳入 1.0 阻塞项。 | 全部壳层组件、按需空间设置、原生工具 `.ctl` 控制闭环、中文输入与跨系统往返门禁逐项实测通过。 |
| **L6.3** | 1.0 GA 多形态长稳总验收 | 在通用主机（含 Quest 3 WiVRn 无线工作站）与参考一体机（MIX / VR700）分别执行连续 `>= 30` 分钟真实混合负载（多窗口编码 + 浏览器滚动 + 实景透视 + DSH 空间编排与 3D 伴生体）烤机与真人佩戴终审。 | 任何子系统非零异常退出或资源泄漏均不予晋升 1.0 GA。 | 热稳态无降频雪崩、P99 稳定达标、正常退出后 FastRPC/CDSP/DMA-BUF 全部归零，晋升 1.0 正式基线。 |

---

### 设置前端与服务

按需启动的空间设置已在真实 WM socket 上验证五主题、主题保存与恢复、四皮肤、收敛和隐私开关。关闭后前端进程消失，WM 的 FD 和连接分别回到初始的 5 和 0。八个生产 systemd 单元均通过校验。设备页随能力展示网络、蓝牙、音频和电源，当前光学接口可读水平视场角。快照账本保留本次 WM 会话最近 64 个决定。设置回归未改变头显的实体网络、音频或光学校准。[设置和单元验收](prototypes/l5-cognitive/device-acceptance/settings.json)

### L6.2 空间文件中文输入

`xr-files 0.2.5` 已接入 Wayland `text-input-v3`。主机隔离会话使用受控 Shell 消息、实际窗口服务和 Fcitx5，验证直接提交、拼音选词、失焦清空预编辑和中文重命名。先提交“空间”，再键入 `wenjian` 并按空格，搜索词为“空间文件”。重命名前后文件内容一致。主机 22 项测试及 ARM64 QEMU 两项编辑回归通过。组件锁 `1998c93` 可用 `--series lumen --profile files --only xr-files` 打包。协议测试未提交渲染帧，MIX 安装、空间键盘输入、候选窗位置和佩戴验收待测。

### 三架构离线发行包

通用层在 amd64、arm64、riscv64 均构建 16 个组件、生成 27 个 Debian 包；12 个运行包逐项审查，未发现高通板级硬依赖。MIX 和 VR700 有单独板级配方，QEMU 有独立开发层。签名离线源锁定 42 条包记录，其中两项是单独核验的外部基础包。使用归档 A081 和主机包状态进行 APT 模拟，12 个指定版本在两个基础系统上都解依赖成功。RISC-V 已完成真实 ELF、交叉打包及 QEMU 用户态运行；整机安装、板级镜像启动与穿戴验收仍开放。[矩阵与签名快照](prototypes/l5-cognitive/device-acceptance/l6-matrix.json) · [发布修订](prototypes/l5-cognitive/device-acceptance/published-components.json)

### MIX 双目实机图集

MIX 原生 KMS 在真实头追下退役五个 Vulkan 交换链帧。每张图保留左右眼，各为 1920×1832，按 A081 分色光学网格正置。晴空图显示两扇可编辑的 Pluma 窗口，流霞图显示受管 DSH 建立的 A2XRUI 面板，星野图显示原生空间设置与瓷釉小宠。灵透帧的左右相机样本均新鲜。第五张保留工作光环和物理手柄不可用时受保护面板给出的拒绝结果。因涉及实机相机透视与真实设备画面，五张原图仅留存本机私有目录、不入 Git 仓库；实际按键批准与戴机观感留给真人终审。逐帧 GPU 时间和图像摘要见[图集清单](prototypes/l5-cognitive/device-acceptance/screenshots/manifest.json)。

### MIX 原生系统根与冷启动准备

L3 空间直启基座已合入 1.0 集成分支。MIX 的 ARM64 系统根在断网环境通过 APT 实际装入 571 个软件包，默认服务启动 Vultra-Direct 的 ATW 路径。已核对 systemd 依赖、14 个可执行文件与库、QSP1 动态符号、Turnip、Node 24、DSH 受管五插件、FCITX5、Wayland Portal 和编码器。两次独立封装同一完成安装的根得到相同的压缩档摘要。MIX 的 osstore 未提供独立的 1.0 测试槽，实际冷启动仍待验证。主机已用同一份完整归档执行空槽落盘，复核 571 个已安装软件包、启用的空间会话和默认 ATW。重复覆盖和生产槽写入均被拒绝，模拟选择器逐字节不变。实际新槽需导入私有配置与标定。[系统根清单](prototypes/l5-cognitive/device-acceptance/mix-cold-root.json) · [独立槽回归](prototypes/l5-cognitive/device-acceptance/mix-host-slot-staging.json) · [独立槽落盘说明](https://github.com/bitsk/xr-image-tools/blob/lumen/main/docs/lumen-distribution.md)

### MIX 单系统实机部署

MIX 已通过更新后的 recovery 启动到唯一的 openKylin XR 1.0 根。原生 ATW 桌面、Wayland、Dock、系统 UI 与相机头追均有实测记录。安装时补入板级固件、私有标定、手柄锚点和网络服务，并在首启中校正 KMS 与跟踪配置。移除旧安装后的头追样本包龄为 0.989 ms。osstore 净释放 56.40 GiB，用户目录与标定保存在共享区。详见 [设备验收记录](prototypes/l5-cognitive/device-acceptance/mix-single-root.json)。

### 工作台与 MIX 隔离演示

回环工作台复用 settingsd、DSH、Synapse、会话管理器与 WM 的现有接口。已在主机验证真实 GTK 文本与剪贴板、两窗操作、一次性鉴权 PTY、沙箱流式文件和真实 DSH 工具调用。MIX 空载对照中，72 Hz 与 90 Hz 安静双窗采样均有前后零漏扫的配对记录，进程约 2.05 MiB RSS，CPU 计数无增量，未持有图形或视频设备描述符。另一次活动中的 90 Hz 样本出现过漏扫。[工作台覆盖](prototypes/l5-cognitive/device-acceptance/workbench.json) · [实机对照](prototypes/l5-cognitive/device-acceptance/workbench/acceptance.json)

Venus 导出 30.00 秒、960×916 的正置左眼 H.264。300 个视频帧使用 114 个独立光学读回，全部关联到 GPU 时间。剧本从已经启动的晴空双窗开始，依次展示三种伴生体、天象、射线拖窗、空间设置、真实 DeepSeek 工具调用及受保护确认演练。演练台账记为 rehearsal_selected，授权资源数为零。录制区间输入实际 799.47 Hz，错过 16 个发送时限，两条流合计 21 次背压。主动读回时面板维持 89.99 Hz，实际新扫描为 29.03 次/秒。实机录屏 MP4 仅保留于本机私有归档、不入 Git 仓库。[逐帧报告](prototypes/l5-cognitive/device-acceptance/workbench/performance.html)

MIX 原 0.x 桌面及远端视频服务均已恢复，头追首包包龄 0.44 ms。候选进程、socket、DMA-BUF、进程 FastRPC 与 CDSP 句柄归零，恢复分区读回摘要与入场一致，硬件窗口已归还原所有者。隔离 tracker 的清理报告保留一项 imu_session 错误。[退场核验](prototypes/l5-cognitive/device-acceptance/mix-gallery-handoff.json)

#### MIX 真人终审（约 15 分钟）

| 用时 | 佩戴动作 | 通过条件 |
|---|---|---|
| 3 分钟 | 在晴空双窗阅读中英文，从中央缓慢转头至视场边缘 | 字形清晰，双目对齐，转头时无明显晃动 |
| 3 分钟 | 在流霞、星野切换伴生体，进入工作态并打开空间设置 | 皮肤和光环易辨，卡片可读，设置窗不遮住伴生体 |
| 3 分钟 | 进入灵透，看近处桌边及远处固定物，轻转头 | 透视左右眼融合，实景与浮窗位置稳定且舒适 |
| 4 分钟 | 唤醒左右手柄，分别自然握持、指向、拖窗；对同一次快照先拒绝，再重新请求并允许一次 | 两侧射线与点击一致，拒绝后无快照，仅新批准的操作得到一张快照 |
| 2 分钟 | 关闭微件、设置和应用，退出 1.0 试验会话 | 伴生体停靠；原桌面、头追和双手柄可以继续使用 |

### 下一阶段战略调整：不急于 1.0 GA，先完成「L6.P 体验精修、设计标准定型与实用生态闭环」

根据实机佩戴与使用反馈，**1.0 不急于仓促定版发布**，先集中解决界面审美、交互易用性、硬件外设完整度、日常办公与远程安卓融合五大短板，并把沉淀出的 [`docs/spatial-ui-standard.md`](docs/spatial-ui-standard.md) 作为 **1.0 打磨与 1.1+ 全部原生空间应用的统一 UI 宪章**。完成以下 `L6.P1–L6.P5` 并经实机佩戴复审后，再推进 `L6.3` 1.0 GA 正式封版与 1.1 生态扩展：

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **L6.P1** | `xr-spatial-kit` + `xr-dock` + `xr-system-ui` + `xr-agent-dsh` + `xr-settings` | **空间 UI 体系标准化与五大核心界面重做**（严格按 [`docs/spatial-ui-standard.md`](docs/spatial-ui-standard.md) 执行）：<br>1. **三岛 Dock 净空**：彻底移除左岛硬塞的 `"知微"` 纯文字方块，恢复完整不截断的时间/日期；知微入口回归 3D 伴生体直点与纯图标徽标；<br>2. **应用库重塑**：废除横条列表卡片，改为**主流 XR 的 5×3 大图标网格应用库**（`80×80` 方圆图标 + 底部单行名称 + 分类胶囊 + 分页圆点与摇杆翻页）；<br>3. **控制面板重塑**：淘汰窄列小字表单与 `36 px` 按钮，改为**面向手柄射线/手势的 3×2 大磁贴 + 56 px 粗胶囊滑块 + 天象视觉封面缩略图条 + 头显/双手柄电量徽标**；<br>4. **知微胶囊重构**：彻底退役原始无样式 GTK3 `bin/xr-zhiwei`，改用 `xr-spatial-kit` 原生无边框澄光玻璃 `spatial_applet`（语音呼吸按钮 + 高可读回复卡 + 2×2 图标快捷芯片）；<br>5. **空间设置升级**：改为左图标导航 + 右内容区双栏布局，全面采用开关胶囊与视觉选择卡。 | 严禁任何擅自即兴拼装文字块或裸 GTK 灰框；所有控件须满足 `>= 2.2°`（`>= 52 px`）命中角尺寸与 `APCA Lc >= 75`，适配全部天象。 | 主机/ARM64 单测全绿 + MIX 实机双目读回（仅存本机不入 Git）+ 真人佩戴确认交互跟手、视觉统一。 |
| **L6.P2** | `xr-debug-console` (`lumen/main`) | **Web 调试台回归 0.x 功能基座合流升级**：以 0.x 经过实机验证的 `frontend/index.html`（WebRTC 实时头显画面、三相/透视相机网格、3D 追踪空间画布、双手柄/手势实时检视、性能时序与热控图表）为唯一基础框架，在同一侧栏原生合入 1.0 的系统设置、桌面窗口/应用控制、知微 DSH 对话与工具追踪、灵犀跨端、硬件自检（扬声器/麦克风/震动/FFR）、隔离 6DoF 虚拟回放录屏及可选鉴权 Web 终端；统一收敛为单端口鉴权 Rust 服务，退役割裂的独立 `workbench.html`。 | 严格继承 1.0 零空闲损耗红线（无人观看时 `<= 8 MiB RSS`、`0%` CPU、`0` GPU/相机/编解码句柄）与生产会话只读隔离（禁止在正常佩戴会话注入虚拟手柄输入）。 | 局域网浏览器单入口打通 0.x 全部实机观测能力与 1.0 全部管控面板，MIX 实测无连接空载零退化。 |
| **L6.P3** | `xr-device-io` + `xr-controller-tracking` + `xr-session-manager` + `xr-settings` + `xr-system-ui` | **手柄全生命周期管理与无手柄开机自动配对**：<br>1. 打通左右手柄真实电量（由 Nordic `battery_nibble` 映射）与连接/休眠状态至 `xr-settingsd`、空间设置、控制面板与状态岛；<br>2. 仅查明原厂 HAL 最小必需 Nordic SPI 配对/解绑命令字，通过带 `SCM_CREDENTIALS` 鉴权的 `xr-device-io` 通道向 `xr-settings` 开放左右手柄**手动配对、解除配对（带二次防误触确认）与轻振测试**；<br>3. 实现**无手柄开机自动配对**：开机进入桌面后若检测到无已配对/已连接手柄（设置项默认开启），自动进入有界配对发现窗口并弹出空间图文引导卡，配对成功或超时自动结束。 | 严禁写入或刷写手柄/头显固件，严禁在单只手柄解除配对时导致无兜底退出路径。 | MIX 实机验证真实左右手柄电量显示、手动解绑与重新配对、以及冷启无已配对手柄自动触发发现引导。 |
| **L6.P4** | `openkylin-xr-integration` + `xr-image-tools` | **生产力 2D 办公套件预装与空间适配**：在 MIX 1.0 生产根与离线发行配方中安装并验证 **LibreOffice**（并同步评估/适配 ARM64 **WPS Office** 可用包），补齐中文字体、Wayland/Xwayland 清晰度缩放、`fcitx5` 中文输入法预编辑与文档读写闭环，在全新应用库「办公」分类展示清晰图标。 | 保持 2D 兼容护栏与零 FD/SHM 泄漏；不破坏现有签名源闭包与存储水位线。 | MIX 实机从应用库一键打开文档/表格并完成中英文输入、排版阅读、保存与正常关闭（退出零残留）。 |
| **L6.P5** | `xr-synapse` + `dsh-plugin-synapse` + `xr-dock` + `xr-settings` | **远程安卓系统融合实机验证（局域网 Redroid / Waydroid 融合方案）**：面向局域网内独立 ARM64/x86 Linux 节点上的容器化安卓环境（如现有 Redroid Android 14 + `rv-android-bridge` / `adb` 桥接，或远端 Waydroid 宿主），在 `xr-synapse` 落地真实远程安卓适配器并打通系统级融合：<br>1. 远端安卓已装应用目录与图标同步进 MIX 应用库「跨端」分类；<br>2. 点击即启独立空间窗口，远端视频流在 MIX 端经 **V4L2 Venus 硬件解码 `DMA-BUF`** 零拷贝直入 `Vultra-Direct` 单遍呈现；<br>3. 双向手柄射线触控/滚动、空间键盘与中文输入法注入、剪贴板与通知互通、DSH 语音/文本调度，以及空间设置「灵犀跨端」状态管理。 | **严禁在任何公开仓库、配置、脚本或日志中硬编码局域网 IP、用户名或密码**（连接凭据仅从本机忽略配置或环境变量注入）；敏感授权走 `Trusted Spatial Gate`。 | 在 MIX 实机从应用库启动远端安卓真实应用（如浏览器/内容应用），实现硬件解码零 CPU 拷贝画面、双向触控/键入与干净断连回收。 <br>**实机进展**：私有目录同步 22 个应用及 22 张真实 PNG，跨端二级网格双眼读回可见。抖音和小红书分别占用独立安卓显示，在 MIX 并排呈现。抖音推荐页提示网络错误，小红书发现页可滚动。7.64 秒内 26 次采样两窗均映射，小红书新增 74 次缓冲提交。H.264 经 Venus、双平面 NV12 和 Vultra 单遍采样，Validation 0 错误/0 警告；空间键盘提交的中文已在安卓搜索框读回。断连后远端虚拟显示、会话转发和 MIX 窗口进程归零；窗口服务预热后比冷基线多一只键盘映射 FD。手柄佩戴、双向剪贴板和实际通知转发仍待验收。 |

L6.P2 已在 MIX 生产根验证单入口、头显 H.264 和 JPEG、三相 WebRTC、六个物理相机的 14 路用途流、3D 头姿、左右手柄输入、设置和硬件自检。浏览器退出后 30 秒空载为 5,256 KiB RSS、CPU 0.0%、GPU/相机/编解码句柄 0，按需媒体进程已退出。受管 DSH 缺少设备凭据，光学手追与手柄电量仍待实时来源验收。

MIX 已读回原生知微胶囊与双栏设置，两者退出后进程释放。Writer 在 Wayland 上通过 fcitx5 拼音预编辑并写入中文，保存后重开 ODT 正文一致，退出后 FD 与共享内存计数恢复。Calc、Impress 从应用库启动通过。WPS ARM64 已显示 Xwayland 首启许可页，文档编辑与真人佩戴复核待验。

L6.P3 在 MIX 生产根保留双柄绑定完成冷启。左柄回报 70%，右柄回报 70% 至 80%，空间设置、控制中心与 Dock 均已实机读回。两只手柄的 20 ms 轻振均有独立 SPI 发送回执。无绑定启动、首柄配对后停止搜索、45 秒超时和解绑确认已通过离线回归。另一次冷启在无线进程启动前遇到 CDSP 固件加载返回 ENOENT，进入生产根后重新启动现有 CDSP。实际解绑重配、无绑定冷启引导及振感留待真人在场验收。

VR700 生产根已接入同一手柄管理接口。连续 18 次轮询均显示两柄已连接，左 90%、右 80%。隔离设置页使用模拟射线点击两张卡片，各取得独立的 20 ms UART 发送回执。3 秒内读到左 149、右 148 个有效 6DoF 包。VR700 使用原厂共享接收器配对入口。原厂服务忽略解绑，旧接收器无法确认空绑定状态，设置页提供手动配对。45 秒软件等待窗口已离线验证。实机保留既有绑定，换柄配对与佩戴振感待验。

VR700 正式会话修复了手柄仍连接、姿态有效时桌面因中继发送队列暂满而失去订阅的问题。组件锁 `6fc0271`、会话管理器 `0.3.42+lumen4` 已部署。实机让独立读者停读 10 秒，恢复后同一连接在 4 秒内收到左 198、右 197 个有效姿态；正式合成器持续双眼提交两只实体手柄，佩戴者确认恢复可见。

VR700 后续复现了另一种双手柄消失：一个 SDK 姿态的测量时间倒退使共用接收线程退出。正式包 Monado `25.0.0+xr32~lumen9` 已按组件锁 `34a91b4` 更新，保留最近有效姿态的原始到期时间，按新包顺序处理按键。95 秒生产观察收到左 4648、右 4647 个有效姿态；真实乱序计数分别为 0、0。连续三次双眼读回，两眼均测到两只实体手柄模型和射线的非零覆盖。ARM64 回归通过 778 条断言。

### 配套持续性能收口与佩戴反馈深度精修（`L6.P6–L6.P9`）

针对实机佩戴反馈的四大核心体验痛点（**大窗口掉帧、空间键盘残缺、遗留 UI 不统一/缺拖动柄与蓝牙管理、空间影院卡顿且 Dock 不隐藏**），增设四项专项精修闭环，完成后再进入 `L6.3` 1.0 GA 封版：

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **L6.P6** | `vultra-compositor` + `xr-monado` + `hyperspace-wm` + `xr-cinema` | **大窗口 GPU 性能深优 + 空间影院沉浸防卡与 Dock 自动隐藏**：<br>1. 根治「窗口越大越卡」：消除 `window_sample.glsl` / `opaque_core.frag` / `layer.frag` 中 NV12 大窗每像素 3 遍冗余 YCbCr→RGB + 9 次 `pow()` + 6 次各向异性采样的填充率爆炸，优化大覆盖率 RGB 窗口的各向异性/单遍片元代价（保持中心文字 MTF50 不退化）；解除 `backend.rs` 对 NV12 视频窗的 ATW 复用禁令并收口同步全帧 probe 掉帧；审验并合入 `xr-monado` Direct FIFO 延迟唤醒调度修复；<br>2. 根治「空间影院卡顿且 Dock 不隐藏」：`xr-cinema` 默认以 `OPAQUE` 沉浸模式按面板合理分辨率提交；`vultra-backend-direct` + `hyperspace-wm` 在不透明 OpenXR 沉浸应用活跃时**自动隐藏 Dock、状态岛、普通桌面窗、天空盒与伴生体**，合成器仅单层直出（彻底消灭 `天空 + 2×n 桌面 + 投影` 过绘），短按菜单/系统键呼出系统浮层退出或调节。 | 严禁以糊化中心文字或退回 CPU/SHM 拷贝换取帧率；Vulkan Validation 保持 `0/0`。 | MIX 实机隔离模拟测得「单大窗/双大窗/安卓 NV12 大窗全视场覆盖」72 Hz 稳帧无掉帧、GPU P50 显著下降且 MTF50 不降；打开 `xr-cinema` 自动隐藏 Dock/壳层并稳跑 72 Hz 无明显卡顿。 VR700 已原位升级并冷启动。72 Hz 隔离回放中，单 RGB、双 RGB、NV12 大窗各命中 920/920 次扫描，双窗基线漏扫 197 次。18 个 MTF50 测点逐点持平；单 RGB P50 从 10.57 降至 5.48 ms，P95 从 10.91 升至 12.26 ms。影院 461/461，菜单与退出恢复通过，Validation 0/0。[逐场指标](prototypes/l5-cognitive/device-acceptance/vr700-large-windows.json)。 |
| **L6.P7** | `xr-system-ui` + `xr-spatial-kit` | **全功能空间键盘重塑**：淘汰 `36 px` 扁键帽残缺键盘，升级为带底部拖动柄的大键帽空间全键盘（`>= 48 px` 键高）：补齐 **Shift**、**Caps Lock（带亮灯态 + 键帽大小写实时联动）**、**独立方向键（`← ↑ ↓ →`）**、`Tab`、`Esc`、`Delete`、`Home`/`End`、粘滞 **`Ctrl` / `Alt`**、顶栏一键编辑（全选/复制/粘贴/撤销/中英切换）及退格/方向键长按连续重复。 | 严格遵守 `docs/spatial-ui-standard.md` 键帽尺寸与高对比度边界要求。 | MIX 隔离模拟验证大写锁定联动、方向键光标移动、组合键及 LibreOffice/终端/安卓搜索框输入闭环。 |
| **L6.P8** | `xr-spatial-kit` + `xr-system-ui` + `xr-dock` + `xr-settings` + `xr-agent-dsh` + `hyperspace-wm` | **系统遗留 UI 全量视觉统一 + 全局拖动柄**：<br>1. 为控制中心、空间设置、知微胶囊、Wi-Fi、蓝牙、通知、剪贴板、窗口选择器、键盘、应用库**全部挂接统一 `PANEL_WINDOW_CONTROLS` 底部拖动柄**；<br>2. 按 `spatial-ui-standard.md` 重构 Wi-Fi 面板（废除重复自造密码小键盘，统一复用空间键盘）、通知面板（多条卡片+一键清空）、剪贴板面板、交互与透视/系统详情、窗口选择器；<br>3. 收口细节：强化浅色晴空下次级按钮/知微芯片的底色与 `1 px` 描边、修正设置「纯光影」预览纵横比、放大控制中心「通知」图标、Dock 运行槽显示远端安卓真实 PNG 图标。 | 严禁保留未迁移的 0.x 窄列表面板或无拖动柄的孤立浮窗。 | MIX 隔离模拟验证全部系统面板抓移拖动、视觉读回图（仅存本机）统一清晰。 |
| **L6.P9** | `xr-session-manager` + `xr-system-ui` + `xr-settings` + `openkylin-xr-integration` | **蓝牙设备完整接入与外设/音频联动**：基于 BlueZ D-Bus（`Adapter1`/`Device1`/`Agent1`）将蓝牙从纯电源开关升级为完整设备管理——扫描附近设备、按类型展示图标（耳机/音频、键盘、鼠标、手柄）、配对/连接/断开/信任/忘记设备；同步接入空间设置「网络与蓝牙」页及控制中心「蓝牙」磁贴呼出的可拖动快速面板；蓝牙耳机连接后自动联动 PipeWire 音频路由与音量调节。 | 严禁在设置/控制面板阻塞主渲染线程；敏感配对按需安全确认。 | MIX 实机验证蓝牙扫描、设备列表/状态展示、真实外设（耳机/键鼠）连接断开及音频/输入生效。 |

L6.P6 的 ARM64 FIFO 调度修补通过 7 项测试、1102 个断言；已安装的 Direct ELF 核验了 51 个着色器。VR700 通过真实面板隔离验收，影院、浮层及恢复桌面的双眼读回保存在本地忽略目录。MIX 隔离实测在 72 Hz 下，单 RGB、双 RGB、NV12 和影院分别完成 921、920、920、461 次呈现，均无漏扫。scene 与 warp 的 18 点 RGB MTF50 逐点持平。影院自动隐藏 Dock 和壳层，菜单浮层及退出后的桌面均经双眼读回。独立 Vulkan Validation 会话为 0 错误、0 警告。

L6.P7 已按组件锁 `aabbe80` 构建 12 个包。VR700 隔离头姿与手柄射线实测通过：54 px 键高、1 px 描边、26 个字母键帽大小写及 Caps 灯态读回；拖动底柄使面板移动 0.277 m、倾角变化 5.89°。MATE 终端验过长按退格/方向键、Alt 与隐藏输入摘要，Fcitx 完成拼音/英文往返和中文标点提交。LibreOffice Writer 的选区、复制粘贴、撤销及保存文件均已读回，安卓原生 SearchView 的结果为 `zAbXc`、光标索引 4。晴空、星野双眼图仅存本地。MIX 以相同规格的键帽通过 6DoF 射线与底柄测试，终端收到长按和组合键，Fcitx 提交「你好」，Writer 保存并读回撤销结果。MIX 解码窗口两次产生相同的 38 个按键事件，将原始 532 字节交给隔离 Android 客体中的 scrcpy 接收端后，原生 SearchView 读回 `zAbXc` 与选区 `[4,4]`。

L6.P8 已按组件锁 `4280bf1` 构建 14 个包。VR700 隔离 Direct 会话中，晴空与星野下各有八个面板经虚拟手柄抓移并关闭，位移 10.5–12.4 cm。双原生终端窗口另行验证了选择器运行槽、抓移与关闭。四条 D-Bus 通知通过翻页、逐条关闭和清空验证。六个指定面板的 12 组双眼读回仅存本机。MIX 在两种主题下各验证八个面板的底柄抓移与关闭，两扇真实 MATE 窗口验证选择器，四条通知验证翻页、逐条关闭与清空。

控制中心齿轮启动设置时，两个面板共用的天象选中边框曾使 Direct 扫描线程退出。VR700 正式包 `0.3.28+lumen18` 已按面板分配标识并按尺寸缓存边框。隔离会话通过齿轮连续三次打开设置，双面板同帧可见，三次正常关闭，合成器进程持续运行。Wayland 启动器仍可能对原生空间面板误报二维窗口映射超时。

L6.P9 已按组件锁 `6f0d947` 构建 26 个 ARM64/架构无关包。VR700 隔离会话中，蓝牙快速面板和设置页分别拖动 13.75、13.61 cm，真实扫描分别读到 14、16 台附近设备。独立 BlueZ 客户端确认快速面板关闭即停扫，设置页在 15.28 秒后自动停扫。两组双眼读回仅存本机。离线 D-Bus 验证了配对确认与设备操作；隔离 PipeWire/WirePlumber 自动选中模拟耳机输出，控制中心音量操作读回 43%；GTK 窗口收到模拟蓝牙键鼠的点击与字符。MIX 的音频插件及编解码包锁在 `1e872b6`，发布根快照通过 APT 安装预演。MIX 两处面板分别扫描到 10、13 台附近设备，列表翻页通过。快速面板关闭后停止扫描，设置页在 14.79 秒后停止扫描。模拟音频路由、43% 音量与 GTK 键鼠输入通过。真实蓝牙耳机与键鼠的配对、重连、音频及输入仍待人工验收。

VR700 正式系统已按组件锁 `d480a75` 升级 10 个包，核对了运行中的系统 UI、Dock、Direct 合成器及设置服务。两处蓝牙面板均能完整显示「上一页」「下一页」。用已安装的程序在隔离会话逐页比对 BlueZ 实际列表，快速面板 18 台、设置页 17 台，均通过往返翻页与排序检查。离线回归另覆盖已连接、已配对优先级与缺失信号强度。四组双眼图仅保存本机。

两板已从组件锁 `602e371` 原位升级至 `1adeb1d`。MIX 用户态修复补齐蓝牙固件别名、原厂控制器地址初始化、72 Hz 模式及精简系统的解码包依赖。两板的生产 Direct 日志均已验证限长轮转。MIX 的 22 个目标包、VR700 的 26 个目标包通过版本与载荷摘要核验，桌面、追踪、扫描及 FD 计数通过复核。全根只读 dpkg 校验另报 MIX 195 项、VR700 9529 项缺失或差异。升级包之外的系统定制与缺项保留原状。真人佩戴时的清晰度、交互舒适度和运动观感仍待确认。逐项数据见[双板验收基线](prototypes/lumen-bench/baselines/mix-l6-p6-p9-closure.json)。

- 维持 MIX 唯一生产根稳定、安全基线（`recovery_b` 只读不动、隐私媒体零入 Git、NVMe 热区 `<= 20 GiB`）。

### 灵犀实体安卓手机互联

Android 16 真机通过 Wi-Fi 发现 MIX 和 VR700，在 TLS 1.3 连接中读回两个实例标识，并分别与两台头显完成一次性六位码挑战。两台原生桌面的设置面板均可连接候选适配器。ARM64 包在每台板上各通过 5 项使用受控对端的协议测试。

MIX 已由佩戴者确认配对与 Android 系统录屏授权。双向 TLS 链路同步了 16 个应用及图标，系统测试通知计数增加 1。QQ 使用 Venus 解码并提交 576×1280 NV12 DMA-BUF，实测面板刷新率 72.007 Hz。佩戴者首次看到黑窗口，切回 QQ 后左眼扫描输出与解码纹理匹配到 23 个特征点。首次启动画面的可重复性、复看、输入与文件等交互门禁，以及 VR700 的实体配对仍待验收。[分板验收基线](prototypes/lumen-bench/baselines/android-phone-link.json)

消费版候选已在 Android 16 安装。MIX 与 VR700 的隔离设置面板均已注册，两机分别通过证书、审批与双路视频分流共六项受控回归。在 MIX 隔离桌面，从 Dock 启动的 QQ 和文件管理器分别位于两块独立的 Android 虚拟屏，左右并排显示，手机物理屏保留 Lumen Link。两窗分别使用 Venus 解码 NV12，各持有 32 个 DMA-BUF；3 秒内窗口帧编号分别推进 92、79，头显扫描实测 72.01 Hz，追踪活跃。此次运行时手机已授权 Shizuku，伴侣电池设置为「不受限制」。VR700 双窗、佩戴者复看、其余交互门禁及双机生产升级仍待验收。

### 自底向上全栈性能深优专项（`L6.PERF1–L6.PERF5`，详见 [`docs/performance-architecture.md`](docs/performance-architecture.md)）

在不依赖特定单一头显（VR700 与 MIX 通用推进、同热稳态 A/B 实测门禁）的前提下，自底向上系统根除调度抢占、时钟爬坡、忙等耗电、多 Pass 带宽与用户态内存拷贝：

| 任务 ID | 归属目录 / 仓库 | 具体实施内容 | 约束与非目标 | 验收门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **L6.PERF1** | `openkylin-xr-integration` + `xr-session-manager` + `xr-head-tracking` + `xr-monado` + `vultra-compositor` + `xr-image-tools` | **底层调度、核隔离与 SoC 时钟防跌频**：<br>1. 生产 `desktop.json` 启用 `xr-shell-direct --fifo`，服务补齐 `Slice=xr-realtime.slice` 与 `AmbientCapabilities=CAP_SYS_NICE`，为 `xr-head-tracking` 与 Monado `VBlank Events` 补齐 `SCHED_FIFO` + `mlockall`；<br>2. 开机落地 `xr-slice-profile` 大小核硬隔离（大核/超大核专属追踪与直显扫描，将 2D 应用、认知与后台服务迁出实时核）；<br>3. 为 XR 活跃态增加 GPU 最低保底频点与 `uclamp_min` 消除 `simple_ondemand` 爬频卡顿（空闲/熄屏自动回落省电），理顺关键 IRQ 亲和性与 `zram`/`vm.swappiness`。 | 严禁为了压频率牺牲热安全上限或破坏熄屏低功耗；严禁写死单一机型核编号（必须基于 `cpu_capacity` 自动识别大小核）。 | 常规短 GPU 提交、2D CPU 与认知满载下，S1–S4 桌面和 WearerEntryStress 的 72 Hz 隔离扫描均为 0 漏帧；确认扫描/VBlank 线程实跑 `SCHED_FIFO` 且无低频爬坡毛刺。 |
| **L6.PERF2** | `xr-monado` + `vultra-compositor` + `xr-session-manager` | **帧时序、零忙等 Late-Latch 与 GPU 实时队列抢占**：<br>1. 改造 `comp_direct_prepare_latch()` 忙等自旋循环，改用 `PR_SET_TIMERSLACK(1)` + `clock_nanosleep` 睡至 `target - 150 µs` 再极短自旋；<br>2. 分别实测 Turnip 实时队列授权与 MSM 在长 GPU 提交阻塞期间的硬件抢占边界；<br>3. 优化 VBlank 时间戳精度与唤醒提前量，压低动作到光子尾延迟。 | 锁存精度与 P99 间隔只允许持平或更优，严禁引入额外唤醒气泡。 | 比较主扫描线程 CPU、实际睡眠与读姿超调 P99 并记录样本数。短提交扫描维持 72 Hz；长 draw 记录 ring、抢占中断和等待下界。 |
| **L6.PERF3** | `vultra-compositor` + `xr-environments` + `xr-monado` | 主 Pass 静态 FFR，保留独立满率手柄 Pass 并收窄附件屏障。使用 ASTC 4×4 sRGB 全景，复用 SceneJob 图层计划和无损焦点采样。 | 独立 RGB、双源透明混合和 18 个 MTF50 测点保持精度。Vulkan Validation 零错误、零警告，GPU 挂起、恢复和设备丢失均为零。 | VR700 同温 72 Hz 入窗 0/288。条带、Warp 加条带、强制重绘三项 GPU P95 均低于 Phase 1，另记录天空、90 Hz 及单 RGB、双 RGB、NV12 工况。 |
| **L6.PERF4** | `vultra-compositor` + `hyperspace-wm` + `xr-wayland` + `xr-synapse` + `openkylin-xr-integration` | **用户态数据面零拷贝、局部光栅缓存与低延迟流控**：<br>1. 消除 `direct_scan/mod.rs` 对 SHM 表面的每帧全量 `.to_vec()` 堆拷贝（改不可变共享缓冲 + 严格 `damage_rects` 局部上传）；<br>2. 评估并打通 Xwayland GLAMOR DMA-BUF 零拷贝（减少 WPS/终端等 X11 应用 CPU 搬运）；<br>3. 为 `xr-shell-raster` 增加脏节点/脏区局部重绘缓存；<br>4. 核实 `xr-synapse` 单帧 drop-late 低延迟解码队列并精简无用后台定时器。 | 保持全部 2D 应用兼容基准与零 FD/SHM 泄漏门禁。 | 高频滚动/打字/滑块拖动 CPU 峰值明显下降，远端安卓解码零堆积，混合重载长稳无泄漏。 |
| **L6.PERF5** | `hyperspace-wm` + `xr-wayland` + `xr-spatial-kit` + `xr-settings` + `openkylin-xr-integration` | **空间布局零穿模、PPD 分档分辨率/大字号与原生面板去冗余超采样**：<br>1. `hyperspace-wm` 强制窗口 3D 零物理穿模（默认同弧面 `>= 3°` 排布；拖拽时同层自动让位，拉近/叠放吸附到严格无穿模的前景安全深度层），常规桌面彻底绕开相交平面拆分与 `CHECK_RANK` 软件求交；<br>2. 按 `DeviceCapabilityProfile` 实施活跃高分 2D 窗软上限（~20 PPD SM8250 一体机默认同区 3–4 扇，超限自动收纳至 Dock/工作区胶囊）与后台节流（隐藏窗停发 `wl_surface.frame`，非焦点普通 2D 窗降为 30 Hz）；<br>3. 20 PPD 一体机默认 2D 窗尺寸收紧至 `1280×800`–`1366×854`（`scale=1`）并同步 `1.15×–1.25×` 字号/DPI（GTK `text-scaling-factor`、`QT_FONT_DPI=112–120`、Xwayland `Xft.dpi`）；<br>4. 移除 `spatial_ui.rs` 写死的 `2.0×`（最高 2048 px）超采样，改为按投影 PPD 驱动（20 PPD 一体机 `1.25×–1.4×`，高 PPD 设备 `1.5×–2.0×`），底板/边框交由解析 SDF、动效不重绘像素。 | 严禁硬编码单一设备档位（高 PPD 头显/PC 串流按能力表自动放宽）；严禁通过缩小字号牺牲阅读清晰度；合成器精确拆分路径保留作第三方 3D 混排兜底。 | 常规多窗拖拽零斜角穿模与零平面拆分；原生面板光栅 CPU、上传字节与显存下降 `>= 45%`；20 PPD 一体机 2D 窗上传带宽下降 `>= 30%` 且汉字清晰度与 18 点 RGB MTF50 零退化。 |

VR700 的显式关闭 FFR 对照已通过 72 Hz 入窗和双模式逐点 MTF50 门禁。最终候选的三窗 Core + Sync 验证、72 Hz 与双模式图卡冒烟均通过。三轮串流断开后窗口服务均稳定在 23 个 FD。生产长稳复测在 199.50 秒时出现 ring 0 故障（`0x00E59005`）、hangcheck 恢复与设备丢失，FFR 保持关闭；随后仅禁用 early preamble，在 554.33 秒再次记录相同故障，转储确认两个上下文的 VS、PS 位均已清零。鉴于该 SM8250/A650 偶发 `0x00E59xxx` 挂起早于 C3/PERF4 存在且与 FFR/early preamble 无关，已将其连同通过离线双板 DTB 核对的 SM8250 ACD 候选转入 `POST1` 底层专项跟踪（不阻塞后续 Roadmap）；放弃无效的 A6xx FFR 禁用提交以保留 `xr-monado@2c174af20` 静态 FFR，已验证的 C3、PERF4 与 `xr-wayland` 背压重试修复均已合入推送 GitHub `main`（锁提交 `xr-image-tools@8da91b1`），VR700 生产环境维持 Phase 1 稳定基线。[C3 与 PERF4 验收记录](prototypes/lumen-bench/baselines/vr700-perf-closure.json)

**L6.PERF5 已完成 VR700 + MIX/A081 双板隔离 A/B 验收并合入推送 GitHub `main`（锁提交 `xr-image-tools@602e371`）。** 双板均验证默认 2D 窗按物理 PPD 自动切换至 `1280×800` 与同区 3 活跃窗软上限（5 窗映射自动收纳 2 窗）、隐藏窗 `0 Hz` / 非焦点背景窗 `~29 Hz` / 焦点窗 `45–54 Hz` 帧回调节流、零穿模弧面排布与 `split_draws=0` / `rank_draws=0`（最小包络净距 `0.117 m`）、2D 上传带宽下降 `33.59%–37.83%`（Office/Entry `frame_p95` 同步下降 `38%–55%`）、原生壳层上传字节下降 `57.57%` 与 DRM 常驻显存下降 `52.91%`、GTK `1.2×` / `Xft.dpi=116` / `QT_FONT_DPI=116` 同步生效、双模式 18 点 MTF50 零退化、Vulkan Validation 零错误零警告且 FD `19→19` 零泄漏（离线回归 `99 passed / 0 failed`）。采样同时暴露冷开 Dock 整线程 CPU 主要受限于 `xr-shell-raster` 中 `FontSystem::new()` 同步扫描全盘字体（VR700 640 个占 96.2%、MIX 440 个占 84.6%），热开 Dock 整线程 CPU 已降至 `14.06 ms`（VR700 `-14.28%`）/ `24.03 ms`（MIX `-27.06%`），像素光栅仅占其中少量份额；按需字体加载优化与佩戴主观字号确认记作后续跟踪项，不阻塞后续里程碑。[L6.PERF5 双板验收记录](prototypes/lumen-bench/baselines/l6-perf5-dual-board.json)

VR700 与 MIX/A081 已升级到该锁对应的生产用户态。两机运行中的直显壳层与 Wayland 服务均通过候选包摘要核对，生产桌面返回快照，连续出帧且头部跟踪有效。整线程 CPU 降幅门槛按本轮决定豁免。

**L6.PERF1 / L6.PERF2 已通过 VR700 修订门禁。** 初轮调度 A/B/A 四段合计漏 192/936、2/936、56/936。B3 候选在短提交桌面录得 0/936，在自然热平台的入窗复测中录得 0/288。B3 的 18 个 RGB MTF50 测点与基线逐点相同。当前 A650 单 ring 的长 draw 干扰记录为 145/936 与 58/288。Phase 4 继续监测已出现过一次的硬件挂起。MIX 生产配方已备，实机与佩戴验收保留各自状态。[封口证据与硬件边界](prototypes/lumen-bench/baselines/vr700-perf2.json)。

## 下一期规划（1.1+ 原生空间应用生态与底层演进，明确移出 1.0 阻塞范围）

### 1.1+ 空间原生应用替代传统 2D 应用路线（不阻塞 1.0 GA）

传统 Linux 2D 应用（GTK/Qt/X11/重型办公与浏览器）在移动一体机上天然带有 `wl_shm` 内存搬运、鼠标小字排版和重型进程常驻税。1.0 守住 2D 兼容基线后，**1.1+ 系统性推进“用轻量高审美空间原生应用替代高频传统桌面应用”**，全部基于 `xr-protocols` / `xr-app-sdk` / `xr-spatial-kit` 底座并严格遵守 **PPD 分档紧凑分辨率（20 PPD 一体机 `1.25×–1.4×`，禁止盲目 `2.0×` 超采样）、解析 SDF 玻璃底板、大字号高可读与零 SHM 搬运** 铁律（重度传统编辑与专有软件仍保留 2D 兼容）：

- **第一批高频刚需替代（直接砍掉日常 X11/SHM 负载）**：
  - **`xr-files` 完整版空间文件管理器**（替代 Peony / 传统 GTK 文件管理器）
  - **`xr-terminal` 原生雾银透明空间终端**（替代 MATE/UKUI X11 终端；1.0 暂由 `xr-wayland` 跑 2D 终端）
  - **`xr-cinema` 完整产品化空间播放器 / 全景球幕影院**（替代传统 2D 播放器，保持 V4L2 NV12 DMA-BUF 零拷贝）
  - **`xr-gallery` 3D 空间相册与图像查看器**（替代传统 2D 看图应用）
  - **`xr-reader` 原生轻量 PDF / Markdown / 文档与代码阅读器**（替代高频只读场景下动辄拉起重型 LibreOffice / WPS）
- **第二批系统与日常轻办公工具替代**：
  - **`xr-monitor` 空间任务/GPU/温控监视器**（替代传统系统监视器）
  - **独立轻工具应用**：空间便签/轻笔记、空间主题工坊完整应用、空间计算器、时钟/番茄钟、硬件自检向导独立 App（1.0 轻需求由 A2XRUI 即席微件承接）
  - **轻量 DMA-BUF 零拷贝空间网页/信息视图壳**（减少重型完整桌面浏览器常驻与 SHM 回退）

### 1.1+ 底层驱动与硬件能力演进（独立实验分支推进，不阻塞 1.0 GA）

- **`POST1.GPU-PREEMPT`（Adreno 650 / A6xx 硬件多 Ring GPU 抢占自研攻关，`qiyu-kernel` + `xr-kernel` + `xr-mesa` + `xr-debug-console`）**：
  - **背景与前提**：`L6.PERF2` 实测确认 A650 在单 ring 0 下面对 17.7–21.3 ms 长 draw 会漏帧（S1–S4 `145/936`、入窗 `58/288`），而 `qiyu-kernel` 内已具备面向 A7xx/A8xx 的 `a6xx_preempt.c` 框架。本项在完成 `L6.PERF3/PERF4` 收口并查清现有单 ring 0 故障指纹（`0x00E59005` / `0x00E51005` / `0x00E59485`）后再独立切实验分支攻关，避免干扰 1.0 基线。
  - **Phase A（L0 多 Ring / submit 边界抢占）**：对照高通开源 SM8250 KGSL（`adreno_a6xx_preempt.c`），补齐 `a6xx_catalog.c` 的 A650 `ADRENO_QUIRK_PREEMPTION` 与 `preempt_record_size`、将 `a6xx_preempt.c` / `a6xx_gpu.h` 中硬编码的 A7xx `a7xx_cp_smmu_info` / `GEN7_CP_SMMU_INFO_MAGIC` / `bv_rptr_addr` 按 A6xx 单线程架构解耦，并在 `a6xx_submit()` 补齐 `a6xx_emit_set_pseudo_reg()`、`CP_SET_MARKER` 与 `a6xx_flush_yield()`，验证 `a650_sqe.fw` + `a650_gmu.bin` 四 ring 切换无超时、无 IFPC 死锁。
  - **Phase B（L1 draw/bin 边界 + GMEM 保存恢复）**：联合 `xr-mesa`（Turnip Vulkan 与并发 Freedreno GLES）对齐 `MSM_SUBMITQUEUE_ALLOW_PREEMPT`、`CP_SET_MARKER` 与 `CP_PREEMPT_ENABLE_LOCAL` 临界区保护，复跑 `L6.PERF2` 长 draw 干扰基准与 30 分钟混合重载长稳，并保持可回馈上游 `drm/msm` 的干净补丁栈（详见 [`docs/performance-architecture.md`](docs/performance-architecture.md)）。
