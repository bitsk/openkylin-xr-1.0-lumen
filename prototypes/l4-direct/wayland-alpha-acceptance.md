# Wayland alpha window on a real KMS display

Each process connects to the isolated compositor, creates one xdg-toplevel and renders one premultiplied color or 1-pixel test grid through Vulkan WSI. The client requires DMA-BUF feedback and explicit synchronization and prints its actual swapchain format and composite mode. Window moves and stacking are performed by the production window manager while the clients remain alive.

Build the calibration client against the same ARM64 sysroot used by the shell. Run the commands from a private build directory, with `SOURCE` pointing to this directory in the coordinator repository.

```sh
xml="$SYSROOT/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml"
wayland-scanner client-header "$xml" xdg-shell-client.h
wayland-scanner private-code "$xml" xdg-shell-client.c
aarch64-linux-gnu-gcc --sysroot="$SYSROOT" -O2 -std=c11 -Wall -Wextra -Werror \
    "$SOURCE/wayland-alpha-window.c" xdg-shell-client.c -I. \
    -L"$SYSROOT/usr/lib" -Wl,-rpath-link,"$SYSROOT/usr/lib" \
    -lvulkan -lwayland-client -o lumen-color-client
```

Run independent processes inside the isolated Wayland environment. Color arguments are premultiplied sRGB RGBA bytes. The client remains live until the compositor sends the xdg-toplevel close event.

```sh
./lumen-color-client opaque-blue 0000ffff flat &
./lumen-color-client front-red 80000080 stripes &
./lumen-color-client middle-green 00800080 flat &
```

The KMS observation reads the image immediately before presentation. A separate uninstrumented workload supplies performance numbers. A mid-gray card with code 128 verifies the transfer of each observer. Recheck the full-panel images in an extracted evidence archive with the matching mode.

```sh
python3 check-wayland-alpha.py "$PANEL_DIRECTORY" result.json --capture-format srgb
```

The earlier unmodified Mesa screenshot layer blitted the sRGB image into linear UNORM8. Use `--capture-format linear-unorm-blit` with those archived images. Both observers use the same 9×9 patch per eye, chosen from the opaque blue reference alone. Each RGB channel is checked against premultiplied source-over in linear light with a maximum difference of one stored code.

The corrected Mesa observer is packaged separately with its ARM64 build and presentation-fence regression. On MIX the collector verifies the mapped library digest before opening the first Wayland window. [Mesa panel capture](mesa-panel-capture/README.md)
