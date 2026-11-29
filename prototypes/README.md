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
export CARGO_TARGET_DIR="$(mktemp -d)"
RUSTFLAGS="-D warnings" cargo test --workspace --offline --locked
```

L1 起需要修改组件时，在仓外从锁定提交建立独立 worktree。以下为
`xr-shell` 示例。先核对仓库的 origin，再执行以下命令。构建产物继续使用外部目录。

```sh
base=$(jq -er '."xr-shell"' prototypes/baseline-commits.json)
work=$(mktemp -d)
git -C ../xr-shell worktree add -b lumen/l1-scene-core "$work/xr-shell" "$base"
```
