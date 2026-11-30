# Rebuild the ARM64 UKUI shell integration

Start with openKylin qtwayland-opensource-src 5.15.10-2ok56update1 and apply the Lumen registry-selection change. The project retains the package's normal qmake/debian/rules entry point for a full distribution rebuild. The isolated regression rebuilt the UKUI shell plugin, then overlaid that ELF alone in a private client process. Other runtime plugins came from the original image.

The source tar SHA-256 is 239fc40b0957a43c9e79d78186ee7151a349d83a368238377cf13df62060e57b. The signed release source description is available from [the openKylin package archive](https://archive.build.openkylin.top/openkylin/pool/main/q/qtwayland-opensource-src/qtwayland-opensource-src_5.15.10-2ok56update1.dsc).

Use the target image as TARGET_ROOT, an extracted package SDK as QT_SDK and the target libc/Wayland development sysroot as SYSROOT. The development package versions and SHA-256 checksums used here are in locked-deps.json. Extract their contents into QT_SDK with dpkg-deb -x after verifying each archive. The compiler is the GNU aarch64-linux-gnu C/C++ cross toolchain. The build runs the matching ARM64 qtwaylandscanner and moc under qemu-aarch64-static and the host wayland-scanner for C protocol glue.

```sh
python3 build-qtwayland-plugin.py "$QTWAYLAND_SOURCE" "$BUILD_DIR" "$TARGET_ROOT" "$QT_SDK" "$SYSROOT"
sha256sum "$BUILD_DIR/libukui-shell.so"
readelf -d "$BUILD_DIR/libukui-shell.so"
```

In a private session with an ARM64 application and the XR provider, run the same client three times with WAYLAND_DEBUG=client. Use the stock plugin with its default settings, the stock plugin with QT_WAYLAND_SHELL_INTEGRATION=xdg-shell, then the repaired plugin at the package's canonical path in the private mount namespace with the selector unset. Record the first get_xdg_surface, non-null wl_surface.attach, buffer type, releases and closure of each new toplevel. Qt can create a separate Warning toplevel before the Peony main window is ready to close. Capture the actual process's plugin mapping or open trace for the repaired case.
