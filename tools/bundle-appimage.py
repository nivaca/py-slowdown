#!/usr/bin/env python3
"""Hace una AppImage de py-slowdown, para Linux:

    uv run python tools/bundle-appimage.py [-o CARPETA] [--python APPIMAGE]
                                          [--python-version 3.14] [--appimagetool APPIMAGE]

La AppImage es build/release/py-slowdown-VERSIÓN-x86_64.AppImage (la versión de
pyproject.toml; --output da otra carpeta). Lleva un Python propio (uno
reubicable del proyecto python-appimage, https://github.com/niess/python-appimage),
con py-slowdown y todo lo que necesita instalado dentro (PyAV con su FFmpeg,
NumPy, sounddevice, PySide6), y el Rubber Band y el PortAudio que compila
tools/build-libs.py; así corre en cualquier Linux reciente (glibc 2.34 o
posterior: Ubuntu 22.04, Debian 12, Fedora 35 y posteriores) sin instalar nada.
Lleva también, en opt/x11-libs, las bibliotecas de X11 que Qt 6.5 y posteriores
piden y que muchos sistemas no traen (libxcb-cursor y otras, de Debian 10), que
packaging/appimage/x11_libs.py carga solo si faltan.

    py-slowdown.AppImage [ARCHIVO]     la ventana, con ARCHIVO abierto

Lo que necesita se descarga la primera vez y queda en la caché del usuario
(~/.cache/py-slowdown-build): el Python y appimagetool
(https://github.com/AppImage/appimagetool). El wheel del programa lo hace
"uv build", y sus dependencias vienen de PyPI (por eso hace falta la red);
las dos bibliotecas las hace tools/build-libs.py (en build/libs) si todavía
no están.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "build" / "release"  # (not dist/, which keeps only the RPM)
APP_ID = "py-slowdown"
ARCH = "x86_64"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]

# The Python put in the AppImage (python-appimage has one release per version,
# with an AppImage per manylinux; PySide6 needs glibc 2.34 anyway).
PYTHON = "3.14"
PYTHON_RELEASES = "https://api.github.com/repos/niess/python-appimage/releases/tags/python{version}"
MANYLINUX = ("manylinux_2_28", "manylinux2014")
APPIMAGETOOL = f"https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-{ARCH}.AppImage"

# Parts of PySide6/Qt the program doesn't use (QML/Quick, the designer and
# other tools, headers, type stubs), left out to make the AppImage smaller.
PRUNE = [
    "PySide6/Qt/qml", "PySide6/Qt/libexec", "PySide6/include", "PySide6/typesystems", "PySide6/glue",
    "PySide6/scripts", "PySide6/examples", "PySide6/doc",
    "PySide6/designer", "PySide6/assistant", "PySide6/linguist", "PySide6/lrelease", "PySide6/lupdate",
    "PySide6/qmlformat", "PySide6/qmllint", "PySide6/qmlls", "PySide6/qmlcachegen", "PySide6/qmlimportscanner",
    "PySide6/qmltyperegistrar", "PySide6/balsam", "PySide6/balsamui", "PySide6/svgtoqml", "PySide6/qsb",
    "PySide6/rcc", "PySide6/uic", "PySide6/Qt/plugins/designer", "PySide6/Qt/plugins/qmltooling",
    "PySide6/Qt/plugins/qmllint",
]
PRUNE_GLOBS = ["PySide6/*.pyi", "PySide6/Qt/lib/libQt6Designer*", "PySide6/Qt/lib/libQt6Qml*",
               "PySide6/Qt/lib/libQt6Quick*", "PySide6/Qt/lib/libQt6ShaderTools*", "PySide6/Qt/lib/libQt6Help*",
               "PySide6/QtQml*", "PySide6/QtQuick*", "PySide6/QtDesigner*", "PySide6/QtHelp*",
               "PySide6/Qt/translations/assistant_*", "PySide6/Qt/translations/designer_*",
               "PySide6/Qt/translations/linguist_*", "PySide6/Qt/translations/qtdeclarative_*",
               "PySide6/Qt/translations/qt_help_*"]

DESKTOP = (ROOT / "packaging" / f"{APP_ID}.desktop").read_text(encoding="utf-8")

# Las bibliotecas de X11 que Qt 6.5 y posteriores pide (libxcb-cursor y las demás de xcb-util, libxkbcommon-x11)
# y que un Ubuntu 22.04 recién instalado no tiene: sin ellas la ventana no se abre ("no Qt platform plugin could
# be initialized"). Vienen de Debian 10 (glibc 2.28), fijadas por su SHA-256.
DEBIAN = "https://archive.debian.org/debian/"
X11_DEBS = (
    ("pool/main/x/xcb-util/libxcb-util0_0.3.8-3+b2_amd64.deb",
     "175287e26cf38c72c8bbdb3fb1ce8bbea6bd8d5663b6c1cd24795df09da68f5d"),
    ("pool/main/x/xcb-util/libxcb-util1_0.4.0-1+b1_amd64.deb",
     "4c48af51fb2ac1be0490067e7450aeda27bf6c6c395165de02199eee4835336f"),
    ("pool/main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1+b1_amd64.deb",
     "be4b38a63e65c84e2f1322f044d05a9baa677e0f3dc68b742a0a109a3ff40ae9"),
    ("pool/main/x/xcb-util-image/libxcb-image0_0.4.0-1+b2_amd64.deb",
     "ba84ffa64521f1cb49d672f8fb6d8761097239500b17cd7ce591c952f0529ec3"),
    ("pool/main/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4_amd64.deb",
     "bab731cd0143303f77461dd0a03ad20807bd3d767d5d6af6a11ff99c3b7aeac3"),
    ("pool/main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1_amd64.deb",
     "f323194cb04cd4e5ae064fafec39db6dcf8a431cbd65a0bc53fa6c359862d8ff"),
    ("pool/main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1+b2_amd64.deb",
     "aed1436db9a3e63b10d00c4ed16248b5c82b5dd2963a83a761f406af65eb4b49"),
    ("pool/main/libx/libxcb/libxcb-xkb1_1.13.1-2_amd64.deb",
     "9e5d709c0644ec44b4d73a7fcb48f87e3d0885fc1adaeb419dc6cc2394934754"),
    # (libxkbcommon and its x11 library go together, of the same version)
    ("pool/main/libx/libxkbcommon/libxkbcommon0_0.8.2-1_amd64.deb",
     "a93729f1d325598ad9c6a7ffe00c464fbe276181a3a124855041c1e303175f0c"),
    ("pool/main/libx/libxkbcommon/libxkbcommon-x11-0_0.8.2-1_amd64.deb",
     "ba870cd0d5960ca62afa72e41b43ef24aec0f48f33f3f48e64dda6109e150f61"),
)
# Their folder in the AppDir (also in the .run and the .deb, made from it), and the hook that loads them,
# appended to the sitecustomize.py of the bundled Python
X11_FOLDER = "opt/x11-libs"
X11_HOOK = ROOT / "packaging" / "appimage" / "x11_libs.py"
LIBS = ("librubberband.so", "libportaudio.so.2")  # (made by tools/build-libs.py)

# %(python)s: the interpreter, relative to the AppDir
APPRUN = r"""#!/bin/bash
#  Starts py-slowdown in the AppImage (made by tools/bundle-appimage.py).
ROOT="$(dirname "$(readlink -f -- "$0")")"
export APPDIR="${APPDIR:-$ROOT}"
PYTHON="$APPDIR/%(python)s"
#  (the AppImage cannot be written to)
export PYTHONDONTWRITEBYTECODE=1
#  Only what is inside the AppImage: not the user's site-packages, nor
#  another Python's settings
export PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP VIRTUAL_ENV
#  Firefox's extension 'Open in py-slowdown' runs the bridge this way
#  (the launcher that 'py-slowdown firefox-bridge install' writes)
if [ "$1" = "--firefox-host" ]; then
    shift
    exec "$PYTHON" -m py_slowdown.bridge "$@"
fi
exec "$PYTHON" -m py_slowdown "$@"
"""


def say(text: str):
    print(text, file=sys.stderr, flush=True)


def name() -> str:
    return f"{APP_ID}-{VERSION}-{ARCH}.AppImage"


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    path = base / "py-slowdown-build"
    path.mkdir(parents=True, exist_ok=True)
    return path


def download(url: str, path: Path) -> Path:
    """Download URL into PATH (unless it is there already)."""
    if not path.is_file():
        say(f"Downloading {url} ...")
        tmp = path.with_name(path.name + ".tmp")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(tmp, path)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def python_appimage(version: str) -> Path:
    """The Python AppImage of VERSION, for the newest manylinux there is one for."""
    url = PYTHON_RELEASES.format(version=version)
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as r:
        assets = json.load(r)["assets"]
    tag = "cp" + version.replace(".", "")
    for manylinux in MANYLINUX:
        end = f"-{tag}-{tag}-{manylinux}_{ARCH}.AppImage"  # (not the free-threaded cp3XXt)
        found = [a["browser_download_url"] for a in assets if a["name"].endswith(end)]
        if found:
            return download(found[0], cache_dir() / found[0].rsplit("/", 1)[1])
    raise OSError(f"there is no Python {version} AppImage at {url}")


def deb_files(deb: bytes) -> dict[str, bytes]:
    """{path: contents} of the files and links (as b'link:TARGET') in the data of the Debian package DEB."""
    if not deb.startswith(b"!<arch>\n"):
        raise OSError("not a Debian package")
    at, data = 8, None
    # Un archivo ar: cabeceras de 60 bytes, y cada miembro ocupa un número par
    while at + 60 <= len(deb):
        name = deb[at:at + 16].decode("ascii").strip().rstrip("/")
        size = int(deb[at + 48:at + 58].decode("ascii").strip())
        if name.startswith("data.tar"):
            data = deb[at + 60:at + 60 + size]
        at += 60 + size + (size % 2)
    if data is None:
        raise OSError("not a Debian package")
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            path = m.name.lstrip("./")
            if m.issym():
                out[path] = b"link:" + m.linkname.encode()
            elif m.isfile():
                out[path] = t.extractfile(m).read()
    return out


def x11_libs(folder: Path):
    """The libraries of X11_DEBS in FOLDER, each under its soname (libxcb-cursor.so.0), and the copyright
    notice of each package in FOLDER/copyright/; downloaded if need be, and checked against their sums."""
    folder.mkdir(parents=True, exist_ok=True)
    for path, sha256 in X11_DEBS:
        deb = download(DEBIAN + path, cache_dir() / path.rsplit("/", 1)[1])
        data = deb.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha256:
            deb.unlink()  # (que la próxima vez se baje de nuevo)
            raise OSError(f"{deb} does not have the expected SHA-256 sum")
        files = deb_files(data)
        # El aviso de copyright y licencia del paquete va con las copias
        package = Path(path).name.split("_")[0]
        notice = files.get(f"usr/share/doc/{package}/copyright")
        if notice is not None and not notice.startswith(b"link:"):
            (folder / "copyright").mkdir(exist_ok=True)
            (folder / "copyright" / package).write_bytes(notice)
        for name, contents in files.items():
            # El soname es un enlace (libxcb-cursor.so.0 -> libxcb-cursor.so.0.0.0): se copia el archivo
            # al que apunta, con ese nombre
            base = name.rsplit("/", 1)[-1]
            if not re.fullmatch(r"lib[\w+-]+\.so\.\d+", base):
                continue
            if contents.startswith(b"link:"):
                contents = files.get(os.path.normpath(os.path.join(os.path.dirname(name), contents[5:].decode())))
            if contents is not None:
                (folder / base).write_bytes(contents)


def add_x11_libs(appdir: Path, site: Path):
    """The X11 libraries in APPDIR/opt/x11-libs, and the hook that loads them (only those the system lacks)
    at the end of the sitecustomize.py of SITE."""
    say("Adding the X11 libraries that Qt needs ...")
    x11_libs(appdir / X11_FOLDER)
    custom = site / "sitecustomize.py"
    old = custom.read_text(encoding="utf-8").rstrip("\n") + "\n\n\n" if custom.exists() else ""
    custom.write_text(old + X11_HOOK.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")


def wheel(folder: Path) -> Path:
    """The program's wheel, made with uv build."""
    if not shutil.which("uv"):
        raise OSError("uv is needed to make the wheel (https://docs.astral.sh/uv/)")
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(folder)], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    found = sorted(folder.glob(f"py_slowdown-{VERSION}-*.whl"))
    if not found:
        raise OSError("uv build made no wheel")
    return found[0]


def make_appdir(appdir: Path, whl: Path, libs: Path):
    """Turn the AppDir of the Python into that of py-slowdown."""
    pythons = [p for p in sorted(appdir.glob("opt/python3*/bin/python3.*")) if not p.name.endswith("-config")]
    if not pythons:
        raise OSError(f"there is no Python in {appdir}")
    python = pythons[0]
    say(f"Installing py-slowdown and its dependencies into {python.relative_to(appdir)} ...")
    # Everything must go inside: pip must not see packages of the user's
    # site-packages (or another environment) as already installed.
    env = clean_env()
    subprocess.run([str(python), "-s", "-m", "pip", "install", "--isolated", "--no-cache-dir",
                    "--no-warn-script-location", "--disable-pip-version-check", "--quiet",
                    str(whl)], check=True, env=env)
    site = next(appdir.glob("opt/python3*/lib/python3.*/site-packages"))
    # Rubber Band y PortAudio, los de tools/build-libs.py: rubberband.py y engine.py los buscan en lib/.
    lib = site / "py_slowdown" / "lib"
    lib.mkdir(exist_ok=True)
    for name in LIBS:
        shutil.copy2(libs / name, lib / name)
    for rel in PRUNE:
        path = site / rel
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    for pattern in PRUNE_GLOBS:
        for path in site.glob(pattern):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    # Las bibliotecas de X11 que Qt pide y muchos sistemas no tienen
    add_x11_libs(appdir, site)
    # Out with what makes it the Python's AppImage
    for pattern in ("AppRun", "*.desktop", "*.png", "*.svg", ".DirIcon", "usr/share/applications",
                    "usr/share/metainfo"):
        for path in appdir.glob(pattern):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
    apprun = appdir / "AppRun"
    apprun.write_text(APPRUN % {"python": python.relative_to(appdir)},
                      encoding="utf-8", newline="\n")
    apprun.chmod(0o755)
    (appdir / f"{APP_ID}.desktop").write_text(DESKTOP, encoding="utf-8", newline="\n")
    icons = ROOT / "src" / "py_slowdown" / "icons" / "linux" / "hicolor"
    shutil.copy2(icons / "256x256" / "apps" / f"{APP_ID}.png", appdir / f"{APP_ID}.png")
    os.symlink(f"{APP_ID}.png", appdir / ".DirIcon")
    shutil.copytree(icons, appdir / "usr" / "share" / "icons" / "hicolor", dirs_exist_ok=True)
    # El tipo de los .slx, para el instalador (.run), que lo copia en share/mime/packages
    mime = appdir / "usr" / "share" / "mime" / "packages"
    mime.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "packaging" / f"{APP_ID}-mime.xml", mime / f"{APP_ID}.xml")


def clean_env(**extra) -> dict:
    """The environment without anything that would make a Python look outside its own folders."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTHON", "PIP_", "VIRTUAL_ENV", "UV_", "CONDA"))}
    env.update(PYTHONNOUSERSITE="1", **extra)
    return env


def check_imports(appdir: Path):
    """Stop if the bundled Python can't do, on its own, what the program needs: read a file, stretch it,
    and find PortAudio (no sound card is needed for that)."""
    python = next(p for p in sorted(appdir.glob("opt/python3*/bin/python3.*")) if not p.name.endswith("-config"))
    code = ("import av, numpy, PySide6, tempfile, wave, os; "
            "from py_slowdown import rubberband, engine, window; "
            "from py_slowdown.audio import Audio; from py_slowdown.engine import Renderer; "
            "d = tempfile.mkdtemp(); p = os.path.join(d, 't.wav'); w = wave.open(p, 'wb'); "
            "w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100); "
            "w.writeframes((numpy.sin(numpy.arange(88200) / 7) * 9000).astype('<i2').repeat(2).tobytes()); "
            "w.close(); a = Audio(p); a.wait(); r = Renderer(a); r.set_speed(0.5); "
            "n = sum(len(b.frames) for b in iter(lambda: r.render()[0], None)); assert n > 150000, n; "
            "sd = engine.sounddevice(); assert 'py_slowdown' in sd._libname, sd._libname; "
            "lib = rubberband.library()._name; assert 'py_slowdown' in lib, lib; "
            "print(av.__version__, numpy.__version__, PySide6.__version__, sd.get_portaudio_version()[1])")
    r = subprocess.run([str(python), "-s", "-c", code], check=False, capture_output=True, text=True,
                       env=clean_env(QT_QPA_PLATFORM="offscreen", APPDIR=str(appdir), PY_SLOWDOWN_DECODER="av"))
    if r.returncode != 0:
        raise OSError(f"the bundled Python cannot run the program:\n{r.stderr.strip()}")
    say(f"Bundled PyAV, NumPy, PySide6, PortAudio: {r.stdout.strip()} (a file read, and stretched to 0.5x)")


def smoke_test(appimage: Path):
    """Run the AppImage as a user with nothing installed would: an empty home folder."""
    with tempfile.TemporaryDirectory() as home:
        env = clean_env(HOME=home, XDG_CONFIG_HOME=f"{home}/.config", XDG_CACHE_HOME=f"{home}/.cache",
                        XDG_DATA_HOME=f"{home}/.local/share", APPIMAGE_EXTRACT_AND_RUN="1")
        r = subprocess.run([str(appimage), "--version"], check=False, capture_output=True, text=True, env=env,
                           cwd=home)
        if r.returncode != 0 or VERSION not in r.stdout:
            raise OSError(f"the AppImage failed (--version):\n{(r.stderr or r.stdout).strip()}")
    say("The AppImage runs on its own (empty home folder): --version.")


def open_to_all(appdir: Path):
    """Let everyone read the AppDir: folders 0755, files 0644, or 0755 if they can be run."""
    for folder, dirs, names in os.walk(appdir):
        for d in dirs:
            p = Path(folder, d)
            if not p.is_symlink():
                p.chmod(0o755)
        for n in names:
            p = Path(folder, n)
            if not p.is_symlink():
                p.chmod(0o755 if p.stat().st_mode & stat.S_IXUSR else 0o644)
    appdir.chmod(0o755)


def libraries(folder: Path) -> Path:
    """The folder with the libraries of tools/build-libs.py, made now if they are not there."""
    if not all((folder / name).is_file() for name in LIBS):
        subprocess.run([sys.executable, str(ROOT / "tools" / "build-libs.py"), "-o", str(folder)], check=True)
    return folder


def bundle(output: Path, python: Path | None = None, appimagetool: Path | None = None,
           version: str = PYTHON, libs: Path = ROOT / "build" / "libs") -> Path:
    libs = libraries(libs)
    python = python or python_appimage(version)
    appimagetool = appimagetool or download(APPIMAGETOOL, cache_dir() / Path(APPIMAGETOOL).name)
    path = output / name()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run([str(python.resolve()), "--appimage-extract"], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL)
        appdir = tmp / "squashfs-root"
        make_appdir(appdir, wheel(tmp / "wheel"), libs)
        check_imports(appdir)
        open_to_all(appdir)
        # (without FUSE, as in a container, the tool runs extracted)
        env = dict(os.environ, ARCH=ARCH, APPIMAGE_EXTRACT_AND_RUN="1")
        tmp_out = path.with_name(path.name + ".tmp")
        subprocess.run([str(appimagetool.resolve()), "--no-appstream", "--comp", "zstd", str(appdir),
                        str(tmp_out)], check=True, env=env, stdout=subprocess.DEVNULL)
    os.replace(tmp_out, path)
    smoke_test(path)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tools/bundle-appimage.py",
                                     description=f"Make an AppImage of py-slowdown: {name()}, with a Python of "
                                                 "its own.")
    parser.add_argument("-o", "--output", type=Path, default=None,
                        help="the folder to write it in (default: build/release/)")
    parser.add_argument("--python", type=Path, metavar="APPIMAGE",
                        help="the Python AppImage to use (default: one of python-appimage, downloaded)")
    parser.add_argument("--python-version", default=PYTHON, metavar="VERSION",
                        help=f"the version of Python to download (default: {PYTHON})")
    parser.add_argument("--appimagetool", type=Path, metavar="APPIMAGE",
                        help="the appimagetool to use (default: downloaded)")
    args = parser.parse_args(argv)
    if not sys.platform.startswith("linux"):
        sys.exit("bundle-appimage.py: AppImages are made on Linux")
    output = (args.output or DIST).resolve()  # (la prueba final corre la AppImage desde otra carpeta)
    output.mkdir(parents=True, exist_ok=True)
    try:
        path = bundle(output, args.python, args.appimagetool, args.python_version)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, StopIteration) as e:
        sys.exit(f"bundle-appimage.py: {e}")
    print(f"Wrote {path} ({path.stat().st_size / 1e6:.1f} MB).")


if __name__ == "__main__":
    main()
