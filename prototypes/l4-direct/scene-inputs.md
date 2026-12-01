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

`host-multiscene.py` 以正式直显入口打开两个 Wayland 客户端、Dock、应用库及键盘。带类型来源的候选在 llvmpipe 模拟头显下出现 144 个有效表面，Khronos 0 错误/0 警告。两次 SHM 提交均释放，协议错误为 0。生产 DMA-BUF 经过独立的 MIX 链路验证；本次主机多窗运行使用 SHM。
