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

## 一次窗口采样的可保证范围

每个片元中至多对一张窗口纹理执行一次各向异性读取，共用绿光校正坐标。硬件可能在该操作内部访问多个纹素或 Mipmap 层。背景全景是单独的输入；半透明窗口后若显露全景，该片元还会取一次全景纹理。

- 纯解析玻璃可与一个已取色的窗口以及天空按深度合成。
- 不透明前窗的颜色可直接确定。静态 raster 前景的过滤足迹全部位于已证明 alpha 为零的网格时，可跨过该前景并选中后窗。透明双色验证见 `transparent-ui.json`。
- 含部分非零像素的网格、未知 DMA-BUF alpha、以及两个独立动态纹理半透明重叠，不能保证重建后窗颜色。后者需要两份独立的颜色。扩大可保证范围需要生产者提供可验证的细粒度覆盖、同一来源预合成且按 damage 更新，或明确变更采样预算。

## 当前可复现实测

`host-multiscene.py` 以正式直显入口打开两个 Wayland 客户端、Dock、应用库及键盘。带类型来源的候选在 llvmpipe 模拟头显下出现 144 个有效表面，Khronos 0 错误/0 警告。两次 SHM 提交均释放，协议错误为 0。生产 DMA-BUF 经过独立的 MIX 链路验证；本次主机多窗运行使用 SHM。
