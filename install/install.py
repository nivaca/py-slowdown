#!/usr/bin/env python3
# py-slowdown: Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# SPDX-License-Identifier: GPL-3.0-or-later (see LICENSE)
"""Instala py-slowdown desde esta carpeta de su código fuente, para este usuario,
en Linux o macOS, para correr con Python (3.14 o posterior): no se construye
ningún binario.

    install/install.sh                    instalar, o actualizar
    install/install.sh --python PYTHON    con ese Python
    install/install.sh --uninstall        quitar lo que instaló

install.sh busca el Python y ejecuta este archivo con él; también puede
ejecutarse directamente con un Python 3.14 o posterior (python3.14
install/install.py). Hace un entorno virtual propio e instala en él
py-slowdown, con PyAV, NumPy, sounddevice y PySide6 de PyPI (así que la
primera vez necesita internet):

* Linux: ~/.local/share/py-slowdown/venv, una entrada del menú, sus iconos y
  el tipo de los archivos .slx;
* macOS: ~/Library/Application Support/py-slowdown/venv, y
  ~/Applications/py-slowdown.app, para arrancarlo desde el Finder, el
  Launchpad o Spotlight, y para abrir con él los archivos de audio (Abrir
  con).

En los dos, la orden py-slowdown se enlaza en ~/bin, si esa carpeta existe,
o si no en ~/.local/bin. Nada necesita root, nada se pone en otro lugar, y
la configuración nunca se toca. Del sistema necesita la biblioteca Rubber
Band y (en Linux) PortAudio:

    Fedora: sudo dnf install rubberband-libs portaudio
    Debian, Ubuntu: sudo apt install librubberband3 libportaudio2 (antes: librubberband2)
    macOS: brew install rubberband
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MINIMUM = (3, 14)
if sys.version_info < MINIMUM:
    sys.exit("install.py: py-slowdown needs Python 3.14 or later; this is %s (%s)"
             % (sys.version.split()[0], sys.executable))

NAME = "py-slowdown"
# The description of --help (the module docstring is the Spanish one)
DESCRIPTION = ("Install py-slowdown from this folder of its source, for this user, on Linux or macOS, "
               "to run with Python (3.14 or later): no binaries are built. It makes a virtual environment "
               "of its own, with PyAV, NumPy, sounddevice and PySide6 from PyPI (so it needs internet the "
               "first time), links the command py-slowdown in ~/bin (if that folder exists) or "
               "~/.local/bin, and adds a menu entry (Linux) or ~/Applications/py-slowdown.app (macOS). "
               "Nothing needs root; the settings are never touched. It needs, from the system, the Rubber "
               "Band Library and (on Linux) PortAudio: Fedora: sudo dnf install rubberband-libs portaudio; "
               "Debian, Ubuntu: sudo apt install librubberband3 libportaudio2 (older: librubberband2); "
               "macOS: brew install rubberband.")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ICONS = ROOT / "src" / "py_slowdown" / "icons" / "linux" / "hicolor"
LSREGISTER = Path("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
                  "/Support/lsregister")
COMMANDS = (NAME,)  # (the window)


def say(text: str) -> None:
    print(f"==> {text}", flush=True)


def echo(text: str = "", error: bool = False) -> None:
    print(text, file=sys.stderr if error else sys.stdout, flush=True)


def die(text: str) -> None:
    raise SystemExit(f"install.py: {text}")


# ------------------------------------------------------------------ dónde

def system() -> str:
    """'linux' o 'macos'; en otro sistema, se detiene."""
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    die("this is for Linux and macOS; on Windows, use install\\install.bat")


def data_home() -> Path:
    # una XDG_DATA_HOME vacía cuenta como no puesta, como en el shell
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def places(kind: str | None = None) -> dict[str, Path]:
    """The folders and files of the installation, for KIND ('linux' or 'macos')."""
    kind = kind or system()
    where = {}
    if kind == "macos":
        where["data"] = Path.home() / "Library" / "Application Support" / NAME
        where["app"] = Path.home() / "Applications" / f"{NAME}.app"
    else:
        where["data"] = data_home() / NAME
        where["applications"] = data_home() / "applications"
        where["hicolor"] = data_home() / "icons" / "hicolor"
        where["mime"] = data_home() / "mime"
    where["venv"] = where["data"] / "venv"
    # ~/bin si existe; si no, ~/.local/bin
    home_bin = Path.home() / "bin"
    where["bin"] = home_bin if home_bin.is_dir() else Path.home() / ".local" / "bin"
    return where


# ------------------------------------------------------------------ Python

def good_python(python: str) -> bool:
    """Whether PYTHON is a Python 3.14 or later, with venv and pip."""
    try:
        return subprocess.run([python, "-c", "import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 14))"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def no_python(kind: str) -> None:
    """Explain how to get a Python, and stop (as install.sh does)."""
    lines = ["install.py: py-slowdown needs Python 3.14 or later, with venv and pip."]
    if kind == "macos":
        lines += ["  Install it from https://www.python.org/downloads/macos/ or with Homebrew",
                  "  (brew install python@3.14), and run this again."]
    else:
        lines += ["  Install it with the system's packages (Fedora: sudo dnf install python3;",
                  "  Debian and Ubuntu: sudo apt install python3.14 python3.14-venv, if the",
                  "  release has it), or with uv (uv python install 3.14), and run this again,",
                  "  giving it with --python if it isn't on the PATH as python3.14."]
    raise SystemExit("\n".join(lines))


def missing_libraries(kind: str) -> None:
    """Say which libraries of the system it needs, and stop."""
    lines = ["install.py: py-slowdown was installed, but it needs the Rubber Band Library (version 3 or",
             "  later) and PortAudio from the system, and one of them was not found. Install them:"]
    if kind == "macos":
        lines += ["  brew install rubberband"]
    else:
        lines += ["  Fedora: sudo dnf install rubberband-libs portaudio",
                  "  Debian, Ubuntu: sudo apt install librubberband3 libportaudio2 (older releases: librubberband2)"]
    lines += ["  and run this again."]
    raise SystemExit("\n".join(lines))


# Lo que prueba, con el Python del entorno, que se hallan Rubber Band y PortAudio. Que falte
# PortAudio es un error; que no haya servidor de sonido (una máquina sin sonido) no lo es:
# suena en cuanto lo haya.
CHECK_LIBRARIES = """
from py_slowdown import engine, rubberband
rubberband.library()
try:
    engine.sounddevice()
except OSError:
    raise
except Exception:
    pass
"""


def run(*command) -> None:
    """Run COMMAND; if it fails, stop with its exit code (as set -e did)."""
    result = subprocess.run([str(c) for c in command])
    if result.returncode:
        raise SystemExit(result.returncode)


def quiet(*command) -> None:
    """Run COMMAND if it is installed, without its output; its failure doesn't matter."""
    if shutil.which(str(command[0])) or Path(command[0]).is_file():
        subprocess.run([str(c) for c in command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ------------------------------------------------------------------ instalar

def on_path(folder: Path) -> bool:
    # la carpeta tal cual, entre las del PATH (sin resolver enlaces)
    return str(folder) in os.environ.get("PATH", "").split(":")


def link_command(command: str, where: dict[str, Path]) -> None:
    """Link COMMAND (py-slowdown) of the environment in the bin folder."""
    folder, target = where["bin"], where["venv"] / "bin" / command
    link = folder / command
    folder.mkdir(parents=True, exist_ok=True)
    if link.is_symlink():
        # otro enlace: se reemplaza, y se dice si apuntaba a otro sitio
        if os.readlink(link) != str(target):
            echo(f"  (replacing {link}, which pointed to {os.readlink(link)})")
        link.unlink()
        link.symlink_to(target)
    elif link.exists():
        echo(f"  {link} exists and is not a link: it was left as it is.", error=True)
        return
    else:
        link.symlink_to(target)
    echo(f"  the command: {link}")
    if not on_path(folder):
        echo(f"  ({folder} is not on your PATH: add it, or run {target})")


def desktop_entry(venv: Path) -> str:
    """The menu entry of packaging/, with the window of the environment as its Exec."""
    text = (ROOT / "packaging" / f"{NAME}.desktop").read_text(encoding="utf-8")
    exec_line = f'Exec="{venv}/bin/{NAME}" %f'
    # every line Exec=, as sed did (a lambda, so the path is not read as a pattern)
    return re.sub(r"(?m)^Exec=.*$", lambda m: exec_line, text)


def menu_linux(where: dict[str, Path]) -> None:
    applications, hicolor = where["applications"], where["hicolor"]
    applications.mkdir(parents=True, exist_ok=True)
    entry = applications / f"{NAME}.desktop"
    entry.write_text(desktop_entry(where["venv"]), encoding="utf-8")
    # los iconos de cada tamaño, en el tema hicolor del usuario
    for folder in sorted(ICONS.glob("*/apps")):
        size = folder.parent.name
        (hicolor / size / "apps").mkdir(parents=True, exist_ok=True)
        for icon in sorted(folder.glob(f"{NAME}.*")):
            shutil.copy(icon, hicolor / size / "apps" / icon.name)
    quiet("update-desktop-database", "-q", applications)
    quiet("gtk-update-icon-cache", "-q", "-t", hicolor)
    # (the type of the .slx files, the settings of each recording: they open in py-slowdown)
    (where["mime"] / "packages").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "packaging" / f"{NAME}-mime.xml", where["mime"] / "packages" / f"{NAME}.xml")
    quiet("update-mime-database", where["mime"])
    echo(f"  the menu entry: {entry}")


# The Info.plist of the application on macOS (the same text install.sh wrote)
INFO_PLIST = """\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>{name}</string>
    <key>CFBundleDisplayName</key><string>{name}</string>
    <key>CFBundleIdentifier</key><string>io.github.nivaca.py-slowdown</string>
    <key>CFBundleVersion</key><string>{version}</string>
    <key>CFBundleShortVersionString</key><string>{version}</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleExecutable</key><string>{name}</string>
    <key>CFBundleIconFile</key><string>{name}</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>CFBundleDocumentTypes</key>
    <array>
        <dict>
            <key>CFBundleTypeName</key><string>Audio file</string>
            <key>CFBundleTypeRole</key><string>Viewer</string>
            <key>LSHandlerRank</key><string>Alternate</string>
            <key>CFBundleTypeExtensions</key><array><string>mp3</string><string>m4a</string><string>mp4</string><string>flac</string><string>wav</string><string>aiff</string><string>ogg</string><string>opus</string></array>
        </dict>
        <dict>
            <key>CFBundleTypeName</key><string>py-slowdown settings of a recording</string>
            <key>CFBundleTypeRole</key><string>Editor</string>
            <key>LSHandlerRank</key><string>Owner</string>
            <key>LSItemContentTypes</key><array><string>io.github.nivaca.py-slowdown.settings</string></array>
        </dict>
    </array>
    <key>UTExportedTypeDeclarations</key>
    <array>
        <dict>
            <key>UTTypeIdentifier</key><string>io.github.nivaca.py-slowdown.settings</string>
            <key>UTTypeDescription</key><string>py-slowdown settings of a recording</string>
            <key>UTTypeConformsTo</key><array><string>public.xml</string></array>
            <key>UTTypeTagSpecification</key>
            <dict>
                <key>public.filename-extension</key><array><string>slx</string></array>
                <key>public.mime-type</key><array><string>application/x-py-slowdown</string></array>
            </dict>
        </dict>
    </array>
</dict>
</plist>
"""

# Los tamaños del .icns: (nombre en el iconset, tamaño del PNG de hicolor)
ICONSET = [(f"icon_{s}x{s}.png", s) for s in (16, 32, 128, 256, 512)] + [
    ("icon_16x16@2x.png", 32), ("icon_32x32@2x.png", 64), ("icon_128x128@2x.png", 256),
    ("icon_256x256@2x.png", 512)]


def app_macos(where: dict[str, Path], version: str | None = None) -> None:
    """~/Applications/py-slowdown.app: a script that starts the window, its Info.plist and its icon."""
    app, venv = where["app"], where["venv"]
    if version is None:
        version = subprocess.run([str(venv / "bin" / "python"), "-c",
                                  "import py_slowdown; print(py_slowdown.__version__)"],
                                 capture_output=True, text=True, check=True).stdout.strip()
    shutil.rmtree(app, ignore_errors=True)
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "Resources").mkdir(parents=True)
    # (a script, not a binary: it starts py-slowdown with the Python of its environment)
    starter = app / "Contents" / "MacOS" / NAME
    starter.write_text(f'#!/bin/sh\nexec "{venv}/bin/python" -m py_slowdown "$@"\n', encoding="utf-8")
    starter.chmod(0o755)
    (app / "Contents" / "Info.plist").write_text(INFO_PLIST.format(name=NAME, version=version), encoding="utf-8")
    if shutil.which("iconutil"):
        # el iconset, en una carpeta temporal, y de él el .icns
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / f"{NAME}.iconset"
            iconset.mkdir()
            for name, size in ICONSET:
                shutil.copy(ICONS / f"{size}x{size}" / "apps" / f"{NAME}.png", iconset / name)
            subprocess.run(["iconutil", "-c", "icns", "-o", str(app / "Contents" / "Resources" / f"{NAME}.icns"),
                            str(iconset)])
    os.utime(app)  # (so that the Finder shows the new icon)
    # (the Finder then offers it to open audio files, in Open With)
    if os.access(LSREGISTER, os.X_OK):
        subprocess.run([str(LSREGISTER), "-f", str(app)])
    echo(f"  the application: {app}")


def install(python: str | None) -> None:
    kind = system()
    if not ((ROOT / "pyproject.toml").is_file() and (ROOT / "src" / "py_slowdown").is_dir()):
        die("run it from the folder of py-slowdown's source (cloned, or the zip unpacked)")
    # el Python dado con --python, o el que corre este archivo
    if python is None:
        python = sys.executable
    elif not good_python(python):
        no_python(kind)
    where = places(kind)
    venv = where["venv"]
    version = subprocess.run([python, "-c", "import sys; print(sys.version.split()[0])"],
                             capture_output=True, text=True).stdout.strip()
    say(f"Python: {python} ({version})")
    say(f"Making the environment: {venv}")
    # el entorno se hace de nuevo cada vez (--clear), y así una actualización empieza limpia
    where["data"].mkdir(parents=True, exist_ok=True)
    run(python, "-m", "venv", "--clear", venv)
    say("Installing py-slowdown, PyAV, NumPy, sounddevice and PySide6 in it (this takes a while the first time)")
    run(venv / "bin" / "python", "-m", "pip", "install", "--quiet", "--upgrade", "pip")
    # py-slowdown mismo, desde esta carpeta, con sus dependencias
    run(venv / "bin" / "python", "-m", "pip", "install", "--quiet", ROOT)
    say("Checking that it starts, and finds Rubber Band and PortAudio")
    run(venv / "bin" / NAME, "--version")
    # sin Rubber Band o sin PortAudio, se dice cómo instalarlos (el entorno ya quedó hecho)
    if subprocess.run([str(venv / "bin" / "python"), "-c", CHECK_LIBRARIES]).returncode:
        missing_libraries(kind)
    # la orden, y luego el menú (Linux) o la aplicación (macOS)
    say("Installed:")
    for command in COMMANDS:
        link_command(command, where)
    if kind == "macos":
        app_macos(where)
    else:
        menu_linux(where)
    echo()
    echo(f"Run it with: {NAME} [FILE], or from the menu of applications.")
    echo("To update it, run this again after updating the source; to remove it,")
    echo(f"{os.path.relpath(HERE / 'install.sh')} --uninstall.")


# ------------------------------------------------------------------ quitar

def uninstall() -> None:
    kind = system()
    where = places(kind)
    venv, folder = where["venv"], where["bin"]
    say("Removing py-slowdown")
    # solo los enlaces que apuntan a este entorno
    for command in COMMANDS:
        link = folder / command
        if link.is_symlink() and os.readlink(link) == str(venv / "bin" / command):
            link.unlink()
            echo(f"  {link}")
    if venv.is_dir():
        shutil.rmtree(venv)
        echo(f"  {venv}")
    # la carpeta de datos, solo si quedó vacía
    try:
        where["data"].rmdir()
    except OSError:
        pass  # (on macOS, the settings are there too: kept)
    if kind == "macos":
        app = where["app"]
        if app.is_dir():
            if os.access(LSREGISTER, os.X_OK):
                subprocess.run([str(LSREGISTER), "-u", str(app)])
            shutil.rmtree(app)
            echo(f"  {app}")
    else:
        # (only the menu entry this made, which runs the program of its environment, and its icons)
        entry = where["applications"] / f"{NAME}.desktop"
        if entry.is_file() and f'{venv}/bin/{NAME}"' in entry.read_text(encoding="utf-8", errors="replace"):
            entry.unlink()
            echo(f"  {entry}")
            for icon in [*where["hicolor"].glob(f"*/apps/{NAME}.png"), *where["hicolor"].glob(f"*/apps/{NAME}.svg")]:
                icon.unlink()
            echo("  its icons")
            # el tipo de los .slx, si lo puso este instalador
            mime = where["mime"] / "packages" / f"{NAME}.xml"
            if mime.is_file():
                mime.unlink()
                echo("  the type of the .slx files")
                quiet("update-mime-database", where["mime"])
            quiet("update-desktop-database", "-q", where["applications"])
    echo('The settings were kept; see the README, "Settings".')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="install.sh", description=DESCRIPTION)
    parser.add_argument("--python", metavar="PYTHON",
                        help="make the environment with this Python (3.14 or later, with venv and pip)")
    parser.add_argument("--uninstall", action="store_true", help="remove what it installed")
    args, unknown = parser.parse_known_args(argv)
    # una opción desconocida se dice como antes, con su nombre
    if unknown:
        die(f"unknown option: {unknown[0]} (see --help)")
    if args.uninstall:
        uninstall()
    else:
        install(args.python)
    return 0


if __name__ == "__main__":
    sys.exit(main())
