# Quest 3 无线桌面联调

Intel 宿主已从 Lumen 分仓构建五个桌面程序。用 Ubuntu 原生包 WiVRn 26.9、OpenXR loader 与运行时动态库实测，服务在私有 D-Bus 上报告 `HeadsetConnected=false`，`xr-shell-wivrn --check` 通过。测试服务已退出。下一步可以配对 Quest 3，验收上游 OpenXR 无线桌面。

## 安装和配对

1. Ubuntu 26.04 的上游 PPA 提供 `wivrn-server` 和 `wivrn-dashboard`。装好 OpenXR loader、Avahi、宿主 Vulkan 驱动以及 Intel VAAPI 媒体驱动。在 Quest 3 上按 Dashboard 的向导安装协议匹配的客户端。开发版需比对完整版本。 [上游安装说明](https://github.com/WiVRn/WiVRn#getting-started)
2. 启动 Avahi 与当前用户的 WiVRn 服务。头显和主机连接同一受信局域网，在客户端选择主机并按界面输入 PIN。发现使用 UDP 5353，串流使用 TCP/UDP 9757。 [上游运行说明](https://github.com/WiVRn/WiVRn#running)

```sh
sudo add-apt-repository ppa:lvra/wivrn
sudo apt install wivrn-server wivrn-dashboard libopenxr-loader1 avahi-daemon
sudo systemctl enable --now avahi-daemon
systemctl --user start wivrn
```

在 WiVRn 控制台为 Intel 选择 VAAPI 和 H.265，按宿主及头显协商结果核对实际编码器。 [WiVRn 编码配置](https://github.com/WiVRn/WiVRn/blob/master/docs/configuration.md)

## 用当前宿主候选启动

在设有 `LUMEN_BUILD_ROOT` 的项目终端执行。候选目录中的程序指向共用 NVMe 目标和同一套天象资源。当前宿主未安装 Fcitx，以下首次联调使用物理键鼠。验证层位于项目热区。

```sh
export XR_QUEST_PREFIX="${LUMEN_BUILD_ROOT:?}/host/quest3"
export PATH="$XR_QUEST_PREFIX/bin:$PATH"
export VK_LAYER_PATH="$LUMEN_BUILD_ROOT/host/validation/pkg/usr/share/vulkan/explicit_layer.d"
export LD_LIBRARY_PATH="$LUMEN_BUILD_ROOT/host/validation/pkg/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
xr-shell-wivrn --check --prefix "$XR_QUEST_PREFIX"
```

服务在线时预检会报告 `desktop`、运行时名称和 `headset_connected`。戴上头显连好后，一行启动六十秒的原生 OpenXR 桌面。

```sh
xr-shell-wivrn --wait-for-headset --prefix "$XR_QUEST_PREFIX" --no-ime --seconds 60 --validation
```

完整安装的机器使用 `streaming-desktop` 配方中的包，包括提供两个启动器的 `xr-shell-session`、提供 `xr-shell` 和 `xr-shellctl` 的 Vultra 包、`xr-window-server`、`xr-dock`、`xr-system-ui`、晴空、空间样式及诊断包。在该配置中省略 `--prefix`。Dashboard 的连接后启动应用可以设置为 `/usr/bin/xr-shell-wivrn --wait-for-headset`。

## 验收和排障

- **无线双目**。记录服务端与客户端版本、实际编码器、接收帧数和头部转动时双目画面。发现失败查 Avahi 和 UDP 5353，已发现但连接失败查 PIN、版本及 9757。可用 `journalctl --user -u wivrn -n 50` 读取服务日志。宿主有多个运行时时，将 `XR_RUNTIME_JSON` 指向已安装的 WiVRn manifest。
- **彩色透视**。给上述启动命令加 `XR_ENVIRONMENT_MODE=passthrough`，检查 OpenXR 协商的 `ALPHA_BLEND`、半透明窗口后的实景、完全透明和完全不透明区域，以及用户开关透视的效果。运行时未提供该模式时记录协商结果。
- **物理键鼠和伴生体**。跨两个窗口移动、点击和拖动，退出 XR 焦点时核对输入归属。进入全屏观影，再退出，核对伴生体收敛和恢复。

## 已测编码路径

独立原生 Rust/GStreamer VA 后端以两个 Vulkan 槽位交替输出显式同步的 tiled AR24。Intel 验证层下 H.264 和 H.265 各编码 64 帧，逐帧解码核对左右眼像素。H.264 的左右眼分别有 63/63 个相邻帧对变化，H.265 为 62/63。源 DMA-BUF 的 CPU 映射为零。九帧单独读回检验了伴生体和 RGBA。原生后端提供 Annex B 彩色视频，向上游 WiVRn 直接移交该码流、姿态元数据和远端 Alpha 尚未验收。上述佩戴测试使用 WiVRn 自身的 OpenXR 服务端与编码链。
