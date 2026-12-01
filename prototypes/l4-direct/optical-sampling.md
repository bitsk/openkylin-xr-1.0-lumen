# 直显光学校正、透明叠窗与采样预算

核验对象是 `xr-shell@7038c8beca15152f254bcbaf1331314bbace7107`，ARM64 发布 ELF 的 SHA-256 为 `85f433572b83065f4e07de5afb5d516aa6d3df42dd6f4be5d1a54b4960e18e9e`。逐一按生产 glslang 16.2.0、Vulkan 1.1 和 Cargo 宏重编八个模块，每个 SPIR-V 都通过校验，且与 ELF 的 `.rodata` 中唯一的一份完整字节序列相同。[编译宏、摘要与 ELF 偏移](rgb-optical-spirv.json)

随后发布的 `e1c5eb1dc8fd2f4fd2cab7ec867fcec9129c1ae0` 保留了以上八个模块的全部字节，并为无表面、无全景的区域加入第九个片元模块 `sky.spv`。此模块无描述符、无采样、无循环，只按每色光学边界选取对应的插值天空分量。最终发布 ELF 的 SHA-256 为 `1b4a3f65bd68fc6536a81cc63c51b0ba4858c15bd1a1893fbc4c28c1d41c346b`；在下方复算命令中改用此提交及 `releases/rgb-desktop/xr-shell-direct` 即可核对九个模块。三种主题的空场景整板读回与通用着色器逐字节相同，ARM64 全系统两次独立冷启动通过。[最终 ELF 清单](rgb-sky-spirv.json) · [冷启动日志与双眼天空读回](qemu-desktop.json)

## 三条校正光线

两个顶点程序从 164×164 逐眼校准网格的 `position_red.zw`、`green_blue.xy`、`green_blue.zw` 分别生成红、绿、蓝视线。通用程序插值世界视线，单平面程序插值三组平面命中的齐次分子和分母。每个片元通道使用自己的光学边界、射线或齐次坐标、屏幕导数、UV 和反走样覆盖率。为三色分别求交时，圆柱法线、玻璃高光、场景次序和全景经度也随该通道的命中改变。两个顶点程序的纹理指令均为零。片元的采样图像来自窗口和全景，光学网格插值不读取逐像素畸变 LUT。[光学几何的双眼逐通道读回](rgb-geometry.json)

## 源读取次数

| 片元模块 | 静态采样指令数 | 每条通道光线可执行的取色 |
| --- | ---: | --- |
| `plane-fragment` | 1 | 单平面有效命中后从本窗读取一次。全景为空时可选用这条生产路径。 |
| `window` | 14 | 单纹理窗命中并通过透明覆盖检查后读取一次。通用全景函数保留在模块中，生产路径选择单窗时要求全景为空。 |
| `surfaces`、`ordered` | 各 13 | 沿光线从近到远访问。每个实际窗口读取计一次，最多三次。达三次仍有透射量时以背景收尾；有图像的全景可再读取一次。 |
| `procedural`、`ordered-glass` | 均为 0 | 解析玻璃和程序化天空只做数值计算。 |

`OpSwitch` 的 13 个互斥基本块覆盖 12 个局部窗口描述符和一个全景描述符，每个基本块执行一条 `OpImageSampleExplicitLod … Grad` 并立即返回。多窗每次实际读取后才增加计数。若累计覆盖率达到 0.995 或已完成三次读取，控制流离开图层循环。完全透明且整个滤波足迹都可证为空的 SHM 区域无需取色。窗口项使用预乘线性 source-over，经过抗锯齿的边缘仍按实际覆盖率混合。对于标准 Wayland UNORM 输入，着色器将取出的预乘 sRGB 码值解除 alpha 关联、线性化并再次预乘。单一不透明窗内部正常执行三次窗口纹理操作，各取一个通道。三条光线均依次命中三个半透明窗时，上限是九次窗口纹理操作，有图像的剩余背景还能增加最多三次全景操作。一次各向异性采样内部可能读取多个纹素。以上上限来自已交付 SPIR-V 的控制流，具体像素的运行次数另以插桩画面和 GPU 读回校验。[核验脚本](check-optical-spirv.py)

## 双眼读回

llvmpipe 上分别对平面、半径 2 m 柱面和单平面齐次路径进行了九次 1920×3664 双眼读回，Vulkan validation 均为 0 错误、0 警告。各通道的命中位置与 `Frame::project` 比对，最大误差低于 0.017 个源像素。轮廓分歧沿用已有 0.5 源像素上限。两种生产片元程序另用白色天空和两张预乘纯黑窗口测透明阈值。两眼均在 alpha=253/255 时读到 sRGB 码值 22，在 254/255 时读到 0。三种主题下，单平面路径与通用单窗逐片元大气计算的 8 位 sRGB 通道差 P99 均为 0。个别像素最大相差 54 码值，逐眼统计见记录。[几何读回](rgb-geometry.json) · [单窗阈值、主题与完整差分统计](rgb-plane-sampling.json)

复算使用 GNU `readelf`、`spirv-dis`、`spirv-val` 和记录中的 glslang。在干净的指定提交中，按 L4 离线方式生成 ARM64 产物后，从该次 Cargo build 输出选取包含八个模块的目录。

```sh
rev=7038c8beca15152f254bcbaf1331314bbace7107
python3 check-optical-spirv.py "$SHELL_TREE" "$SPIRV_OUTPUT_DIR" \
  "$LUMEN_BUILD_ROOT/l4-direct/releases/rgb-wayland/xr-shell-direct" \
  --compiler "$LUMEN_BUILD_ROOT/host/bin/glslangValidator" --revision "$rev"
check-panel-geometry "$SHELL_TREE" "$MIX_MESH_PREFIX"
for theme in qingkong liuxia xingye; do
    python3 check-plane-sampling.py "$SHELL_TREE" "$MIX_MESH_PREFIX" --preset "$theme"
done
```

早期 `7bfb614` 的共同绿色 UV 版本可从协调仓 `69b5362` 复算。其规则和原始结果保存在历史记录中。[共同 UV 版 ELF 清单](optical-spirv.json) · [共同 UV 版色差](chromatic-mix.json)
