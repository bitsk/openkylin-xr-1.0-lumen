# Lumen 1.0 独立原型与基准沙箱 (`prototypes/`)

本目录用于存放 `L0` 阶段与现有 0.x 仓库解耦的独立契约与探针工程：

- `lumen-bench/`（任务 `L0.2`）：无侵入式 DRM GPU 时间、整机功率、帧间隔分位数（P50/P95/P99）与句柄泄漏采集工具。
- `scene-contract/`（任务 `L0.3`）：`CompositorBackend` Trait、平面/柱面共享解析几何求交、临界阻尼球面测地线插值器与 `SpatialUndoStack` 纯算法验证 crate。
- `ag-xrui-schema/`（任务 `L0.4`）：`AG-XRUI v0.1` 与 `xr-aether/1.0` JSON Schema、关系型空间约束求解器，以及 `aether-compiler`（OKLCH / APCA `Lc >= 75` 实时主题对比度硬钳位与零脏底膜校验器）。

所有原型须支持 `--offline --locked` 纯离线测试，不得依赖或修改宿主会话的运行态配置。

## 锁定起点与外部构建

从 Lumen 仓根执行。基准清单来自 `xr-image-tools` 提交
`02603364c630e0d8cf154a3c833ecd8468719625` 的组件锁，
文件 SHA-256 为 `8f3e6f43056cadd217f5c58b13f5f84a89c382fdb0905498488d44a1cd10923c`。
以下命令从该提交重建 20 项冻结清单。后续 Alpha 更新单独比对。

```sh
git -C ../xr-image-tools show 02603364c630e0d8cf154a3c833ecd8468719625:components.lock.json |
  jq -S '.components | map_values(.commit)' |
  diff - prototypes/baseline-commits.json
```

## L1/L2 离线构建入口与热区复用规范

`LUMEN_BUILD_ROOT` 必须指向高速本地 NVMe 磁盘上的唯一热构建目录（**严禁指向机械/氦气冷归档盘或 `/tmp` tmpfs**）。所有工作树共用同一套 `vendor/`、`cargo-home/`、唯一 `target/` 与单份只读共享 QEMU 底镜像；严禁按实验复制独立 `target/` 或整份 QEMU 根盘。每轮实验摘要入仓后立即删除本轮临时诊断目录，将 `$LUMEN_BUILD_ROOT` 常态占用控制在 `<= 20 GiB`。发行版交叉工具链、sysroot、宿主着色器编译器以及各组件的 Git 提交另行锁定。

```sh
: "${LUMEN_BUILD_ROOT:?set the external disk build directory}"
export CARGO_HOME="$LUMEN_BUILD_ROOT/cargo-home"
export CARGO_TARGET_DIR="$LUMEN_BUILD_ROOT/target"
export RUSTFLAGS="-D warnings"
export GLSLANG_VALIDATOR="$LUMEN_BUILD_ROOT/host/bin/glslangValidator"
export PATH="$LUMEN_BUILD_ROOT/host/bin:$PATH"
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc
cargo test --workspace --offline --locked
cargo build --workspace --offline --locked --target aarch64-unknown-linux-gnu
```

组件工作树位于 `$HOME/.codex/worktrees` 下。L1 shell 旁的 `../xr-spatial-kit` 使用 ROADMAP 中的 `locked_dependency`。合流后的 Wayland 和 Files 均使用相邻的 `../xr-shell/{protocols,component-ipc}`，提交与 L1 合流 shell 一致。重建 L2 合流前的基线时，Wayland 和 Files 的 `../xr-shell/protocols` 取自 L2 的 `readonly_protocol_input`。二者同名的 0.2.0 包在不同提交有不同源码。Cinema 的 SDK 由其 Cargo.lock 中的 Git revision 锁定。

构建生产 Wayland 前，在其工作树旁从原始 Smithay crate 展开固定的补丁输入。将压缩包与 vendor 快照一同转移，可从空 Cargo 缓存离线重建。脚本核验原始归档 SHA-256，并按顺序应用工作树中的两份补丁。目标目录应为首次展开的位置。

```sh
: "${SMITHAY_CRATE:?set path to the locked smithay-0.7.0.crate}"
(cd "$LUMEN_WAYLAND" && tools/prepare-smithay "$SMITHAY_CRATE" ../smithay-0.7.0)
```

在已备齐依赖的主机上，从 Lumen 仓根生成可转移的 vendor 快照。以下四个变量指向对应分支的外部组件工作树。`cargo-home` 缓存 crates.io 索引、校验过的 crate 压缩包与锁定的 SDK Git 对象。`vendor.toml` 同时配置 registry 与 Git 源替换，其中的目录值随快照的安装位置调整。

```sh
cargo vendor --offline --locked --versioned-dirs \
  --sync "$LUMEN_SHELL/Cargo.toml" --sync "$LUMEN_WAYLAND/Cargo.toml" \
  --sync "$LUMEN_FILES/Cargo.toml" --sync "$LUMEN_CINEMA/Cargo.toml" \
  "$LUMEN_BUILD_ROOT/vendor" > "$LUMEN_BUILD_ROOT/vendor.toml"

cargo --config "$LUMEN_BUILD_ROOT/vendor.toml" test --workspace --locked --offline
```

在组件目录执行相同的 Cargo 命令。Wayland、Files、Cinema 的交叉链接还需要各自已锁定的目标开发库。调用 shell 和 Wayland 的 Debian 构建配方时，传入 `XR_CARGO_TARGET_DIR="$CARGO_TARGET_DIR"`、`XR_CARGO_CONFIG="$LUMEN_BUILD_ROOT/vendor.toml"` 与 `XR_CARGO_TARGET=aarch64-unknown-linux-gnu`。预先按目标 sysroot 配好交叉链接器、pkg-config 和 C++ 编译器。Debian 的 target/release 仅暂存待安装产物。编译产物与 vendor 都留在磁盘构建目录。

从冻结基线新建组件分支时，使用仓外持久路径；已有分支直接复用对应工作树。

```sh
base=$(jq -er '."xr-shell"' prototypes/baseline-commits.json)
work="$HOME/.codex/worktrees/lumen-l1-scene-core"
git -C ../xr-shell worktree add -b lumen/l1-scene-core "$work/xr-shell" "$base"
```

## QEMU 单窗验证

使用 AArch64 系统来宾、Weston headless（Pixman，640 × 360）、模拟 Monado 的 Wayland 输出、Mesa llvmpipe 与 Khronos validation。客户端为 vendor 中 `wayland-client-0.31.15/examples/simple_window.rs`，以 `wayland-protocols 0.32.13` 的 client 特性和 `tempfile 3.27.0` 锁定编译。每个区段单独启动 shell、窗口服务和客户端；投影使用 `--single-window=projection`，B 使用 `--single-window=quad`，均传 `--components --validation --view-scale 0.1`。

从 `GetSnapshot` 取得已映射窗口的 generation 与 surface ID，经 `WindowIntent move` 移窗，核对前后位姿和 SHM 提交数，再发送 `close` 等待客户端退出。比对两个进程关闭前后的 `xr-shm-snapshot` FD 计数，并检查 shell 退出报告的实际投影、Quad 帧数与 validation 计数。[来宾串口字段](qemu/single-window-arm64.log)。

局部 SHM 验证使用相同 Wayland 客户端与投影配置，并启用已有的 `XR_UI_PROFILE=1`。首帧 320 × 240 的图集完成初始化后，客户端在已释放的 ARGB 缓冲中分别改写矩形 `[4,6,3,2]` 和 `[50,70,5,2]`，按相同坐标调用两次 `wl_surface.damage` 后提交。下一次 release 后重新附着同一缓冲，空 damage 提交。核对三次客户端 release、两份服务端快照、局部 staging 64 字节，以及移窗前后的提交计数。初版的两条焦点拒绝与修复后的两条在途输入取消分别归档。修复后协议错误为零。[早期记录](qemu/shm-damage-arm64.log) · [生产紧凑协议](qemu/packed-shm-arm64.log)。

VR700 的两轮投影与单 Quad、原生 Files 零拷贝与影院硬解另附实机记录。[VR700 实机复现与采样](lumen-bench/baselines/vr700-convergence/README.md)。

## L4 直显复验

MIX 的生产路径、锁定 ARM64 分包、宿主及 QEMU 双眼回读、单通道追踪、逐帧资源记录与 L3/L4 同机对照见 [Vultra-Direct](l4-direct/README.md)。
