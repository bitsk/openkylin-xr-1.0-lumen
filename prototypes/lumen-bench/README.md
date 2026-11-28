# lumen-bench

在已运行的 0.x SteamVR 会话中，以明确选定的 GPU 进程、充电器和电池为采样对象。
采集器读取 Linux procfs、sysfs 与已有的 OpenVR 观察器日志，无需创建图形上下文。
从仓根构建 release 二进制，目标目录设在源码树之外。

```sh
export CARGO_TARGET_DIR="$(mktemp -d)"
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc \
  cargo build --release --offline --locked -p lumen-bench --target aarch64-unknown-linux-gnu
```

## 目标环境

在现有 0.x 会话用户环境中运行已安装的 `vr-timing`。该程序需要有效的
`VR_PATHREG_OVERRIDE`、`VR_OVERRIDE`、`VR_CONFIG_PATH` 及其 OpenVR 动态库。
下面的命令使用会话现有的 `compositor_pid`、`shell_pid` 和 `session_file`。
给观察器留出启动、至少两个历史轮询和采集后的排空时间。日志包含姿态，仅放在用户私有目录内。

```sh
umask 077
sample_dir=$(mktemp -d)
history="$sample_dir/history.log"
/usr/lib/aarch64-linux-gnu/xr/debug/tools/vr-timing 60 "$compositor_pid" "$session_file" --history > "$history" &
observer=$!
```

确认观察器在持续产出 `MIX_FRAME_TIMING` 后，用实际测量充电器与系统电池的
sysfs 目录生成输入。A081 上可使用以下配置。其他硬件应按实际电源拓扑选择，
多电池设备列出每块独立系统电池一次。GPU 进程与观察器的 procfs 必须可读。

```sh
jq -n --argjson observer "$observer" --arg log "$history" \
  --argjson compositor "$compositor_pid" --argjson shell "$shell_pid" \
  '{window_seconds:30, gpu_pids:[$compositor,$shell], observer_pid:$observer,
    history_log:$log, measured_charger:"/sys/class/power_supply/pm8150b-charger",
    batteries:["/sys/class/power_supply/pm8150b-battery"]}' > "$sample_dir/config.json"
lumen-bench "$sample_dir/config.json" > "$sample_dir/baseline.json"
```

## 结果语义

- DRM 按设备和 client ID 去重，保存累计 ns 两个端点及实际时间窗换算的 ms/s。每个进程的 FD 与 DMA-BUF FD 单独给出起止计数。计数器回绕、客户集合变化和采集中断均报错。
- 输入功率用充电器实测电压和电流。电池净放电为正，充电为负。按约 1 秒间隔采样并用实际经过时间对功率做梯形积分。
- 帧间隔取 OpenVR 的 `client_interval_ms`，分位数采用 nearest rank。错过 VBlank 取运行时逐帧报告的 `dropped` 之和。窗口按观察器单调时钟的轮询时刻选取，历史帧至少延后 250 ms 发布。该字段描述运行时重复扫描，物理面板发光仍需独立测量。
- CPU 以一个逻辑核为 100%，包含观察器在采集窗口内的 CPU 时间，以及采集器读取、解析与聚合的 CPU 时间。达到 0.5% 即以非零状态退出。仅接受退出码为零的完整 JSON。
