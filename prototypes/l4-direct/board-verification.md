# MIX 单遍直显验收

当前生产验收使用每眼独立的三色光线。实机命令与负载配方在下文，当前 [A/B/A](mix-rgb-motion-aba.json)、[KMS 三色与透明叠窗](mix-rgbp2-alpha.json)、[单遍与中间图像清单](mix-opt-live-trace.json)均锁定被测 ELF。下文使用 M1–M8、F1–F4 和 T2–T6 编号的数据是共同绿色 UV 方案的历史记录。

正式入口是 `xr-session desktop` 的 `xr-direct-desktop.v1` 隔离 profile。共享跟踪器由会话管理器独占，首个头姿包和跟踪标志就绪后开始测试。用已锁定的 Turnip 直显 ICD、一个连通的 DSI 输出和 Khronos 验证层。profile 的两个子进程按下列顺序启动，各自登记 readiness socket。

```sh
xr-shell-direct --desktop-socket "$shell_socket" --theme-control "$theme_socket" --validation --single-window
xr-window-server --socket-name "$WAYLAND_DISPLAY" --shell-socket "$shell_socket"
```

多窗采集移除 `--single-window`。需要全景的测试加 `--panorama "$environment_manifest"`，其值为已安装 `xr-environment-qingkong` 包的 `environment.json`。会话直接持有面板，无需 OpenXR runtime JSON。发布的 `xr-window-server`、`xr-files` 与首次硬件验证沿用同批 ELF 的 `xr-window-server-soak`、`xr-files-soak` 文件名对应。

## 光学帧与图像

T2 开启 Mesa 的 `MESA_GPU_TRACES=print_json`、`MESA_GPU_TRACEFILE` 和 `TU_GPU_TRACEPOINT=render_pass`，实测两个独立 Wayland SHM 客户端、Dock 启动器、系统键盘在同一个场景显示。Dock 使用 `xr-dock --socket "$shell_socket"`，系统 UI 使用 `xr-system-ui run --socket "$shell_socket" --state-file "$state_file"`，然后通过 `xr-shellctl` 的 `ComponentIntent` 请求显示 `dock/launcher` 和 `system_ui/keyboard`。`mix-t2-trace.json` 提供事件总数和每帧 pass 分布。`raw/t2-turnip-renderpasses.jsonl.gz` 保留每个 pass 的开始、结束、相对 GPU 时间、附件及 UBWC 信息。新增窗口、控件和全景会产生初始贴图上传与 mipmap 构建。

I3 在同样的多窗 profile 为直显进程加载独立测试 layer。它拦截实例与设备的 Vulkan 分派，记录每次 `vkCreateSwapchainKHR` 和 `vkCreateImage`。同一 layer 在 Host 双遍正对照捕获了两张 1532 × 1604 的眼图。在 MIX 直显进程只创建一个 sRGB 1920 × 3664 直显交换链，申请三图、单层和 `COLOR_ATTACHMENT` usage。全部 163 次应用图像创建都没有该 usage。I3 和 T2 分别验证了未畸变眼图的分配数、渲染数均为零。I3 的 Khronos 回调为 0/0，两次更早的审计工具配置警告另列于 [图像清单](mix-image-inventory.json)。原始清单包含每次调用的尺寸、格式、usage、层数与 mip 层数。

可用宿主或锁定 ARM64 的 C 编译器构建 layer。将 `image-audit-layer.json` 与生成的库放入测试目录。进行独立性能采样时恢复标准 profile。

```sh
"$CC" -std=c11 -O2 -fPIC -shared -Wall -Wextra -Werror image-audit.c -o libimage-audit.so
```

真实显示 I3 将清单放在此会话专用的 `XDG_DATA_HOME/vulkan/implicit_layer.d`，清单的 `disable_environment` 使用 Vulkan loader 要求的关闭项，`VK_LAYER_PATH` 只包含 Khronos layer。这样能在采集全部 API 调用时逐条保留 loader 与 Khronos 输出。早期 I1、I2 的实测记录独立计入。

## 移窗与活跃 Files

移窗复用 L3 的 320 × 240 静态 Wayland 窗口。每 600 ms 用 `xr-shellctl` 向同一窗口发送 `WindowIntent` 的 `move`，对第 i 次位移取 `[0.25 * sin(0.45 * i), 1.4, -1.7]` 米，预热和计量分别从 i = 0 开始。请求携带当前映射窗口的 `surface_id`、`window_server_generation`、`intent: "move"` 和 `position_m`。先移动 90 s，再静置 30 s，再计量 60 s 中的 100 次位移。L4 不分配左右眼中间纹理，记录同一物理面板的 CRTC event、每次 late latch 的时间戳和对应 present ID。使用 `lumen-bench --resources-only "$resource_config"` 读取渲染进程的 DRM fdinfo，按 DRM client ID 去重。净放电功率只在工作负载期间采集。外部输入功率未测得，USB 接入时净电池读数也受外部供电影响。

Files 使用实际 `xr-files --window "$files_dir"`。沿用 L3 的 1600 × 900 目标尺寸，在 62 s 内向 `xr-app-control.v1` 按单调时间 `t0 + i × 62 / 2426` 秒发送 2426 次 `set_view`，交替设为 `workbench` 与 `treemap3d`，记录 Wayland DMA-BUF 发布、GPU 完成后释放、正 FD、fourcc 和 modifier。F2 同时每 600 ms 向主题 Unix datagram 写入 `liuxia`、`xingye`、`qingkong`。计量结束后，保持 Files 窗口静止，单独显示流霞、星野、全景和晴空，分别在命令发出约 320 ms、680 ms 观察累计上传字节、拷贝数、帧号和客户端计数。程序化主题过渡需 600 ms。完整天空纹理只在启动时上传。2426 次主动内容更新是有效负载，静止窗口的独立区间单列在 `static_window_theme_only`。工作负载之外的关闭监测只计数进程持有的具体 `/dmabuf:` 引用，排除 Smithay 反馈表 memfd。FastRPC/CDSP 记录跟踪进程退出时的对象、字节及文件描述符。

| 同机样本 | 场景及显示频率 | GPU ms/s | 净放电 W | 合成 Hz | latch P99 ms |
|---|---|---:|---:|---:|---:|
| SteamVR A1 / A2 | 单窗移动，72 Hz | 435.69 / 436.53 | 0.255 / 0.248 | 72.00 / 72.00 | 14.054 / 14.052，OpenVR 系统帧间隔 |
| L3.4 A1 / A2 双遍 | 同轮黑底单窗，90 Hz | 372.51 / 372.65 | 0.1928 / 0.1336 | 89.98 / 89.98 | 11.35 / 11.39 |
| L4 M4 平面直采 | 单窗移动，90 Hz | 426.93 | 0.0311 | 89.99 | 11.32 |
| L4 M5 平面直采与光学网格裁剪 | 程序化晴空，90 Hz | 372.70 | 0.0805 | 89.99 | 11.34 |
| L4 M6 单窗直采 | 与 L3 一致的黑背景，90 Hz | 134.47 | 0.0235 | 89.99 | 11.36 |
| L4 M7 合流候选复验 | 相同的黑背景与 100 次移窗，90 Hz | 134.51 | 0.0335 | 89.99 | 12.64 |
| L3.4 双遍图形网格 | 活跃 Files，默认眼图分辨率 | 748.67 | 0.1835 | 89.98，独立 shell 图像 59.77 | 11.53 |
| L4 F2 平面直采 | 活跃 Files 加天象，90 Hz | 454.65 | 0.0305 | 89.93 | 11.47 |
| L4 F3 合流候选复验 | 相同的 Files 切换与天象过渡，90 Hz | 400.89 | 0.0533 | 89.98 | 13.12 |

本轮同一台 MIX、相同黑背景、相同 587 MHz 下，顺序为 L3 A1 → L4 M6 → L3 A2。L4 比前后两段 L3 均值减少 63.91% 的 DRM GPU 时间。三段顶温分别为 51.5–53.1、45.3–46.9、50.8–52.3 °C。温区没有共同交集，整机等温功耗需要独立测量。M5 全功能晴空为 372.70 ms/s，接近双遍单窗黑底的数据。完整对照含温度分布和每帧时间戳。[同轮 A/B/A](mix-motion-aba.json)

`45ed8e5` 的 M7 与 F3 复验分别完成 5399 / 5399 和 5579 / 5579 次呈现，Khronos 回调均为 0/0。M7 的 GPU 收益在同配方下复现，实测 latch P99 为 12.64 ms，超过 11.5 ms 门限。M7 与 L3 两段的温区分离。F3 与 L3 Files 的少数同温瞬时采样未形成同频同温的连续秒数。历史 DRM 和净电池数据只记录完整计量窗的均值。[末轮分箱与界限](mix-final-thermal-overlap.json)

F3 在 62 s 内完成全部 2426 次主动视图切换，整个会话的 2428 次 DMA-BUF 导入与生产者释放数一致。独立的 4 次主题切换包含 247 个连续直显帧，上传字节、拷贝及客户端提交的增量都为零。`GetSnapshot` 的 `buffer_releases` 字段计数 SHM 应答，DMA-BUF 的完成数从 Wayland 服务的真实释放记录提取。[F3 帧、同步与主题记录](mix-f3-ubwc.json)

I4 为同一 `45ed8e5` 进程记录了全部 163 次图像分配和唯一的 KMS 交换链。合流后的握手与透明窗口修复 `7bfb614` 使用五轮真实 Files 启动、375 次视图变化与有序关闭复验，385 次导入均已释放。退出后重新验证原系统 XR 场景和头姿首包，移除候选运行目录、临时服务和挂载。[I4 图像 API 清单](mix-i4-image-inventory.json) · [C4 最新分支实测](mix-c4-close.json) · [最终交还回执](mix-final-handoff.json)

两组活跃 Files 的客户端内容操作与尺寸一致，L4 F2 同时绘制主题过渡。L3 独立 shell 帧与 L4 完成的直接呈现可代表桌面合成吞吐，Files 应用自身的 2426 次更新另计。MIX 的两组 SteamVR 数据采用 72 Hz，不以它代替 90 Hz 等吞吐基线。L3 原始来源为 [72 Hz 移窗 A/B/A](../l3-native/mix-final-motion-aba.json)、[90 Hz 单窗资源](../l3-native/per-frame/mix-s9-motion-resources.json)、[90 Hz 单窗时序](../l3-native/per-frame/mix-s9-motion-timing.json) 和 [Files 工作负载](../l3-native/mix-final-files.json)。

各项数据记录原分辨率、GPU 时钟和温度、进程和 FD 盘点、验证计数以及原系统返回回执。公开原始帧日志使用相对单调时间。早期 F1 复现窗口关闭期间的视图仍在飞行，`mix-close.json` 记录修复后的五轮独立启动、375 次快速内容切换和关闭。Khronos 计数属于实际开启该层的直显进程。佩戴、镜片成像质量、光电脉宽以及内核全局回收均独立于上述测量。

## 连续呈现与多窗对照

连续呈现使用同一个会话。先五次打开真实 Files，每次执行 75 次视图切换并关闭。再映射第六个 1600 × 900 DMA-BUF 窗口，维持 4096 × 2048 晴空全景显示 1800 s。用 DRM CRTC sequence 记录硬件扫描，用同一个 `frame_id` 关联 `DIRECT_FRAME` 与 `COMP_PRESENT_OBSERVED`。每 30 s 记录进程 FD 数，同时保留逐帧跟踪标志、可见表面、图像索引和窗口及天空纹理累计上传量。物理扫描频率与应用每秒实际提交的不同画面分别计算。

多窗对照保持两个独立 Wayland 窗口、Dock 启动器和系统键盘可见。完成流霞、星野、全景和晴空四次主题切换后，固定晴空再采 15 s，每 500 ms 读取 GPU 频率、上下温度和最新直显帧号。Turnip 每个 Mesa 帧从零计数，直显帧号从一计数。按两者的帧号逐帧匹配 binning、25 个 GMEM bin 和整个 pass 的 GPU 时间。`draw_ib_gmem` 位于 `render_pass` 内，二者的时长不能相加。同频同温对照只纳入两段均出现的频率、表面数与 GPU 顶温组合。

147 个真实表面的固定晴空场景中，三个候选分别呈现 11.11、17.52 和 23.20 张不同画面每秒。T5 与 T6 在两段均为 293 次 draw、587 MHz、52.7 °C 的样本中，单 pass GPU 时间中位数从 56.77 ms 降至 43.56 ms。T6 的全部 764 次光学绘制均为单 pass，验证回调为 0/0。该场景距 90 Hz 仍有明显差距。T4 关闭后，原系统第一次恢复头追失败，使用原配置重启一次后重新取得头姿与场景回执。各分段保留首轮结果及交还记录。[相同条件多窗分段](mix-multiscene-comparison.json)

## 第二阶段实景与立体夹具

在 `xr-direct-desktop.v1` 隔离会话把 `--openxr-clients` 加入直显程序，并为外部客户端提供与直显库同一次编译的 OpenXR runtime manifest。先映射一个 Wayland 窗口，再启动双眼深度和半透明夹具。第一轮等待应用正常结束，第二轮在已提交立体内容后对夹具进程发 SIGKILL。核对客户端验证回调、包含两个来源的直显帧、退出后的空投影层以及 2D 窗口后续映射与提交。

```sh
XR_RUNTIME_JSON="$isolated_manifest" XDG_RUNTIME_DIR="$desktop_runtime" \
  "$projection_fixture" --depth-alpha
```

初次定位并发故障使用实际 Files 客户端。将窗口配置为 900×600，沿当前窗面法线向观察者移动 0.33 m。收到首两个立体层后，每 120 ms 交替发送 `workbench` 和 `treemap3d` 的 `set_view`，共十次请求。保留已产生的 DMA-BUF 提交、直显 GPU 时间、应用日志和内核 GPU fault 的相对时序。静态 Wayland 对照保留同一运行时、同一立体夹具和完整 1,200 个应用帧。

透视会话在已锁定设备 profile 中为 QSP1 生产者配置专用 `passthrough.reader_gid`。与应用凭据的所有组比较后，只给唯一使用 `--qsp1-config` 且声明 `qsp1_reader` 的直显子进程设置此主组。QSP1 目录归 root，允许专用组读取与遍历。读取相机前关闭直显进程的 core dump 能力。用普通应用的实际 UID/GID 和附加组核对目录访问及直显进程描述符的访问权限，测试仅记录结果。向主题控制 socket 依次发送 `lingtou` 和 `qingkong`，按相对时间关联 `DIRECT_QSP1`、硬件呈现与开关前后相机请求。

在隔离透视会话中，以系统诊断身份对已分配的双眼六个环槽取非阻塞独占锁约 420 ms。测试不读取像素。记录首个熄灭帧相对加锁时刻的延迟、同阶段仍绘制的桌面帧数、释放全部锁后的首对新鲜图像，以及每轮关闭后的句柄与静止写入时间。单帧的年龄取合成器目标扫描时间和实际锁存时刻中较晚者。

```sh
xr-shell-direct --desktop-socket "$shell_socket" --theme-control "$theme_socket" \
  --validation --qsp1-config "$system_camera_calibration"
```

第二阶段逐帧 CSV 以首帧为参照。所有公开数据只记录时序、通过的所有权条件和帧头诊断，不保存 QSP1 图像或设备标定值。[图形对照](phase2/mix-graphics-ab.json) · [各向异性读回摘要](phase2/mix-anisotropy.json)
