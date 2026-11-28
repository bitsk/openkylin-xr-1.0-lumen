# Lumen 1.0 独立原型与基准沙箱 (`prototypes/`)

本目录用于存放 `L0` 阶段与现有 0.x 仓库解耦的独立契约与探针工程：

- `lumen-bench/`（任务 `L0.2`）：无侵入式 DRM GPU 时间、整机功率、帧间隔分位数（P50/P95/P99）与句柄泄漏采集工具。
- `scene-contract/`（任务 `L0.3`）：`CompositorBackend` Trait、平面/柱面共享解析几何求交、临界阻尼球面测地线插值器与 `SpatialUndoStack` 纯算法验证 crate。
- `ag-xrui-schema/`（任务 `L0.4`）：`AG-XRUI v0.1` 与 `xr-aether/1.0` JSON Schema、关系型空间约束求解器，以及 `aether-compiler`（OKLCH / APCA `Lc >= 75` 实时主题对比度硬钳位与零脏底膜校验器）。

所有原型须支持 `--offline --locked` 纯离线测试，不得依赖或修改宿主会话的运行态配置。
