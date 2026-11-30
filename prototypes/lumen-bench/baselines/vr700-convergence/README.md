# VR700 单窗与 DMA-BUF 实机记录

[第二批 A→B→A](repeat/single-window-bench.json) 的六个采样窗口均成功。全投影 A1、单 Quad B、全投影 A2 每段各运行一次 15 秒静窗、一次 60 秒协议移窗。三次移窗均提交 97 条位置更新，客户端 SHM 提交计数始终为 1。GPU 上下温区有实测数据，三段温度不同。真人转头、实际抓握、匹配热稳态及佩戴验收仍待测。B 关闭后 Shell 总 FD 从 72 增至 93，快照 FD 为 0。A1/B/A2 的 Vulkan 验证错误分别为 21/45/21，警告均为 0。

[第一批](first/single-window-bench.json) 保留全部观察器原始帧。A1 静窗采集中发生 DRM FD 并发关闭，该窗只有观察器记录，探针汇总缺失。其余五窗成功。两个汇总分别标注 Shell、窗口服务与探针修复版本。

每窗的 `*-frames.ndjson.gz` 保存轮询时刻、帧号、运行时时刻、帧间隔和丢帧数。`*-gpu-temp.json.gz` 保存相对秒数与 GPU 温度（毫摄氏度）。`drm_clients` 与 `gpu_clients_ms_per_s` 按相同下标对应。共享的 DRM client 只统计一次。同一窗口对象还记录功率、探针 CPU 开销、DRM 积分时长与帧轮询边界。

## 从原始帧复核分位数

在本目录运行。每个成功窗口取采集起止间的完整轮询批，按 nearest rank 汇总。

```sh
python3 - <<'PY'
import gzip, json
from pathlib import Path

for group in ('first', 'repeat'):
    root = Path(group)
    for arm in json.loads((root/'single-window-bench.json').read_text())['runs']:
        for name, sample in arm['samples'].items():
            if sample['probe_exit']:
                print(arm['arm'], name, sample['probe_error'])
                continue
            start, end = sample['bench_window_mono_s']
            path = root / f"{arm['arm']}-{name}-frames.ndjson.gz"
            with gzip.open(path, 'rt') as stream:
                rows = [r for line in stream for batch in [json.loads(line)]
                        if start <= batch['poll_mono_s'] <= end for r in batch['frames']]
            intervals = sorted(row[2] for row in rows)
            n = len(intervals)
            values = [intervals[(n * q + 99) // 100 - 1] for q in (50, 95, 99)]
            saved = sample['frames']
            assert n == saved['count'] and sum(row[3] for row in rows) == saved['runtime_missed_vblanks']
            assert all(abs(v - saved[f'p{q}_ms']) < 1e-9 for q, v in zip((50, 95, 99), values))
            print(arm['arm'], name, n, *values)
PY
```

## 实机采集入口

在 XR 会话用户的隔离前台中运行候选程序，沿用会话的 OpenXR、OpenVR 和 Vulkan 验证层设置。将已构建的 ARM64 候选加入 `PATH`，每段指定独立的可写目录 `RUN` 和 Wayland socket 名 `WL`。每段测试时基线 Shell 已交还前台。候选继承独立的状态与配置目录，控制器采用通用外观。结束后将前台归还基线。静窗探针使用 `wayland-client` 0.31.15 的 `examples/simple_window.rs`，实测 ARM64 文件的 SHA-256 为 `7b9469219d44ca64c158c0e28762ec56ddee9df027b041554c75bdcf7653f0d7`。

```sh
# ARM 依次取 projection、quad、projection。SOCK 为候选的唯一组件 socket。
SOCK="$RUN/shell.sock"
xr-shell --components --validation --single-window="$ARM" --component-socket "$SOCK" \
  --capture-dir "$RUN" --seconds 94 > "$RUN/shell.log" 2>&1 &
timeout 20 sh -ec 'until test -S "$1"; do sleep 0.1; done' sh "$SOCK"
xr-window-server --socket-name "$WL" --shell-socket "$SOCK" > "$RUN/wayland.log" 2>&1 &
timeout 20 sh -ec 'until test -S "$1"; do sleep 0.1; done' sh "$XDG_RUNTIME_DIR/$WL"
WAYLAND_DISPLAY="$WL" qemu-static-window > "$RUN/client.log" 2>&1 &
timeout 12 sh -ec '
  while :; do
    xr-shellctl --socket "$1" --request GetSnapshot > "$2"
    if jq -e ".payload.windows | length == 1" "$2"; then break; fi
    sleep 0.1
  done' sh "$SOCK" "$RUN/mapped.json"
```

窗口完成映射后，从 `mapped.json` 的 `payload.windows[0]` 取 `surface_id` 和 `window_server_generation`。每个采集窗启动独立 `lumen-timing` 观察器与 `lumen-bench` 采集器，见 [lumen-bench 采集配置](../../README.md)。`window_seconds` 依次取 15 和 60，`gpu_pids` 依次填候选 Shell、vrcompositor 及 Gamescope 服务的实际进程号。逐样点记录两个 GPU 温区，输入功率与电池净功率由运行中的探针同步采样。

```sh
# 仅在 60 秒采集的同时运行。SOCK 和 RUN 通过 argv 传入。
python3 - "$SOCK" "$RUN/mapped.json" <<'PY'
import json, math, subprocess, sys, time
sock, snapshot = sys.argv[1:]
with open(snapshot) as f:
    w = json.load(f)['payload']['windows'][0]
key = {k: w[k] for k in ('surface_id', 'window_server_generation')}
start = time.monotonic()
i = 0
while time.monotonic() - start < 60:
    body = dict(key, intent='move', position_m=[0.25*math.sin(i*0.45), 1.4, -1.7])
    subprocess.run(['xr-shellctl', '--socket', sock, '--request', 'WindowIntent',
                    '--payload', json.dumps(body)], check=True)
    i += 1
    time.sleep(0.6)
PY
```

在移动前后和关闭后分别取 `GetSnapshot`。关闭使用相同窗口键及 `WindowIntent` 的 `{"intent":"close"}`。从 Shell 的 `summary.json` 读取实际投影帧、原生 Quad 帧和纹理更新数，在窗口映射前和关闭后记录双方的总 FD、快照 FD。

## 生产链与 Cinema

- [VR700 DMA-BUF 打开、缩放、关闭](chain-session.json) 使用进程私有 XDG 目录。[首次 DMA-BUF 实测](chain-final.json) 保留了较早的 Files 候选。启动同一对 Shell 和窗口服务，在已创建的独占私有 `PROFILE/xr-desktop` 内用 `ln -s "$SOCK" "$PROFILE/xr-desktop/shell.sock"` 关联候选 socket。运行 `XDG_RUNTIME_DIR="$PROFILE" WAYLAND_DISPLAY="$XDG_RUNTIME_DIR/$WL" WAYLAND_DEBUG=client xr-files --window "$EMPTY_DIR"`，提交带窗口键、`intent=resize`、`width=840`、`height=560` 的 `WindowIntent`，等到快照的尺寸更新，再发送 `close`。逐项比对 `XR_DMABUF_IMPORT`、Wayland acquire/release 点位、服务端 release 总数和关闭后的 FD。
- [场景与弹窗](scene-readiness.json) 运行 `xr-shell --components --validation --debug-input`，以同一组件 socket 连接 `xr-dock --socket "$SOCK"` 与 `xr-system-ui run --socket "$SOCK"`。从 `GetSnapshot` 取出对应 component ID，依次用 `xr-shellctl --socket "$SOCK" --click "$DOCK_ID" launcher` 和 `xr-shellctl --socket "$SOCK" --click "$UI_ID" keyboard-toggle` 展开两者。向 capture 目录的 `capture.request` 写入采集标签即可保存左右眼交换链图像。公开记录含 SHA-256 和端点节点数。
- [Cinema 硬解与控制](cinema-sdr.json) 使用 H.264 1280×720、SMPTE170M 输入。运行 `VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation xr-cinema --library "$MEDIA" "$MEDIA/smpte170m.mp4"`。连接运行目录内的 `xr-cinema/control.sock`，发送逐行 JSON，如 `{"protocol":"xr-app-control.v1","id":1,"command":{"op":"status"}}`。等待实际解码至少 16 帧，依次发送 `pause`、`{"op":"seek","seconds":0.5}`、`play` 和 `quit`，核对暂停点、恢复后的进度、退出状态和 socket 清理。[同一设备的 Vulkan 错误对照](cinema-vuid-comparison.json) 保留了单 Quad、投影与 Cinema 的差别。同设备的独立色卡试验通过实际硬解与 GPU 渲染后读回两眼中心各 8 × 8 像素，validation 0/0。实际 XR 会话的退出仍报 39/0，两次完整播放后常驻运行时的 FD 清点另行归档。[色卡](cinema-color.json) · [退出 FD](cinema-fds.json)。

## 十分钟窗口压力与退出

在同一个 shell 和窗口服务会话中，打开 Files，缩放至 840 × 560，经 `xr-app-control.v1` 交替选择 `treemap3d`、`workbench`，关闭窗口并记录双方 FD，再打开下一轮。16 轮共 623.042 秒。每轮记录实际导入、Wayland acquire/release 点与关闭后的 FD。可用下面的命令比对生产端提交和消费端归还总数。[逐轮记录](soak.json) · [原始导入行](soak-imports.tsv.gz)

```sh
jq '{cycles: (.cycles | length), imports: .real_imports,
     acquire: ([.cycles[].acquire] | add), release: ([.cycles[].release] | add),
     shm_pools: ([.cycles[].create_shm_pool] | add),
     close_fds: ([.cycles[].close_fds] | unique)}' soak.json
gzip -dc soak-imports.tsv.gz | awk 'NR>1 { n++; if ($1<=0) bad++ } END { print n, bad+0 }'
```

原目标程序的三轮 Quad 关窗与释放专用交换链后的同设备结果可逐类对照。后者每次窗口服务恢复基线，shell 保留 15 个 SteamVR 命名共享内存 FD。[旧版](quad-fds.json) · [修复版](quad-retire.json)

VR700 的 GLX 窗口使用 Zink/Turnip 直绘。在 512 × 320 时 60 帧成功，第一次 `XResizeWindow` 到 640 × 420 后缺少 acquire 点。复现需要包含尺寸变化。[目标包与实测](x11-glx.json)

实机原始会话包位于私有构建盘的 `$LUMEN_BUILD_ROOT/device-acceptance/raw/`。六窗数据对应 `repeat-a1.tgz`、`repeat-b.tgz`、`repeat-a2.tgz`，压力采样为 `soak.tgz`，GLX 为 `x11-glx.tgz`，Cinema 解码与退出为 `cinema-sdr.tgz`、`cinema-fds.tgz`。公开数据保留了计数、类别和复核所需的逐帧或逐提交记录。

## V4L2 色卡的逐眼像素读回

在 Cinema 的 `d321d9dc3f5aa3642e7e977c67436403a8ebe46e` 运行色卡生成器。它将两块已知的 YCbCr 码值编码成 H.264，再以独立软件解码器逐字节核对全部 24 帧。中心取样的上下界从 BT.601 窄范围、SMPTE170M 逆传递、D65 原色变换和 sRGB 量化推导。把生成的 MP4 与同一提交的 ARM64 测试 ELF 放入设备上的同一个目录。

```sh
# 在构建主机上从 Cinema 工作树执行，Cargo 使用外部磁盘上的统一缓存。
python3 tests/make_nv12_chart.py smpte170m-two-patches.mp4
cargo --config "$LUMEN_BUILD_ROOT/vendor.toml" test --no-run --locked --offline \
  --target aarch64-unknown-linux-gnu

# 在实机文件所在的目录执行。cinema-color-tests 为上一步产生的 Rust 测试二进制。
XR_CINEMA_AUDIO_SINK=fakesink VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation \
  ./cinema-color-tests --ignored --exact renderer::readback::decoded_smpte170m_pixels --nocapture
```
