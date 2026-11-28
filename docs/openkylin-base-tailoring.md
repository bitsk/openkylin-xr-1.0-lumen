# openKylin 3.0 空间系统基座裁剪、上游选型治理、自建软件源与 2D 兼容规范

本文档定义 openKylin XR 1.0（Project Lumen）对 **openKylin 3.0（ARM64 / amd64）** 底层发行版基座的系统级改造方案，确立**“一切以服务 XR 系统为最高优先级、不盲信现有基础源质量、支持上游独立选型打包与自建软件源接管”**的治理机制，同时评估移除传统桌面组件的连锁影响，确保传统 2D 应用在空间桌面内 100% 正常显示。

---

## 1. 基座改造目标：从“运行时强停 2D 桌面”转向“原生空间直启基座”

在 0.x 阶段，系统镜像直接衍生自通用 PC 版 openKylin 3.0 Live 文件系统，包含完整的 `LightDM + kylin-wlcom + UKUI` 2D 桌面栈；进入 XR 时需依赖会话脚本（如 `desktop_owner.py`）在运行时停止 `kylin-wlcom`、`ukui-session-service-manager` 并按进程身份清理残留的 `kylin-status-manager`。该过渡方式存在四大隐患：
1. **启动慢与内存浪费**：无谓拉起或驻留传统显示管理器与桌面后台服务，挤占一体机宝贵的 LPDDR5 内存；
2. **屏幕保护与 2D 锁屏死锁风险**：传统 `ukui-screensaver` 与 2D DPMS 空闲计时器感知不到用户的 OpenXR 头部运动与手柄射线操作，极易在用户观影或阅读时误判“无键鼠输入”而触发后台 2D 锁屏、抢夺输入焦点或关闭显示输出；
3. **D-Bus 总线抢占与轮询毛刺**：UKUI 后台守护进程反复内省缺失的 2D 设置服务，或抢占 `org.freedesktop.Notifications` 等单实例总线名称，且后台定时包扫描（如 `apt-daily`、`packagekit`）易引发帧间隔 P99 尖峰；
4. **粗暴卸载误伤 2D 应用风险**：若不加甄别地 `purge` 所有 `ukui-*` / `kylin-*` 软件包，会连带删掉共享 UI 库、图标主题、PAM 会话环境或 GSettings Schema，直接导致 Peony、WPS、麒麟截图/打印等 2D 应用在 `xr-wayland` 中崩溃或缺失图标。

**1.0 核心裁剪准则：「去 2D 壳层与冲突守护（Remove/Mask Daemons），留运行时库与协议契约（Keep Libraries & Schemas），补空间级会话与 D-Bus 兼容桩（Bridge Session & Stubs）」。**

---

## 2. 系统基座裁剪与影响评估全量矩阵

| 类别 | 目标组件 / 服务示例 | 1.0 处置策略 | 若直接盲目移除对 2D 应用与系统的潜在破坏 | 1.0 无损替代与兼容保障方案 |
| :--- | :--- | :---: | :--- | :--- |
| **1. 传统显示管理器与 2D 合成器** | `lightdm.service`、`ukui-greeter`、`kylin-wlcom`、`ukui-kwin-*`、`ukui-session-manager` | **移除 / 禁用自启** | **高危影响**：缺失 `lightdm` 的 PAM 登录流程会导致未创建 `/run/user/$UID`、未拉起 `user@$UID.service` 与用户 D-Bus 总线，且丢失 `systemd-logind` 的 `seat0` 活跃会话授权（导致 PipeWire 无声、Polkit 提权被拒）。 | 新增轻量 **`xr-greeter-session`（或 `xr-login@.service`）**：通过标准 `PAMName=login` 注册真实 `logind` 活跃会话，拉起 `user@$UID.service` 与用户 D-Bus 后直接启动 `vultra-compositor`，实现开机秒入空间桌面。 |
| **2. 传统屏幕保护与 2D 锁屏** | `ukui-screensaver*`、`xdg-screensaver` 后台守护、传统 X11/Wayland 空闲关屏 | **移除二进制守护 + 提供 D-Bus 兼容桩** | **中危影响**：视频播放器（mpv/VLC/浏览器全屏）与演示软件（WPS 放映）会调用 D-Bus `org.freedesktop.ScreenSaver.Inhibit`；若总线无此服务或激活失败，部分应用会卡顿 25 秒（D-Bus 超时）或报错。 | 1. 在 `xr-settingsd` 内注册极简 **`org.freedesktop.ScreenSaver` 兼容 Stub**，立即返回合法 cookie 并将 inhibit 状态联动至头显休眠策略；<br>2. 锁屏改由头显近距佩戴检测 + **空间锁屏界面（Spatial PIN/手势锁）**原生承载。 |
| **3. 传统 2D 桌面壳层与浮窗** | `ukui-panel`、`ukui-sidebar`、`ukui-menu`、`ukui-window-switch`、`peony-qt-desktop`（桌面背景图标进程） | **移除或独立拆出** | **关键注意**：`peony-qt-desktop` 与窗口版文件管理器 `peony` 常同源打包；若连同 `peony` 主包误删，用户将失去传统 2D 文件管理器对照能力。 | 禁用全局 `/etc/xdg/autostart/` 自动扫描（空间会话按显式清单启动组件），仅屏蔽 `peony-qt-desktop` 自启入口，完整保留窗口版 `peony` 供 `xr-wayland` 按需启动。 |
| **4. 通知、状态与电源后台管理** | `ukui-notification-daemon`、`kylin-status-manager`、`ukui-power-manager`、`ukui-settings-daemon` | **停用守护进程（屏蔽 D-Bus 自动激活）** | **高危影响**：<br>1. 若彻底删除其附带的 **GSettings XML Schema**，GTK/Qt 应用查询系统字体/缩放配置时会触发 `GLib-GIO-ERROR (SIGTRAP)` 立即闪退；<br>2. 缺失通知服务会导致 2D 应用发通知阻塞。 | 1. **保留 `/usr/share/glib-2.0/schemas/` 并确保 `gschemas.compiled` 完整**；<br>2. 由 `xr-panel-shell` 唯一注册 `org.freedesktop.Notifications` 将 2D 应用通知渲染为空间胶囊；<br>3. 电源与合盖/佩戴休眠统一归口 `xr-settingsd` 管理。 |
| **5. 权限鉴权与凭据环** | `ukui-polkit`（2D 提权弹窗代理）、`gnome-keyring` | **替换 UI 代理，保留凭据后端** | **高危影响**：移除 `ukui-polkit` 后，需要管理员权限的 2D 应用（如软件商店、`gparted`、打印配置）执行 `pkexec` / Polkit 请求时直接失败报 `No authentication agent`。 | 保留 PAM 联动的 `gnome-keyring-daemon`（保障浏览器/网络密码存储）；在 `xr-panel-shell` 中注册标准 `org.freedesktop.PolicyKit1.Authority` Agent，将 2D 提权请求安全投射为 **Trusted Spatial Gate 空间确认卡**。 |
| **6. 麒麟与 UKUI 共享运行库及主题资产** | `libkysdk-*`、`libpeony3`、`qt5-ukui-platformtheme`、`ukui-icon-theme*`、系统 CJK 字体 | **强制完整保留** | **致命影响**：麒麟系原生 2D 应用（`peony`、`kylin-screenshot`、`kylin-burner`、`kylin-printer` 等）动态链接 `libkysdk-qtwidgets` 等库；删掉图标包会导致几乎所有 GTK/Qt 2D 工具栏变成“红叉”缺失图标。 | 将此类共享库、Qt 平台插件与图标/字体包列为 `openkylin-xr-desktop` 的受保护基础依赖，绝不纳入裁剪删除列表；同时保留 `xr-wayland` 的 `qt-decoration` 与 `xdg/kde-decoration` 去双标题栏策略。 |
| **7. 跨应用桌面门户与虚拟文件系统** | `xdg-desktop-portal`、`xdg-desktop-portal-gtk`、`gvfs`、`gvfs-backends`、`dconf-service` | **强制保留并接入 Aether 桥接** | **高危影响**：缺失 `xdg-desktop-portal` 会导致现代浏览器/Flatpak/GTK4 无法弹出打开/保存文件框；缺失 `gvfs` 会导致 2D 应用无法访问回收站（`trash://`）与外接存储。 | 保留 `gvfs`、`dconf-service` 与 `xdg-desktop-portal-gtk`；由 `xr-settingsd` 提供 `org.freedesktop.impl.portal.Settings` 后端，将「天象 · Aether」的亮/暗色温实时同步给所有 2D 窗口。 |
| **8. PC 遗留启动与后台突发 I/O 任务** | `casper*`、`grub*`、`ostree*`、`open-vm-tools`、`apt-daily*.timer`、`packagekit.service`、`smartmontools` | **系统级 Mask 屏蔽** | 无 2D 显示副作用；若保留 `apt-daily` 或 `packagekit` 后台自动扫盘，会在佩戴期间引发 CPU/磁盘 I/O 尖峰，导致 72/90 Hz 掉帧。 | 在 `xr-image-tools` 构建阶段统一 mask，系统更新改由用户在 `xr-settings` 中显式触发或在充电空闲维护窗口执行。 |

---

## 3. 保障传统 2D 应用在空间桌面完美显示的五大机制

1. **双轨窗口服务全兼容（Native Wayland + 按需 Xwayland）**：
   - `xr-wayland` 提供独立私有 `WAYLAND_DISPLAY`（承载 GTK3/GTK4、Qt5/Qt6、硬件加速浏览器等现代应用，走 `DMA-BUF` 零拷贝路径）；
   - 对依赖 X11 协议的应用（如 `application-backends.json` 中登记的 WPS Office 全家桶、Peony、Engrampa 等），按需拉起受管 `Xwayland` 实例及 XWM 剪贴板/焦点桥接，退出即回收。
2. **无重影外框与高 DPI 清晰度协议**：
   - 保持 `zxdg_decoration_manager_v1`（ServerSide）+ 旧版 KDE `server-decoration`（兼容 GTK3 `gdk_wayland_display_prefers_ssd`）+ `GTK_CSD=0` + 按需 `qt-decoration` 适配，确保 2D 应用不会出现“内部一套传统标题栏 + 外部一套空间控制球”的丑陋双边框。
3. **输入法与剪贴板全贯通**：
   - 会话内运行唯一受管 `fcitx5` 实例，通过 `text-input-v3` / `input-method-v2` 与 XIM 同时覆盖 Wayland 和 X11 2D 窗口，`xr-ime-keyboard` 提供统一空间候选框跟随。
4. **「天象 · Aether」与 2D 窗口视觉呼吸同频**：
   - 通过 `xdg-desktop-portal` 的 `org.freedesktop.appearance.color-scheme` 与 `dconf` / GTK Settings 联动，当空间切换至「星野（暗场）」或「晴空（白昼）」时，支持标准的 2D 应用画布自动同步切换深浅底色，消除割裂感。
5. **标准 2D 兼容性验收基准集（必测门禁）**：
   每次对系统基座执行包裁剪或服务屏蔽后，必须在真实空间桌面会话中逐一通过以下 6 类代表性 2D 应用的端到端测试（启动映射、图标/中文字体完整性、中文输入、右键菜单 `xdg_popup`、文件打开/保存框、最小化/缩放/正常关闭）：
   - **原生 GTK 应用**：Pluma / Mousepad、MATE Terminal；
   - **麒麟 SDK 依赖应用**：Peony（验证 `libkysdk`、`gvfs` `trash://` 与去重边框）、麒麟截图/归档管理器（Engrampa）；
   - **重型 X11 商业办公套件**：WPS 文字 / 表格 / 演示（验证 Xwayland、字体渲染、剪贴板互通与放映模式 `ScreenSaver.Inhibit` 不超时）；
   - **硬件加速现代浏览器**：Chromium / Firefox（验证 `DMA-BUF` 滚动流畅度与 `xdg-desktop-portal` 文件上传下载框）；
   - **权限交互路径**：触发一次真实 Polkit 鉴权请求，验证空间 **Trusted Spatial Gate** 正常弹出并完成授权。

---

## 4. 软件源去盲信原则、上游选型标准与自建软件源（`xros-apt`）架构

openKylin 3.0 通用基础源面向传统桌面办公维护，部分软件包存在上游版本老旧、缺少现代空间图形协议支持、ARM64 构建优化不足或携带耦合传统 UKUI 的下游魔改补丁等问题。**1.0 确立铁律：一切以服务 XR 系统质量为最高准则，绝不为了迁就基础源里的缺陷包而在 XR 合成器或协议层写劣化补丁。**

### 4.1 触发“上游选型与独立打包接管”的五大判定标准
只要基础源软件包命中以下任一条件，立即启动上游选型评估，从干净上游（Freedesktop / Khronos / Mesa / PipeWire / Debian 上游源码包等）独立构建并接管：
1. **图形、显示与协议栈缺失或缺陷**：如 `mesa`（Turnip Adreno UBWC 修饰符、显式同步、DMA-BUF 导入缺陷）、`libdrm`、`wayland` / `wayland-protocols`（缺少 `linux-drm-syncobj-v1` 等协议）、`xwayland`（X11 客户端崩溃或无显式同步支持）、`vulkan-loader`、`openxr-loader`；
2. **低延迟音视频与硬解管线缺陷**：如 `pipewire` / `wireplumber`（三维点音源路由、采样率抖动或蓝牙编解码缺陷）、`gstreamer1.0-*` / `ffmpeg`（V4L2 硬件解码器 `NV12 DMA-BUF` 零拷贝导出异常或内存泄漏）；
3. **输入法与跨进程门户异常**：如 `fcitx5`（Wayland `text-input-v3` / `input-method-v2` 焦点死锁或候选词闪退）、`xdg-desktop-portal*`；
4. **携带破坏性下游私货补丁**：基础源中的通用工具或 UI 库被注入了强依赖 UKUI 守护进程在线才不崩溃的下游补丁；
5. **构建与存储工具链缺陷**：如 `glslang`、`shaderc`、`f2fs-tools` 等影响可复现编译或分区安全维护的工具。

### 4.2 自建分层软件源（`xros-apt`）设计

建立由本项目完全掌控 GPG 密钥、索引生成与快照锁定的自建 APT 软件源，按职责划分为三个独立 Component（组件池）：

```text
xros-apt (自建签名软件源, Pin-Priority = 995 压制基础发行版源)
 ├── lumen-core              # XROS 1.0 自研组件包 (vultra-compositor, hyperspace-wm, xr-wayland, xr-monado, xr-settings, xr-agxrui-bridge 等)
 ├── lumen-upstream-override # 独立接管的上游精选重打包层 (如 mesa-xr, xwayland, wayland-protocols, pipewire, gstreamer-v4l2, openxr-loader 等)
 └── lumen-vendor            # 经 SHA-256 锁定的板级固件与受控运行时资产包
```

### 4.3 版本压制、ABI 边界与离线快照纪律
1. **强制版本与优先级锁定（APT Pinning）**：
   - 所有独立打包的上游覆盖包采用清晰后缀（如 `<upstream-version>-1+xros1`），并在系统配置 `/etc/apt/preferences.d/99-xros-priority` 中将 `xros-apt` 的 `Pin-Priority` 设为 **`995`**（必要回退锁设为 `1001`），将 openKylin 官方源降为低优先级仅提供基础 POSIX 用户态与普通应用，彻底杜绝 `apt upgrade` 将关键图形/媒体包意外覆盖回基础源缺陷版本。
2. **稳固底层 ABI 根基，精准替换中上层栈**：
   - 保持 `libc6`、`libstdc++6`、`libgcc-s1` 等最底层 C/C++ 运行时 ABI 与宿主根文件系统一致（在干净的 openKylin 3.0 构建根内用新上游源码包重编 `.deb`），这样既能获得最新上游无 Bug 实现，又保证仓库里存量的 WPS、Peony 等第三方 2D 应用二进制无缝链接运行，无需重编整个发行版。
3. **上游接管台账与全离线镜像锁（`repo.lock.json`）**：
   - 每个进入 `lumen-upstream-override` 的软件包均须维护独立打包仓库或 `upstream-overrides/<pkg>/` 配方（含上游源码 tarball SHA-256、触发接管的基础源缺陷编号及回归测试）；
   - `xr-image-tools` 组装系统镜像时，固定消费自建源特定快照与基础源白名单包的完整 SHA-256 索引，确保外部网络源不可用或发生变动时，1.0 系统镜像依然 100% 确定性可复现。
