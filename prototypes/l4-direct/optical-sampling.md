# 直显光学校正与窗口采样

核验对象是 `xr-shell@7bfb614baf7a3f24676ab3c6e50ca427d74066dd` 的 ARM64 发布产物。glslang 16.2.0 以 `-V --target-env vulkan1.1` 和 `build.rs` 的逐模块宏重编出八个字节相同的模块。每个模块均通过 `spirv-val` 并在已交付 ELF 的 `.rodata` 中找到唯一的完整副本。ELF SHA-256 为 `f10e22da4f5e41166bc8588975fbcd3236a2bf73efd815a892873fe359a2f435`。[编译宏、模块摘要与 ELF 偏移](optical-spirv.json)

两条顶点路径都读取逐眼校准网格的两个四分量顶点属性。通用路径从 `position_red.zw`、`green_blue.xy`、`green_blue.zw` 分别取 R、G、B 的光学坐标，用该眼 FOV 与旋转生成三条世界视线，由硬件插值传入片元。窗口求交和取色共用绿色视线，解析玻璃可用三条视线计算高光。无玻璃单平面路径在顶点用绿色视线与平面求齐次 UV，插值分子、分母后在片元相除。两个顶点模块图像采样指令均为零。片元可读的图像只来自窗口或独立全景，两条路径逐像素畸变 LUT 读取均为零。[共同 UV 色差实测](chromatic-mix.json)

| 片元模块 | 模块内静态采样指令数 | 一个片元实际可走的颜色读取路径 |
| --- | ---: | --- |
| `plane-fragment` | 1 | 光学边界和窗口裁剪通过后，从该窗口取一次 RGB。使用齐次坐标的屏幕导数按商法则计算梯度。 |
| `window` | 14 | 单一纹理窗口命中后从第 0 个描述符读取一次。发布代码选择此专用管线时要求全景为空，模块中通用全景函数包含的 13 条静态指令在该选择下不会取色。 |
| `surfaces`、`ordered` | 各 13 | 最近深度扫描或经认证的前后顺序选择一个窗口。每次调用描述符选择函数只进入一个分支。剩余透明度需要背景且全景权重大于零时，还可独立取一次全景。 |
| `procedural`、`ordered-glass` | 均为 0 | 程序化天空与解析玻璃使用数值计算。 |

独立的 13 个描述符分支服务于最多 12 个局部窗口候选和一个全景。最终 SPIR-V 的 `OpSwitch` 中每个目标基本块恰有一条 `OpImageSampleExplicitLod … Grad`，执行后立即返回。多窗循环里，已证明全透明的覆盖可以跳过。实际窗口读取后，同一基本块将 `sampled_window` 置真，后续迭代遇到纹理候选直接继续循环。通用窗口 UV 的梯度来自绿色视线的屏幕导数与命中面切平面。这样每次片元执行最多读取一个窗口，加上全景最多两次着色器纹理操作。过滤器可以在一次操作内部读取多个纹素，物理内存访问次数取决于过滤和缓存。这项核验依据最终字节码的控制流；真机每帧图形通道另有 Turnip 跟踪。[共面透明块及后窗限制](scene-inputs.md) · [Turnip 单通道证据](mix-t6-trace.json)

复算需要 Python、GNU `readelf`、`spirv-dis`、`spirv-val` 和锁定的 glslang。将 SPIRV-Tools 加入 `PATH`，在干净的指定提交按 L4 离线方式构建。以下命令在该次 ARM64 构建的 Cargo target 中选取八个模块，并与交付 ELF 比对。[核验脚本](check-optical-spirv.py)

```sh
set -- "$CARGO_TARGET_DIR"/aarch64-unknown-linux-gnu/release/build/vultra-backend-direct-*/out/mesh.spv
test "$#" -eq 1 || exit 1
python3 check-optical-spirv.py "$SHELL_TREE" "$(dirname "$1")" \
  "$LUMEN_BUILD_ROOT/l4-direct/releases/verified/xr-shell-direct" \
  --compiler "$LUMEN_BUILD_ROOT/host/bin/glslangValidator"
```
