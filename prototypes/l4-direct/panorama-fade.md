# 全景淡出时的图形耗时

MIX 上，`xr-shell@b9e3f4b612218bbd370663744083f4dbf1a02564` 的活跃 Files 窗口从初始全景切换到程序化天穹。两眼各一次全幅绘制的六帧（1034–1039）图形耗时依次为 139.068、138.569、132.721、132.262、139.481、139.420 ms，中位数 138.818 ms。其后的 5,481 个分区帧中位数为 6.584 ms，P99 为 6.601 ms。整个 62 秒窗口为 88.68 Hz，锁存间隔 P99 为 12.056 ms。六帧中的全景累计上传量保持 33,554,432 字节，整段增量为零。[逐帧 GPU 时间戳](raw/optf-gpu-queries.csv.gz) · [逐眼绘制范围](raw/optf-scissors.csv.gz) · [实机汇总](mix-optf-ubwc.json)

只要全景混合权重大于零，`record` 仍将全景交给 `Scene::pack`。一个窗口加一张全景图将使用 `mesh.vert` 和 `surfaces.spv`（`raycast.frag` 打开 `HAS_TEXTURES`）。窗口、全景分别占用纹理槽 0、1，每眼整幅使用通用窗口求交着色器。各色光线独立处理：窗口遮住的部分可提前结束，仍能看到背景的部分计算球面经纬与梯度，分别取全景的 R、G、B 通道。原着色器按 uniform 选择十三个纹理槽之一。共计十三个分支不等于每次执行十三次纹理读取。权重归零后，可用单平面和天穹专用着色器分区绘制。真机时间戳覆盖整个绘制，未进一步拆分求交、三角函数、纹理过滤的毫秒数。[着色器产物校验](rgb-window-sky-spirv.json)

## 固定输入的宿主对照

离屏对照在同一眼位、1600×900 细线图卡、4096×2048 原始晴空全景上取得。全景使用 sRGB、13 级 Mipmap、U 轴重复、V 轴边缘钳位和各向异性过滤。上传和 Mipmap 生成在开始计时前已完成。宿主使用本地 Vulkan 图像，每项读回完整的 1920×3664 面板；下表按一次绘制记录硬件或软件 Vulkan 时间戳，混合权重均为 0.5。[全部 56 组时间戳、双眼哈希与逐像素差异](raw/panorama-host-queries.json.gz)

| 试验组与改动 | Intel UHD 770 中位 ms | llvmpipe 单次 ms | Intel 左／右眼差异像素 | llvmpipe 左／右眼差异像素 |
|---|---:|---:|---:|---:|
| 槽位组，生产通用着色器 | 38.157 | 1291.037 | 0／0 | 0／0 |
| 槽位组，仅将全景读取固定到槽 1 | 35.727 | 921.255 | 0／0 | 0／0 |
| 槽位组，原窗口着色器与纯全景分区 | 30.614 | 1257.857 | 6／6 | 0／0 |
| 特化组，生产通用着色器 | 38.468 | 1256.048 | 0／0 | 0／0 |
| 特化组，强制用单窗求交 | 29.444 | 698.665 | 12／12 | 0／0 |

Intel 槽位组各三次、特化组各五次，往返交替执行。llvmpipe 在 0.05、0.5、0.95 各取一次。仅固定全景槽位的试验保留原求交、色散、透明度提前结束及梯度计算，两设备的完整双眼输出均与各自基线逐字节一致。Intel 的两种分区／求交特化存在每通道最大 1 级的差异，仍未通过逐字节门槛。所有离屏调用 Vulkan validation 为 0 错误、0 警告。宿主数据只能支持固定槽位是可测变量，真机六帧的候选收益仍待 Turnip 同图对照。

## 复核与下一次设备测量

从本目录运行，`XR_SHELL` 包含上述源码，`MIX_MESH` 是校准网格前缀，`QINGKONG_PNG` 指向 `xr-environments` 的 `environments/qingkong/qingkong-360.png`。选择对应 Vulkan ICD，启用已安装的 Khronos validation layer，输出放入磁盘构建目录。

```sh
python3 check-single-window-sky.py "$XR_SHELL" "$MIX_MESH" "$LUMEN_BUILD_ROOT/panorama-geometry"
python3 probe-panorama-fade.py "$XR_SHELL" "$LUMEN_BUILD_ROOT/panorama-geometry" "$QINGKONG_PNG" \
    "$LUMEN_BUILD_ROOT/panorama-dispatch" --suite dispatch --blend 0.05 0.5 0.95 --repeats 3
python3 probe-panorama-fade.py "$XR_SHELL" "$LUMEN_BUILD_ROOT/panorama-geometry" "$QINGKONG_PNG" \
    "$LUMEN_BUILD_ROOT/panorama-specialization" --suite specialization --blend 0.5 --repeats 5
```

本测试中恰有一个窗口，槽 1 才是该场景的全景；实际桌面还可有多个窗口。下一次 Turnip 对照应为全景保留独立于窗口数的槽位，保持三条真实光线及梯度，按原版→固定槽→原版采集相同 587 MHz、温度区间、UBWC 窗口和初始全景淡出。对每个相同权重比较双眼全幅字节、GPU 时间戳、上传增量和 validation，并将实际动态切换的六帧及整段吞吐单列。
