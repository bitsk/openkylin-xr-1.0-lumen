# 多窗绘制中一个或两个图像槽的像素对照

`xr-shell@0e68fff38e46bf3eef6d93dd42fdddd37ab34061` 按实际图像视图与采样器组合分配槽位。没有全景、包含多项场景几何且实际只引用一至两个图像的光学区域，可以使用两个静态纹理槽。片元仍按 R、G、B 各自的光学校正方向求交，保留逐通道深度排序、透明混合与明确梯度。单窗与纯解析区域沿用各自已有的绘制路径。

Intel UHD 770 与 llvmpipe 各自绘制了完整 1920×3664 双眼面板，在同设备、同输入上比较通用路径与双槽路径。八个场景涵盖玻璃覆盖单窗、两独立透明窗、覆盖掩码中的透明洞、Wayland 预乘色、色散边缘、稳定同深次序、相交平面及覆盖柱面的玻璃。每例左右眼变化像素数均为零，Khronos validation 共 0 错误、0 警告。两套通用及双槽片元 SPIR-V 的 SHA-256 均与 ARM64 发布 ELF 中的唯一字节序列吻合。宿主对照使用普通 Vulkan 测试图像，设备吞吐量需从相同内容的 MIX 采样取得。[逐眼图像哈希、SPIR-V 与采样输出](raw/two-source-host.json.gz)

从 `prototypes/l4-direct` 运行以下命令。`MIX_RAW_MESH_PREFIX` 对应同一校准网格的 `.vertices` 与 `.indices` 文件，由驱动测试程序以 164 段边缘加密模式生成。每次运行只对比当前选择的 ICD。候选设备日志中的 `two_source_draws` 是实际选择该路径的 draw 数，`two_source_px_l` 与 `two_source_px_r` 是各眼相应矩形的像素面积之和。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 phase2/two-source-readback.py "$XR_SHELL" "$MIX_RAW_MESH_PREFIX" "$LUMEN_BUILD_ROOT/p2-stage/two-source-host.json" local
```
