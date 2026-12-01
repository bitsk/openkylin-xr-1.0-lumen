# MIX 单遍直显验收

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

移窗复用 L3 的 320 × 240 静态 Wayland 窗口。每 600 ms 用 `xr-shellctl` 向同一窗口发送 `WindowIntent` 的 `move`，正弦轨迹和节拍沿用 L3 热态脚本。先移动 90 s，再静置 30 s，再计量 60 s 中的 100 次位移。L4 不分配左右眼中间纹理，记录同一物理面板的 CRTC event、每次 late latch 的时间戳和对应 present ID。使用 `lumen-bench --resources-only "$resource_config"` 读取渲染进程的 DRM fdinfo，按 DRM client ID 去重。净放电功率只在工作负载期间采集。外部输入功率未测得，USB 接入时净电池读数也受外部供电影响。

Files 使用实际 `xr-files --window "$files_dir"`。沿用 L3 的 1600 × 900 目标尺寸，在 62 s 内向 `xr-app-control.v1` 发送 2426 次 `set_view`，交替设为 `workbench` 与 `treemap3d`，记录 Wayland DMA-BUF 发布、GPU 完成后释放、正 FD、fourcc 和 modifier。F2 同时每 600 ms 向主题 Unix datagram 写入 `liuxia`、`xingye`、`qingkong`。计量结束后，保持 Files 窗口静止，单独显示流霞、星野、全景和晴空，分别在命令发出约 320 ms、680 ms 观察累计上传字节、拷贝数、帧号和客户端计数。程序化主题过渡需 600 ms。完整天空纹理只在启动时上传。2426 次主动内容更新是有效负载，静止窗口的独立区间单列在 `static_window_theme_only`。工作负载之外的关闭监测只计数进程持有的具体 `/dmabuf:` 引用，排除 Smithay 反馈表 memfd。FastRPC/CDSP 记录跟踪进程退出时的对象、字节及文件描述符。

| 同机样本 | 场景及显示频率 | GPU ms/s | 净放电 W | 合成 Hz | latch P99 ms |
|---|---|---:|---:|---:|---:|
| SteamVR A1 / A2 | 单窗移动，72 Hz | 435.69 / 436.53 | 0.255 / 0.248 | 72.00 / 72.00 | 见 OpenVR 时间戳 |
| L3.4 双遍图形网格 | 单窗移动，90 Hz | 372.52 | 0.1605 | 89.98 | 11.27 |
| L4 M4 平面直采 | 单窗移动，90 Hz | 426.93 | 0.0311 | 89.99 | 11.32 |
| L3.4 双遍图形网格 | 活跃 Files，默认眼图分辨率 | 748.67 | 0.1835 | 89.98，独立 shell 图像 59.77 | 见原始时序 |
| L4 F2 平面直采 | 活跃 Files 加天象，90 Hz | 454.65 | 0.0305 | 89.93 | 11.47 |

L3 单窗投影试验为黑背景，L4 M4 绘制程序化天空。对外的同场景节能结论需同一可见内容与热态复测。M4 的账面 GPU 门槛未通过。两组活跃 Files 的客户端内容操作与尺寸一致，L4 F2 同时绘制主题过渡。L3 独立 shell 帧与 L4 完成的直接呈现可代表桌面合成吞吐，Files 应用自身的 2426 次更新另计。MIX 的两组 SteamVR 数据采用 72 Hz，不以它代替 90 Hz 等吞吐基线。L3 原始来源为 [72 Hz 移窗 A/B/A](../l3-native/mix-final-motion-aba.json)、[90 Hz 单窗资源](../l3-native/per-frame/mix-s9-motion-resources.json)、[90 Hz 单窗时序](../l3-native/per-frame/mix-s9-motion-timing.json) 和 [Files 工作负载](../l3-native/mix-final-files.json)。

各项数据记录原分辨率、GPU 时钟和温度、进程和 FD 盘点、验证计数以及原系统返回回执。公开原始帧日志使用相对单调时间。早期 F1 复现窗口关闭期间的视图仍在飞行，`mix-close.json` 记录修复后的五轮独立启动、375 次快速内容切换和关闭。Khronos 计数属于实际开启该层的直显进程。佩戴、镜片成像质量、光电脉宽以及内核全局回收均独立于上述测量。
