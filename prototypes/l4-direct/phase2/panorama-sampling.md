# 分区绘制中的全景与窗口采样

全景使用独立的 `set 0, binding 3`。天穹区按各自的 R、G、B 光学校正方向求等距柱状全景 UV 和连续梯度；窗区保留相同的三条射线，仅在该色通道仍有透过率时读取背景。全景和窗口维持单一面板图形 Pass。XRGB 与 XBGR 导入时已有硬件 sRGB 解码；ARGB 与 ABGR 按 Wayland 的预乘编码经 UNORM 采样，零透明度返回零，全不透明端点直接解码取样值，分数透明度仍先反预乘再转入线性光。

两台宿主分别以同一台设备上的 `b9e3f4b` 通用着色器作为参照。对照使用固定 1600×900 高对比图卡、真实 4096×2048 晴空全景、校准光学网格和完整双眼面板，无窗口遮挡处也参与比较。[各眼原图哈希、逐帧耗时与像素误差](../raw/phase2-panorama-sampling.json.gz)

| 窗区求交 | 宿主与混合权重 | 双眼各自最大码值差 | 超过 1 码的像素，左／右 |
|---|---|---|---|
| 齐次平面 `0f4faf5` | Intel，0.5 | 36／13 | 12／14 |
| 齐次平面 `0f4faf5` | llvmpipe，0.5 | 1／27 | 0／1 |
| 逐色解析单窗 `2008fbd` | Intel，0.05／0.5／0.95 | 0／0，1／1，1／1 | 均 0／0 |
| 逐色解析单窗 `2008fbd` | llvmpipe，0.05／0.5／0.95 | 均 0／0 | 均 0／0 |

Intel 上保持窗口 16×，只将全景采样器依次设为 4×、8×、16×，三个权重分别得到上述解析单窗的相同逐眼最大误差，validation 为 0 错误、0 警告。这组夹具只检验当前光学视域与贴图中的过滤差异。窗口文字的 MTF 与 Turnip 过滤上限另需同口径实测。设备演变及原始帧见[正式设备对照](mix-graphics-ab.json)。

同一图卡在 MIX 的 Turnip 上用夹具本地图像完成逐眼读回。三个混合权重的两眼输出均逐字节一致，Vulkan 校验 0/0。离屏 GPU Pass 从 127.82–129.54 ms 降到 14.91–14.92 ms。活跃 UBWC DMA-BUF 的完整会话另测到 24.31 ms 的全景淡出峰值。[MIX 每眼码值](mix-panorama-readback.json)

从上一级测试目录运行，`OPTICS` 包含 `trim-indices --tiles` 输出的 `a081.vertices`、`a081.indices` 和 Files 对照场景。指定输出应位于现有 NVMe 实验暂存目录。着色器由脚本从对应的 Git 提交编译。候选 ELF 的 10 个模块均与该源码重编的 SPIR-V 逐字节一致。

```sh
python3 check-panorama-paths.py "$XR_SHELL" "$OPTICS" "$QINGKONG_PNG" "$LUMEN_BUILD_ROOT/p2-stage/analytic.json" --single-ray --filter 16 8 4
python3 check-panorama-paths.py "$XR_SHELL" "$OPTICS" "$QINGKONG_PNG" "$LUMEN_BUILD_ROOT/p2-stage/projective.json" --filter 16 --blend 0.5
```
