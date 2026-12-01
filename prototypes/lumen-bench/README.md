# lumen-bench

在已运行的 Alpha 桌面中，`lumen-bench` 读取指定进程的 DRM 计数器、充电器与电池。`lumen-timing` 以 OpenVR 后台应用身份从同一会话读取已提交的帧历史。两者均无需打开相机或创建图形上下文。

## 离线构建

在仓根执行。指定目标发行版的 OpenVR SDK 头文件目录以及含目标架构 `libopenvr_api.so` 的目录。构建产物放在源码树外。

```sh
export CARGO_TARGET_DIR="${LUMEN_BUILD_ROOT:?}/target"
export RUSTFLAGS="-D warnings"
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc \
  cargo --config "$LUMEN_BUILD_ROOT/vendor.toml" build --release --offline --locked -p lumen-bench --target aarch64-unknown-linux-gnu
aarch64-linux-gnu-g++ -std=c++17 -O2 -Wall -Wextra -Werror \
  -isystem "$OPENVR_INCLUDE" prototypes/lumen-bench/lumen-timing.cpp \
  -L"$OPENVR_LIB" -lopenvr_api -o "$CARGO_TARGET_DIR/lumen-timing"
```

## 采集一个固定窗口

将两个二进制放到目标机可执行路径。以当前 XR 会话用户在原有的 `VR_PATHREG_OVERRIDE`、`VR_OVERRIDE`、`VR_CONFIG_PATH` 环境中启动观察器。观察器每 100 ms 读取一次历史，按轮询批量写出帧号、运行时刻、客户端帧间隔与掉帧数。先确认日志中已有非空帧批次。

```sh
umask 077
sample_dir=$(mktemp -d)
history="$sample_dir/frames.ndjson"
LD_LIBRARY_PATH="$VR_OVERRIDE/bin/linuxarm64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
  lumen-timing > "$history" &
observer=$!
trap 'kill "$observer"; wait "$observer"' EXIT
```

选取当前会话的 GPU 进程和真实电源节点。以能读取这些进程 fdinfo 和观察器 stdout 的权限运行采集器。多电池设备列出每块独立系统电池一次。只有采集器成功退出才发布结果。

```sh
jq -n --argjson observer "$observer" --arg log "$history" \
  --argjson compositor "$compositor_pid" --argjson shell "$shell_pid" \
  --argjson gamescope "$gamescope_pid" \
  '{window_seconds:30, gpu_pids:[$compositor,$shell,$gamescope], observer_pid:$observer,
    history_log:$log, measured_charger:"/sys/class/power_supply/pm8150b-charger",
    batteries:["/sys/class/power_supply/pm8150b-battery"]}' > "$sample_dir/config.json"
lumen-bench "$sample_dir/config.json" > "$sample_dir/output.tmp" &&
  mv "$sample_dir/output.tmp" "$sample_dir/baseline.json"
```

## 结果语义

- DRM 按设备与 client ID 去重。保存累计纳秒的两端读数与按实际时长计算的 GPU ms/s，并为每个进程保存 FD 和 DMA-BUF FD 起止计数。计数器回绕、客户集合变化或进程更换会使采集失败。
- 分离的 MSM DPU 显示节点按 fdinfo 驱动名 `msm-kms`、sysfs 驱动 `msm_dpu` 和该设备没有注册 render node 识别。每个进程的 `display_only_clients` 列出其显示设备和 client ID，GPU 计时仍要求对应的渲染客户给出累计纳秒。
- 在仅采整机电池净功率的窗口中，配置须显式写入 `"measured_charger": null`，输出的 `mean_input_w` 为 `null`。指定外部实测节点后，如在线节点电压无效，整窗报错。
- 输入功率用充电器实测电压和电流。电池净放电为正，充电为负。按约 1 秒间隔取样，用实际经过时间做梯形积分。
- 帧按观察器单调时钟的轮询时刻归入窗口。运行时历史至少成熟 250 ms 才读取。帧号须连续、运行时时刻须递增，窗口边界及轮询间隙均检查覆盖。分位数取 OpenVR 客户端帧间隔的 nearest rank。错过 VBlank 取运行时逐帧报告的 dropped 之和；面板光学时序需独立测量。
- CPU 以一个逻辑核为 100%，计入窗口内观察器的进程 CPU 时间，以及采集器自身运行至聚合完成时的 CPU 时间。合计达到 0.5% 即拒绝该窗口。

## 原生运行时资源采集

原生 Monado 会话使用显式资源采集入口。将配置中的 `observer_pid` 设为
`0`、`history_log` 设为空字符串，`gpu_pids` 指定同一会话中的
Shell、Monado compositor 与实际窗口生产者。

```sh
lumen-bench --resources-only native-resources.json
```

GPU 的 DRM client 积分、功率积分和探针 CPU 门槛沿用原算法。此模式输出
`collection_scope=resources`、`frames=null`。同时归档原生 Monado
`XRT_METRICS_FILE` 或 Shell 的逐帧 timeline，记录该帧源与采集起止时刻。
显示端漏 VBlank 没有实测时保留未知。
