# L5 Phase 1 独立验证

## 快慢平面

在 MIX 隔离原生桌面，按在线 CPU 的 capacity 生成 systemd 单元。跟踪、直显和 Wayland 使用核 4–7，认知工作进程使用核 0–3。控制组实读 CPU 配额 150%、memory.high 384 MiB、pids.max 64。四个忙循环在 12.00 秒内实际使用 18.00 CPU 秒，120 个配额周期均出现节流。认知进程打开真实私有标定和原始相机目录，两次均收到 EACCES。[实机控制组读数和退出盘点](mix-slices.json)

| 72 Hz 呈现区间 | 已确认 / 记录帧数 | latch P99 |
| --- | ---: | ---: |
| 未施压 | 720 / 720 | 14.182 ms |
| 认知进程满配额运行 | 865 / 865 | 14.084 ms |
| 连续 SIGKILL | 147 / 147 | 14.162 ms |
| 恢复 | 432 / 432 | 14.125 ms |

四段都没有超过 1.5 个显示周期的相邻间隔。六次强杀后，工作进程 cgroup 和相应运行目录均已释放。真实桌面微件的所有权与断连后回收仍待接入。[逐帧时间与呈现回执](mix-slice-frames.csv.gz)

安装候选单元模板到隔离 profile 后，使用以下命令生成服务 drop-in。传入独立跟踪单元、直显单元和设备 profile 中现有的两处私有目录，输出须为新目录。部署到临时 systemd 单元路径后，分别读取服务的 ControlGroup 与 cgroup v2 的 cpuset.cpus.effective、cpu.max、memory.high、pids.max 和 cpu.stat，以实际计数和呈现 ID 核对结果。

```sh
xr-slice-profile "$OUT" --realtime-service "$TRACKER_SERVICE" --realtime-service "$DIRECT_SERVICE" --private-path "$CAL_DIR" --private-path "$RAW_DIR"
```

## 空间编译器

`lumen/l5-agxrui-bridge` 提供可执行的 Rust 流式编译器。输入复用冻结的七类 AG-XRUI 类型。编译时检查距离、俯仰、角间隙、主题与输入方向，并生成 40 ms 错峰事务。低频场景通道从上次实际发布的值计算 4 px / 20 mm 死区。初次发布后连续输入 100 个相同状态，额外输出为零。确定性对抗测试覆盖 1,000 个输入，其中 900 个获类型化拒绝，另 100 个低对比度请求在可读性校正后通过独立对比度检查。[主机及 ARM64 QEMU 用户态结果](compiler.json)

```sh
RUSTFLAGS='-D warnings' cargo test --workspace --offline --locked
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_RUNNER='qemu-aarch64-static -L /usr/aarch64-linux-gnu' RUSTFLAGS='-D warnings' cargo test -p xr-agxrui-bridge --offline --locked --target aarch64-unknown-linux-gnu
printf '%s\n' '{"type":"AG_XRUI_UNDO","payload":{}}' | xr-agxrui-bridge agent 90
```

现有 shell 的 cognitive_agent 只协商 core.v1 和 topology.v1。接入真实的只读语义订阅、测量静止桌面线程唤醒、执行 WM 事务，以及由物理确认授权的限时单用视觉采样，均有待生产链路验证。L5.3 的 Portal 信号、主题与布局单帧撤销、可信确认卡及物理 Tier 2 令牌仍待验收。
