# MIX 单颜色附件直显与 Files 重启

本轮先测全眼融合，再测同 Pass 分区。下表为全眼融合候选的基准，最终分区结果列于下一节。MIX 在 587 MHz 下使用同一套 ARM64 shell、运行时和 Files。全屏覆盖且没有 D16 实心核的帧选择颜色附件 `DONT_CARE`。判定覆盖时包含镜片外的黑边。两眼不铺满面板、缺少覆盖证明或有深度实心核时，使用原有颜色和深度清屏。每帧开始一个图形 Pass。[加载的 ELF、实际呈现、锁频与逐帧数据索引](mix-workloads.json)

| 工作负载 | 上轮 Phase 4 | 全眼融合与单颜色附件 |
| --- | --- | --- |
| 全视口 Files | 73.08 Hz，GPU P50 13.02 ms | 77.68 Hz，12.72 ms，4,815/4,815 次呈现 |
| 全景淡出前六帧 | 14.89–15.96 ms | 16.74、16.83、17.60、19.09、19.07、17.59 ms；窗口与天空新增上传均为 0 字节 |
| OpenXR 深度与 Alpha 加活跃 Files | 66.49 Hz，混合帧 GPU P50 14.95 ms | 68.72 Hz，14.47 ms，61.93 秒确认 4,249 个混合帧 |
| QSP1 加 Files，72 Hz 模式 | 70.88–71.50 Hz | 65.86–66.40 Hz，相邻新鲜帧 latch P99 27.77–28.83 ms |
| QSP1 加 Files，90 Hz 模式 | 77.20–83.91 Hz | 66.67–67.59 Hz，相邻新鲜帧 latch P99 23.93–24.83 ms |

QSP1 的范围取每档四段无故障注入、相机确实在场的运行区间。第五种条件是故意封锁快照源，单独计量熔断和恢复。每档各做五次开关，关闭后读锁释放且写入停止。OpenXR 自然退出返回 0；另一个客户端被 SIGKILL 后，新的 Wayland 窗能显示首帧。正常退出取得双端 Vulkan 0/0，记录不到 GPU fault。SIGKILL 客户端只计终止前的诊断。退场检查覆盖候选进程、套接字及进程持有的 DMA-BUF、FastRPC、CDSP 引用。[实机工作负载](mix-workloads.json)

Turnip 的独立 sysmem 追踪轮中，611/611 帧均只有一个 1920×3664 UBWC 渲染 Pass、一个颜色附件、两个眼 draw，load/store 分别为 0/4 B 每像素。`draw_ib_sysmem − draw` 的中位数之差从 1.506042 降到 0.001926 ms。同一组数据的 draw 从 10.999687 增至 12.350105 ms，整个 Pass 从 12.552291 降至 12.397239 ms。全眼图元还需要覆盖黑边，取消清屏所节省的时间无法直接从整帧耗时中等额扣除。[逐阶段与代表帧](turnip-sysmem.json)

四种窗口光学用例及全景权重 0.05、0.50、0.95、1.00 的左右眼最大误差均为 1 码。文字图卡逐字节相同，两眼中心绿色 MTF50 为 0.324225 和 0.325491 周期/面板像素。Files 在同会话中依次经历 TERM、重启、KILL、重启、TERM。两次 TERM 都以 0 退出并清掉控制端点，KILL 留下的旧端点在下次启动时得到回收，三个实例均有实际窗口帧和控制应答。[光学读回](optics.json) · [重启与进程资源](mix-workloads.json)

## 同一 Pass 内按窗口覆盖分区

最终 shell 为 `e16dce55fbe5222a958953b1d52cd45c46b3d259`。每眼在保守的三色窗口剪裁框内运行窗口与相机融合着色器，框外仅运行相机着色器。沿原生光学校准网格行裁剪索引。两眼每眼每帧绘制面积各为 3,517,440 像素，非空矩形共用同一颜色附件。实机正常吞吐与强制 sysmem 的逐 draw 追踪分别采集。[最终 ELF、四个工作负载及逐帧 CSV](partition-mix-workloads.json)

| 同一最终 ELF，MIX 587 MHz | 实测 | 判定 |
| --- | --- | --- |
| QSP1 + Files，72 Hz | 71.20–71.76 Hz，GPU P50 11.00–11.06 ms，相邻新鲜帧 latch P99 16.79–21.62 ms | 超过 13.89 ms 门槛 |
| QSP1 + Files，90 Hz | 85.30–88.29 Hz，GPU P50 11.13–11.35 ms，相邻新鲜帧 latch P99 22.03–23.22 ms | 低于 89.5 Hz 门槛 |
| OpenXR + Files | 61.93 秒确认 4,287 个混合帧，69.30 Hz，混合 GPU P50 14.35 ms | 自然退出、强杀、重开均通过。GPU 超过 13.89 ms |
| 全视口 Files | 76.90 Hz，GPU P50 12.72 ms，淡出前六帧 17.62–19.21 ms，天空与窗口新增上传 0 字节 | 未达到约 11 ms 稳态与淡出各帧 <10 ms |

QSP1 两档各开关五次，冻结相机快照后 105.07 / 123.16 ms 停用背景，解除封锁后 20.08 / 19.23 ms 恢复。退出快照读锁和写入计数均已核对。两档的窗口各有 60 次 DMA-BUF 提交，SHM 为 0。实机权限检查和 Vulkan 校验通过。OpenXR 混排未观察到 GPU fault，自然退出的客户端与直显均为 0 错误、0 警告。

943/943 个已呈现且相机新鲜的追踪帧恰有 1 个 1920×3664 UBWC 颜色 Pass。sysmem Pass 中位数为 10.493 ms，融合窗着色器的双眼 draw 合计中位数为 9.537 ms，纯背景为 0.874 ms。仍需分别改善窗口着色成本和呈现的尾部延迟。[Turnip 逐 draw 计时](partition-turnip.json)

使用同一幅合成测试图分别绘制全眼融合及分区，再将窗口完全透明以验证其实际贡献。MIX Turnip 与主机 llvmpipe 的各自前后双眼图像均逐字节相同，左右眼分别有 47,288 / 47,502 个像素受窗口影响。该夹具使用合成相机参数和图样。宿主穷举窗口贴边和小尺寸裁剪框，每个像素都恰有一个写入者；另一项回归覆盖四种面板旋转的网格行选取。[两端逐眼读回与图像摘要](partition-stereo-readback.json)

以下在统一构建区中准备独立读回套件。传入按实测校准网格生成的完整双眼 strip 前缀；在套件目录执行后两条，MIX 使用 ubwc，宿主使用 local。比较 panel.rgba 与 reference.rgba，再将输入替换为 camera-only-surfaces 复核窗口实际贡献。

```sh
python3 prepare-camera-readback.py "$XR_SHELL" "$OPTICS_KIT" "$CAMERA_KIT"
./panel partition . "$PANEL_MESH" surfaces panel.rgba ubwc scene -
./panel layers . "$PANEL_MESH" surfaces reference.rgba ubwc scene -
```

构建与光学套件沿用 Phase 4 复现命令。隔离桌面使用实际的 1600×900 Files，混排使用独立的投影客户端。以下参数在隔离 profile 内执行，环境变量指向本次会话自己的端点、配置与输出文件。[构建、场景配方和追踪摘要工具](../README.md#复现)

```sh
xr-shell-direct --validation --desktop-socket "$SCENE_SOCKET" --single-window --qsp1-config "$QSP1_CONFIG" --theme-control "$THEME_SOCKET"
projection-depth --depth-alpha-sustained
xr-files --window "$FILES_DIR"
```

MIX 原 XR、跟踪和启动服务均已恢复，清除试验暂存后再次取得首包头姿。[设备交还回执](mix-handoff.json) · [热构建区、根盘与仓库隔离](storage.json)
