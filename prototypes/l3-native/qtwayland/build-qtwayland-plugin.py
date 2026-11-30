from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re, subprocess, sys, hashlib, os

out = Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=True, parents=True)
tree = Path(sys.argv[1]).resolve()
src = tree / "src/plugins/shellintegration/ukui-shell"
target = Path(sys.argv[3]).resolve()
arch = "aarch64-linux-gnu"
sdk = Path(sys.argv[4]).resolve()
base = Path(sys.argv[5]).resolve()
includes = sdk / "usr/include" / arch / "qt5"
obj = out / "obj"
obj.mkdir(exist_ok=True)
so = out / "libukui-shell.so"
os.chdir(obj)
v = "5.15.10"
opts = ["-I" + str(obj), "-I" + str(src), "-I" + str(includes), "-I" + str(sdk / "usr/include")]
for mod in [
    "QtWaylandClient",
    "QtCore",
    "QtGui",
    "QtXkbCommonSupport",
    "QtEventDispatcherSupport",
    "QtFontDatabaseSupport",
]:
    opts += [
        "-I" + str(includes / mod),
        "-I" + str(includes / mod / v),
        "-I" + str(includes / mod / v / mod),
    ]
opts += ["-I" + str(base / "usr/include"), "-I" + str(base / "usr/include/libdrm")]
defs = ["-DQT_PLUGIN", "-DQT_NO_DEBUG", "-DQT_WAYLANDCLIENT_LIB", "-DQT_GUI_LIB", "-DQT_CORE_LIB"]
flags = [
    "--sysroot=" + str(base),
    "-fPIC",
    "-O2",
    "-fvisibility=hidden",
    "-Werror",
    "-D_FORTIFY_SOURCE=3",
    "-fstack-protector-strong",
    "-ffile-prefix-map=" + str(tree) + "=/usr/src/qtwayland",
    "-ffile-prefix-map=" + str(sdk) + "=/usr/src/qtwayland-plugin/sdk",
    "-ffile-prefix-map=" + str(out) + "=/usr/src/qtwayland-plugin",
]
qemu = ["qemu-aarch64-static", "-L", str(target)]
scanner = qemu + [sdk / "usr/lib/qt5/bin/qtwaylandscanner"]
moc = qemu + [sdk / "usr/lib/qt5/bin/moc"]


def run(args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


pro = next(src.glob("*.pro")).read_text()
inputs = []
for name in re.findall(r"[.]{2}/[.]{2}/[.]{2}/3rdparty/protocol/([\w-]+).xml", pro):
    xml = tree / "src/3rdparty/protocol" / (name + ".xml")
    for what, kind in [("client-header", "h"), ("private-code", "c")]:
        output = obj / ("wayland-" + name + "-client-protocol." + kind)
        run(["wayland-scanner", what, xml, output])
        if kind == "c":
            inputs.append(output)
    for what, kind in [("client-header", "h"), ("client-code", "cpp")]:
        output = obj / ("qwayland-" + name + "." + kind)
        with output.open("wb") as f:
            run(scanner + [what, xml], stdout=f)
        if kind == "cpp":
            inputs.append(output)
for f in [*src.glob("*.h"), src / "main.cpp"]:
    if "Q_OBJECT" in f.read_text():
        output = obj / (("moc_" + f.stem + ".cpp") if f.suffix == ".h" else "main.moc")
        run(moc + defs + opts + [f, "-o", output])
        if f.suffix == ".h":
            inputs.append(output)
inputs += list(src.glob("*.cpp"))


def compile(f):
    output = obj / (f.name + ".o")
    if f.suffix == ".cpp":
        run(
            [
                arch + "-g++",
                "-std=c++17",
                "-fvisibility-inlines-hidden",
                *flags,
                *defs,
                *opts,
                "-c",
                f,
                "-o",
                output,
            ]
        )
    else:
        run([arch + "-gcc", "-std=gnu11", *flags, *opts, "-c", f, "-o", output])
    return output


objects = list(ThreadPoolExecutor(max_workers=5).map(compile, inputs))
lib = target / "usr/lib" / arch
run(
    [
        arch + "-g++",
        "-shared",
        "--sysroot=" + str(base),
        "-B" + str(base / "usr/lib" / arch),
        "-Wl,-z,relro,-z,now,-z,defs",
        "-Wl,-rpath-link," + str(lib),
        *objects,
        *[
            str(lib / name)
            for name in (
                "libQt5WaylandClient.so.5",
                "libQt5Gui.so.5",
                "libQt5Core.so.5",
                "libwayland-client.so.0",
                "libxkbcommon.so.0",
            )
        ],
        "-o",
        so,
    ]
)
print("sha256 " + hashlib.sha256(so.read_bytes()).hexdigest(), flush=True)
