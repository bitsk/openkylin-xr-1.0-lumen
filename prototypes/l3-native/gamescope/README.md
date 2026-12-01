# VR700 Gamescope 主进程退出验收

候选固定到 Gamescope 提交 `b10133a7fa61a850a86ec572168d25d56f54373a`，ARM64 SHA256 为 `c9bc6445cd0b59343a396530e06365fedcf5212f624f3412ce05d9507e255865`，GNU Build ID 为 `2b7e837e26ecca03ba8e5ce620b844ec2974b7a1`。在 VR700 已运行 openKylin 时使用独立 native desktop profile，先确认原系统的 XR 服务、真实双眼、跟踪与前台应用。已有其他应用占用时保留其前台。

1. 把经过哈希核对的 ARM64 产物和采集脚本放入 root 所有的私有运行目录。在试验用 **graphics-only** systemd 单元中，以 `BindReadOnlyPaths` 将候选文件映射到该 profile 实际选择的 Gamescope 路径。为单元增加 `ExecStopPost=+/usr/bin/python3 /run/lumen-test/gamescope-wait.py record /run/lumen-test/waits.ndjson`。文件和父目录仅允许运行该测量的管理员写入。每次新尝试使用新的空记录目录。
2. 在同一隔离 native 桌面打开 Files 并确认真 DMA-BUF 提交。关闭 Files，盘点 shell、provider 与 runtime 的 FD、DMA-BUF、SHM snapshot，启动实交左右眼的 OpenVR scene。游戏运行中执行 `python3 gamescope-wait.py sample "$GRAPHICS_UNIT" "$EXPECTED_SHA256" "$OUT/live.ndjson"`。这里的 `OUT` 与单元退出记录所在目录相同。
3. 等待游戏结束、原生桌面再次就绪，保存左右眼提交、游戏进程退出码、`shutdown.json`、跟踪所有者和原 Gamescope PID 已消失的观测。把上述操作连续执行五轮。收集运行时与客户端各自的 validation 计数与退出日志。
4. 执行 `python3 gamescope-wait.py verify "$EXPECTED_SHA256" "$OUT/live.ndjson" "$OUT/waits.ndjson"`。程序按 PID 1 的 invocation ID 配对活体 ELF 与退出记录并保存原始 signal/退出码。报告中的 `live_fds` 是图形服务存活时的快照。关闭 Files 后 FD 能否回到基线，以及候选退出后 FD 是否释放，需要分别核对第 2、3 步的记录。
5. 停止候选、移除它的临时 unit drop-in，在同一台设备恢复原 XR 桌面，复核原服务、双眼就绪与头追。私有运行目录和传输监听在证据取回后清理。

MIX 试验按运行者分别留存 Gamescope 的 `gamescope-stdout.log`、SteamVR 的 `server-stdout.log` 与其轮替、`vrcompositor.txt`、`vrserver.txt` 和 PID 1 的主进程退出状态。跨流可能重复的 Vulkan 消息保留各自的来源与文件摘要。修复版候选在 MIX 单元内使用只读挂载的 pixman 0.46.4，库的 SHA-256 和退出次序见[实机回执](../mix-gamescope-handoff.json)。
