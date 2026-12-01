# 三色独立光线、窗口预乘与面板读回

每个 1920 × 3664 面板片元分别沿校准网格的 R、G、B 视线求交。十四组场景分别覆盖单一不透明窗、前景解析玻璃、两层和三层半透明、单层或累计不透明度达到 0.995、三次采样后仍有第四层、交叉平面、共面稳定顺序、已知全透明的共享内存源、部分透明的 Wayland 输入、原生线性预乘输入和带条纹的细节。全景在第 12 个描述符，命中单独计数。[当前实测汇总](rgb-alpha-readback.json)

每个用例绘制两次。第一次使用生产片元模块。第二次为每条实际执行的 `textureGrad` 增加计数，保留原来的返回颜色，并写出每个光学通道读取的描述符顺序。两次读回须逐字节相等。一个 32 位小端字中，R、G、B 从低到高各占 10 位。每组低 6 位每两位依次保存一次窗口读取的槽号，第 6–8 位是窗口读取次数，第 9 位是全景读取标志。高位记录超出每通道 3 次窗口读取或 1 次全景读取的错误。归档里 `sample-words/left.png` 与 `right.png` 的 RGBA 四字节可原样还原计数字。[生成与运行](alpha-readback.py)

CPU 在两眼各取 4 × 4 网格中的一个面板像素，独立求解每张平面的交点和深度，再根据输入字节逐通道合成。普通颜色门禁比较远离纹理过滤和半像素轮廓的样本。高色散边界另有一次独立 GPU 光线读回，记录插值后的三色方向与屏幕导数；CPU 以相同实数输入独立重算覆盖、命中的窗口和光源。报告保留理想网格插值与硬件插值的各自误差。两眼的颜色容差为每通道 1 个 8 位 sRGB 码值，稳定命中样本的来源与顺序要求完全相同。[独立像素复算](check-alpha-rays.py)

真实 Wayland 编码的红色前景字节是 `[128,0,0,128]`，后景蓝色字节是 `[0,0,255,255]`。两眼均须得到 `[188,0,187,255]`。另一个用例将线性预乘的红色写入 sRGB 纹理并重复测量。三个 Wayland 槽使用 UNORM 视图。MIX 配方从三个独立 producer 图像导出 QCOM_COMPRESSED DMA-BUF，再从 FD 创建 consumer 图像；另一个窗口通过共享内存 FD 送到 staging，全景单独上传。宿主使用同一组共享内存字节和本地 Vulkan 图像。管线验证、每眼真实颜色、每眼取样序列和实测 MTF 都存入相应设备的原始归档。[Intel 原像](raw/rgb-alpha-intel.tar.gz) · [llvmpipe 原像](raw/rgb-alpha-lvp.tar.gz)

固定 1600 × 900 图卡包含终端文本、1 px 条纹与倾斜边缘。三个测量路径使用相同的面板、相同的两眼姿态与光学网格。L3 先渲染眼图，再做畸变；L4 两路分别使用通用单窗和单平面专用着色器。每眼的 R、G、B 都使用各自的精确光学多项式映射至黑白边缘。归档的 `chart/<path>/metrics.json` 分别记录中心与两侧的线对对比度、10%–90% 边缘宽度、MTF50 与 R/B 相对 G 的边缘配准偏差；`left.png` 和 `right.png` 保留 GPU 实读字节。测量范围止于显示附件。[MTF 与通道配准](check-rgb-mtf.py)

## MIX 的单遍结果

Turnip 在十四组场景中分别运行生产模块和插桩模块，28 张完整面板原图在各自配对内逐字节一致，Khronos 层为 0 错误、0 警告。17,657,762 个光学通道样本与 CPU 参考模型核对，描述符数量和顺序均相同，最大颜色差为 1 个 sRGB 码值。高色散边界处，左眼有 1,617 个像素、右眼有 1,722 个像素同时从两个不同窗口及全景各取一个通道。[左右眼 RGBA、逐像素计数和三条图卡路径的原像](raw/rgb-alpha-turnip.tar.gz)

| MIX 中心固定图卡 | L3 双遍左眼 / 右眼 | L4 专用平面左眼 / 右眼 |
|---|---:|---:|
| G 通道 1 px 条纹 Michelson 对比度 | 0.618 / 0.650 | 0.906 / 0.897 |
| G 通道 MTF50，周期/面板像素 | 0.220 / 0.218 | 0.324 / 0.326 |
| R 相对 G 的校正边缘位置，源像素 | −0.007 / +0.011 | −0.003 / +0.012 |
| B 相对 G 的校正边缘位置，源像素 | +0.010 / +0.023 | +0.013 / +0.019 |

左右眼三个位置分别按各自多项式还原源图坐标。中心、左侧和右侧范围内，专用平面实读的 R 相对 G 边缘位置差最大为 0.209 源像素，B 最大为 0.019 源像素。斜边法可给出超过 0.5 周期/面板像素的预采样 MTF50 估计；可独立显示的频率受面板奈奎斯特界限约束。完整结果和三个色彩通道的读回哈希随原图归档。[实机与宿主的数据](rgb-alpha-readback.json)

首次 MIX 测量在 Vulkan 实例创建时返回 `ErrorLayerNotPresent`。复测显式选择原实验环境的 Turnip ICD 和 Khronos 层，沿用同一 ARM64 测量程序、SPIR-V 与图卡。两次退场均恢复原场景与首个头姿包。

下图取自同一 MIX 左眼面板附件的相同像素坐标。原始码值包含镜片所需的三色色散预校正，裁片按最近邻等比放大。可用 `python3 panel-crops.py --rgb-archive raw/rgb-alpha-turnip.tar.gz mix-rgb-optical-crops.png` 从双眼原图归档重建。

![MIX 左眼中心文字、边缘文字与 1 px 线对的双遍和三色单遍实测裁片](mix-rgb-optical-crops.png)

## 复算

先选择一个 Vulkan ICD，配置 Khronos 验证层，再从本目录运行以下命令。输出目录须位于持久磁盘。`MIX_MESH` 指向 164 × 164 边缘加密光学网格前缀；`XR_SHELL_TREE` 是锁定的 L4 源码。

```sh
out="$LUMEN_BUILD_ROOT/l4-rgb-readback"
mkdir -p "$out"
c++ -std=c++20 -O2 -Werror -Wall -Wextra panel-readback.cpp -lvulkan -o "$out/panel-readback"
python3 alpha-readback.py prepare "$XR_SHELL_TREE" "$out/fixture" "$GLSLANG_VALIDATOR"
python3 alpha-readback.py run "$out/fixture" "$MIX_MESH" local "$out/panel-readback" "$out/results"
python3 check-alpha-rays.py "$out/fixture" "$MIX_MESH" "$out/results" "$out/alpha-oracle.json"
```

在交叉编译的 ARM64 测量进程中传入 `ubwc` 选择显式 FD 导入。图卡渲染使用现有[两遍读回配方](optical-readback.md)的 L3 spatial 和 mesh 模块；通用单遍使用 `prepare` 产生的 `single-production` 模块，专用单遍由同一提交的 `plane.vert` 和 `plane.frag` 构建。每份面板原像使用同一条命令计算 MTF。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 check-rgb-mtf.py "$MIX_EXACT" "$PANEL_RGBA" "$METRICS_JSON"
```
