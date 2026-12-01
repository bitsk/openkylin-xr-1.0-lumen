# 双眼面板像素的离屏读回

MIX 的同一张 1600 × 900 sRGB 图卡包含 1 px 明暗条纹、1:8 倾斜的黑白边缘和终端文本。两条管线分别从带 QCOM_COMPRESSED modifier 的 DMA-BUF 导入，生产者写入结束后才交给消费者。源图在测试中保持静止。窗口位于头部正前方 1 m，宽 1.8 m，高 1.0125 m，IPD 取设备配置的 63.4 mm。双眼视锥、显示旋转和光学网格取自 MIX 配置。读回位置是 sRGB 面板附件，尺寸 1920 × 3664。

| 量测 | 双遍左眼 / 右眼 | 单遍左眼 / 右眼 |
|---|---:|---:|
| 中心 1 px 条纹 Michelson 对比度 | 0.605 / 0.637 | 0.906 / 0.897 |
| 中心边缘 10%–90% 宽度，面板像素 | 2.204 / 2.197 | 1.530 / 1.496 |
| 左侧边缘宽度，面板像素 | 2.802 / 2.654 | 0.900 / 0.953 |
| 右侧边缘宽度，面板像素 | 2.592 / 2.832 | 0.992 / 1.027 |

单遍使用绿通道的光学坐标取一次完整 RGBA。MIX 多项式在共同可见边缘的红、蓝坐标因此分别存在最大 3.860 和 4.412 个匹配眼图像素的偏差。已逐眼分区记录于 `chromatic-mix.json`。该项与网格插值误差、物体拾取误差独立。此比较只量化 GPU 输出。面板扫描时序、光学镜片效果、头动及佩戴观感需要独立证据。

## 复现

所需输入为锁定的 xr-monado 与 xr-shell 源码、上述工作树的着色器、Vulkan 头文件和 loader、Khronos 验证层、glslangValidator、Python、NumPy 与 Pillow。以磁盘构建目录为当前目录，`L4_PROTOTYPE` 指向本目录，`L3_SHELL` 指向 f436a8e 的 xr-shell，`L3_MONADO` 指向 f799514e 的 xr-monado，`L4_SHELL` 指向 raycast 分支。交叉编译沿用 L3 的 ARM64 锁定工具链。

```sh
c++ -std=c++17 -O2 -Wall -Wextra -Werror "$L4_PROTOTYPE/panel-readback.cpp" -lvulkan -o panel-readback
"$A081_OPTICS_SAMPLES" a081 0 a081-0
gzip -dc "$L4_PROTOTYPE/chart.rgba.gz" >chart.rgba
for stage in vert frag; do
    glslangValidator -V --target-env vulkan1.1 "$L3_SHELL/vultra-compositor/shaders/spatial.$stage" -o "spatial.$stage.spv"
    glslangValidator -V --target-env vulkan1.1 "$L3_MONADO/src/xrt/compositor/shaders/mesh.$stage" -o "mesh.$stage.spv"
done
glslangValidator -V --target-env vulkan1.1 "$L4_SHELL/vultra-backend-direct/shaders/mesh.vert" -o raycast.vert.spv
glslangValidator -DHAS_TEXTURES=1 -DSINGLE_WINDOW=1 -V --target-env vulkan1.1 "$L4_SHELL/vultra-backend-direct/shaders/raycast.frag" -o raycast.frag.spv
./panel-readback two-pass . a081-0 chart.rgba two-pass.rgba ubwc
./panel-readback direct . a081-0 chart.rgba direct.rgba ubwc
python3 "$L4_PROTOTYPE/chart.py" readback a081-0.exact two-pass.rgba
python3 "$L4_PROTOTYPE/chart.py" readback a081-0.exact direct.rgba
python3 "$L4_PROTOTYPE/chart.py" chromatic a081-0.exact
```

`a081-optics-samples` 是 xr-monado 的现有测试程序。`ubwc` 明确要求导出、导入和采样 Qualcomm 压缩图像。llvmpipe 测量使用 `local`，对应一张同字节的普通 Vulkan 图像。图卡、两张完整实机面板原始读回和分析结果分别位于 `chart.rgba.gz`、`mix-two-pass.rgba.gz`、`mix-direct.rgba.gz` 和 `panel-readback.json`。平面特化路径分别以同目录的 `plane.vert`、`plane.frag` 编译为 `raycast.vert.spv`、`raycast.frag.spv`，使用相同命令读回。实机原图在 `mix-plane.rgba.gz`，两眼中心条纹对比度为 0.9061 / 0.8973，边缘宽度为 1.5296 / 1.4957 面板像素。

使用设备数据运行时需要将已验证的 Turnip ICD 和 Khronos layer 加入测试进程环境。每个程序均检查验证回调及 GPU fence，并以失败状态报告错误。

## 同位置面板像素

左眼的三组区域分别取自中心终端文字、边缘终端文字与中心 1 px 线对。两排各用同一物理面板坐标裁取，旋转后最近邻放大两倍，未锐化。经过镜片的红蓝色差由校正坐标偏差和实际佩戴另行评估。

![MIX 双遍与单遍原始面板像素的相同位置裁片](mix-optical-crops.png)

使用 `python3 panel-crops.py mix-optical-crops.png` 从本目录的两次实机读回重建。
