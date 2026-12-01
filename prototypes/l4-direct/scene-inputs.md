# L4 场景来源与采样边界

`hyperspace_scene::Geometry::source` 描述表面颜色的来源。WM 在生成几何时赋值。直显、OpenXR 投影与单 Quad 路径均读取同一个 `SurfaceSource`，协议标识与 GPU 资源由各自的所有者保管。

| 当前来源 | 生产者与所有权 | 直显行为 |
| --- | --- | --- |
| `PanelRaster` | WM 交付已绘制 panel 或 SHM 窗口及其 damage | 从缓存读取图像与已知空 alpha 区域，按变化上传 |
| `ImportedBuffer(stream)` | 已注册的窗口或组件 SurfaceReference 引用 DMA-BUF 生产者 | 从导入流取样；当前 GPU 槽位持有图像引用直到其 fence 完成，释放点交还生产者 |
| `AnalyticGlass` | WM 的抓握条或轨道提示 | 按双眼射线、表面法线、圆角与 Aether uniform 解析求色 |
| `ShadowMask` | WM 的投影装饰 | 传统投影可消费该遮罩；直显采用原位玻璃边缘，不提交独立阴影面 |

天空与表面分开。当前背景消费 Aether uniform 或有真实图像所有者、经度朝向及混合量的全景。透视生产者需要带采集时间、双目内外参、像素格式和 GPU 同步的相机帧。正式接入时还要测试 150 ms 超时及关闭后停止读取。第三方 OpenXR 投影需要交付两眼各自的 subimage、pose、FOV、参考空间与 swapchain 释放条件；普通窗口的二维坐标无法代替这些数据。以上两种生产者计入后续 L4.3。

L0 的 `CompositorBackend::capabilities/present` 已由直显后端消费。WiVRn 或 DP 输出可以实现同一接口，报告实际视场、自由度和 blend mode；编码目标、远端显示时序或外接显示扫描由各自后端验收。当前真机验收范围是独立直显。

## 逐通道直采与透明叠窗

每眼从 164×164 标定网格插值 R/G/B 三条校正视线。各通道独立与平面或柱面求交，使用自己的 UV 与梯度从原始窗口 DMA-BUF 取对应色分量及同点 alpha。每条射线按深度从近到远作预乘累积，不透明命中或累计 alpha ≥ 0.995 即停止；最多采样三个窗口，达到上限后以该通道的天空补足剩余透过率。 单窗内部每个通道只取样一次，解析玻璃不读取窗口纹理。每个命中的来源独立保留，使用同一纹理的两张透明窗口也会分别贡献颜色。不同通道可在同一面板像素处选择不同的来源，超出各自光学校正域的通道输出黑色。

XR24 和 XB24 的 Vulkan 导入视图将 alpha 设为 1。AR24、AB24 及 SHM 窗口保存的通道值为 sRGB 编码颜色乘以 alpha。UNORM 视图先过滤原始预乘字节，随后各通道在寄存器中解除关联、转换至线性光、再乘 alpha。原生解析材质直接提供线性颜色。SDF 轮廓覆盖率参与预乘合色，边缘部分覆盖时后层仍可见。SHM 完全透明区域只有在整个滤波足迹已证明透明时才跳过。

历史共同绿色 UV 版本只取第一张窗口纹理。该版本的透明块回归与边缘色差单列保存。[共面 SHM](coplanar-shm.json) · [异深度透明块](transparent-ui.json) · [共同 UV 色差](chromatic-mix.json)

## 当前可复现实测

同组、相邻、同色的无纹理解析拼片可在 4 m 外静止 600 ms 后合并。拆开的成员和合并后的矩形使用同一个平面或圆柱坐标系，半开 UV 子域确定每条色光在共边的唯一归属。纹理、圆角、装饰边线及输入拾取沿用各自的既有路径。

在 llvmpipe 上，中心和边缘位置各测横、竖接缝，两种求交排序共得到 32 张逐眼对照图。每张都含真实采样的半透明前窗、解析玻璃和不透明后窗，合并前后所有 RGBA 字节一致。用原来的独立坐标系重放，中央平面左右眼各差 238 像素，边缘圆柱分别差 618、624 像素。配方中的普通窗沿、圆角和纹理与原版模块的完整眼图相同。ARM64 QEMU 另行验证窗口进入、释放、退出及 Vulkan 0/0。[逐眼数据](analytic-islands.json) · [QEMU 日志](raw/island-qemu.log)

在统一离线环境中运行 `python3 check-analytic-islands.py "$XR_SHELL" "$LUMEN_BUILD_ROOT/l3-meshuv-optics/final/a081-0" "$LUMEN_BUILD_ROOT/l4-island-readback"` 即可重建 SPIR-V、材质夹具与整面板读回。六张无损 PNG 包含中心平面及边缘柱面两组的原版拆分、原版合并与修复后整面板。正式 ARM64 ELF 内九个模块均通过 Vulkan 1.1 静态验证与只读数据段逐字节核对。[原始面板](raw/island-panels.tar.gz) · [模块摘要](rgb-island-spirv.json)

`host-multiscene.py` 以正式直显入口打开两个 Wayland 客户端、Dock、应用库及键盘。带类型来源的候选在 llvmpipe 模拟头显下出现 144 个有效表面，Khronos 0 错误/0 警告。两次 SHM 提交均释放，协议错误为 0。生产 DMA-BUF 经过独立的 MIX 链路验证；本次主机多窗运行使用 SHM。
