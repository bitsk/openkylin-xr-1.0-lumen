# Quest 3 WiVRn 联调

当前可执行上游 WiVRn 配对和 OpenXR 桌面预检。Lumen 原生 WiVRn 的宿主硬编接入须先通过本机编码与 Alpha 验收，然后进入 Quest 3 验收。Intel 的合成读回和 DMA-BUF 围栏验证记录在 L4.5 与 L5.3。

## 宿主预检

安装配套版本的 WiVRn 服务端和 Quest 3 客户端，以及 Lumen 包 `xr-shell-session`、`xr-shell`、`xr-window-server`、`xr-dock` 和 `xr-system-ui`。开发版本按服务端启动日志和客户端 About 页面核对完整版本。

```sh
command -v wivrn-server xr-shell-wivrn xr-shell-session
systemctl status avahi-daemon
systemctl --user start wivrn
journalctl --user -u wivrn -n 50
```

在 WiVRn 的用户配置中明确选择硬件编码器。Intel 的初始测试可用以下配置。

```json
{
  "encoder": { "encoder": "vaapi", "codec": "h265" }
}
```

WiVRn 从 `$XDG_CONFIG_HOME/wivrn/config.json` 读取用户配置。宿主若开着防火墙，同一局域网内的发现需要 UDP 5353，串流需要 TCP 和 UDP 9757。所有放行均限于受信局域网。 [WiVRn 运行说明](https://github.com/WiVRn/WiVRn#running) · [编码器配置](https://github.com/WiVRn/WiVRn/blob/master/docs/configuration.md)

## Quest 3 配对与桌面启动

1. 让 Quest 3 与宿主加入同一局域网。在 WiVRn 客户端选择宿主，按服务端和头显界面完成 PIN 配对。等待头显显示连接就绪。
2. 在拥有 WiVRn 服务的宿主用户会话中运行预检命令。

   ```sh
   xr-shell-wivrn --seconds 60 --validation
   ```

3. 检查服务端实际选用的编码器、视频帧计数，以及合成器验证层日志。双方版本出现协议不匹配时先核对完整构建版本。

验证上游运行时的透视能力时，可另启一个显式请求 Alpha 混合的会话。运行时拒绝该混合模式时，记录为当前连接能力缺失。

```sh
XR_ENVIRONMENT_MODE=passthrough xr-shell-wivrn --seconds 60 --validation
```

## 发行门禁

- 宿主原生路径记录实际硬编输出、可解码帧数及 GPU 图像导入格式。检查源帧的 DMA-BUF 对象和显式围栏贯穿到编码器。完成一次结束回收，要求 `errors=0`、`warnings=0`、`FD_DELTA=0`。
- 佩戴 Quest 3 检查双目内容、手动开关本地彩色透视，以及半透明窗口后方可见的实景。Alpha 通道须独立验证，包含全透明、半透明和不透明区域。
- 实体键鼠跨两个空间窗口移动、点击和拖动。退出或丢失宿主 XR 焦点后检查鼠标释放和输入归属。进入全屏观影，再退出并核对伴生体收敛与恢复。
