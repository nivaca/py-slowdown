"""El puente con Firefox: el programa al que la extensión «Abrir en py-slowdown» (carpeta firefox/) manda, por la
mensajería nativa de Firefox, el enlace de un video de YouTube. Firefox lo arranca, le escribe un mensaje (cuatro
bytes de largo y un JSON) y lee la respuesta. Solo acepta un enlace de YouTube, del que saca el video (como Ctrl+V
en la ventana); nunca una orden ni un archivo. El enlace, rehecho a partir del video, va a py-slowdown: a la ventana
que ya corre, si la hay, o a una nueva, que lo baja con yt-dlp y lo abre.

Es el mismo esquema del puente de py-pdftools (py_pdftools/core/bridge.py), del que viene este módulo.

También escribe y quita el manifiesto que le dice a Firefox dónde está este programa, para quien no instaló el RPM o
el .deb (que lo traen para todos): py-slowdown firefox-bridge install."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from . import youtube
from .interface import tr

NAME = "py_slowdown"  # the host's name, as the extension asks for it (only letters, digits, dots and _)
EXTENSION = "py-slowdown-bridge@nivaca.github.io"  # the only extension that may start it
LONGEST = 1 << 16  # bytes: a message longer than this is no link
LINK = 8192  # (characters: a longer link is refused)


class BridgeError(Exception):
    pass


# --- Los mensajes: cuatro bytes de largo (en el orden de la máquina) y el JSON en UTF-8 ---

def read_message(stream) -> dict | None:
    """The next message on STREAM (bytes), or None at its end."""
    size = stream.read(4)
    if len(size) < 4:
        return None
    (length,) = struct.unpack("=I", size)
    if length > LONGEST:
        raise BridgeError(tr("The message is too long"))
    data = stream.read(length)
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise BridgeError(tr("The message is not JSON")) from None
    return message if isinstance(message, dict) else {}


def write_message(stream, message: dict) -> None:
    data = json.dumps(message).encode("utf-8")
    stream.write(struct.pack("=I", len(data)))
    stream.write(data)
    stream.flush()


# --- Lo que se acepta ---

def video_of(message: dict) -> str:
    """The id of the YouTube video MESSAGE gives ({"url": "https://…"}): BridgeError if it is anything else."""
    url = message.get("url")
    if set(message) != {"url"} or not isinstance(url, str) or len(url) > LINK:
        raise BridgeError(tr("The message asks for nothing this program does"))
    video = youtube.video_id(url)
    if video is None:
        raise BridgeError(tr("This is not the link of a YouTube video"))
    return video


def _python() -> list[str]:
    """This Python, with its options: the RPM runs the bridge with -sP, and the window must not read ~/.local
    either (a PySide6 of pip there may not work with the system's)."""
    options = ""
    if sys.flags.no_user_site:
        options += "s"
    if sys.flags.safe_path:
        options += "P"
    if sys.flags.isolated:
        options = "I"
    return [sys.executable] + ([f"-{options}"] if options else [])


def window_command(link: str) -> list[str]:
    """How py-slowdown is started with LINK: the AppImage by its own file (its mount ends with this program),
    else this same Python."""
    appimage = os.environ.get("APPIMAGE")
    if appimage and Path(appimage).is_file():
        return [appimage, link]
    return _python() + ["-m", "py_slowdown", link]


def open_in_window(link: str) -> None:
    """py-slowdown with LINK, apart from this program (which Firefox ends once it answers): the window that runs
    takes it (see instance.py), else a new one starts."""
    options: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    # (la salida nunca es la de este programa: es la tubería de los mensajes con Firefox)
    subprocess.Popen(window_command(link), **options)  # noqa: S603


def answer(message: dict) -> dict:
    """What to answer MESSAGE: {"ok": true}, or {"ok": false, "error": why}."""
    try:
        video = video_of(message)
        # Solo el enlace rehecho: nada más de lo que vino llega a la línea de comandos
        open_in_window(youtube.watch_url(video))
    except BridgeError as e:
        return {"ok": False, "error": str(e)}
    except OSError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True}


def host(stdin=None, stdout=None) -> int:
    """The host: each message read, answered (Firefox starts it with the path of its manifest and the extension's
    ID, which are not needed: the manifest allows only this extension)."""
    stdin = stdin or sys.stdin.buffer
    stdout = stdout or sys.stdout.buffer
    while True:
        try:
            message = read_message(stdin)
        except BridgeError as e:
            write_message(stdout, {"ok": False, "error": str(e)})
            return 1
        if message is None:
            return 0
        write_message(stdout, answer(message))


# --- El manifiesto para Firefox ---

def manifest(program: str) -> dict:
    """The manifest of the host, PROGRAM being the file Firefox runs."""
    return {"name": NAME, "description": "py-slowdown: open YouTube links from Firefox", "path": program,
            "type": "stdio", "allowed_extensions": [EXTENSION]}


def _user_folder() -> Path:
    """Where Firefox looks for the manifests of the user's hosts."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Mozilla" / "NativeMessagingHosts"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "py-slowdown" / "firefox"
    return Path.home() / ".mozilla" / "native-messaging-hosts"


def _launcher_text() -> tuple[str, str]:
    """(name, text) of the small program Firefox runs, which starts this module as it runs now."""
    if os.name == "nt":
        return "firefox-host.bat", f'@echo off\r\n"{sys.executable}" -m py_slowdown.bridge %*\r\n'
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        # (la AppImage se monta en otra carpeta cada vez: se nombra el archivo, no la carpeta)
        return "firefox-host", f'#!/bin/sh\nexec "{appimage}" --firefox-host "$@"\n'
    command = " ".join(f'"{part}"' for part in _python())
    return "firefox-host", f'#!/bin/sh\nexec {command} -m py_slowdown.bridge "$@"\n'


def _program_folder() -> Path:
    if os.name == "nt":
        return _user_folder()
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "py-slowdown"


def install() -> Path:
    """The launcher and the manifest of the user's host, written (again); the manifest's path."""
    name, text = _launcher_text()
    folder = _program_folder()
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / name
    program.write_text(text, encoding="utf-8")
    program.chmod(0o755)
    target = _user_folder() / f"{NAME}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest(str(program)), indent=2) + "\n", encoding="utf-8")
    if os.name == "nt":  # (en Windows, Firefox lo halla por el registro)
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Mozilla\NativeMessagingHosts\{NAME}") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(target))
    return target


def uninstall() -> list[Path]:
    """The user's launcher and manifest removed; what was removed."""
    gone = []
    name, _text = _launcher_text()
    for path in (_user_folder() / f"{NAME}.json", _program_folder() / name):
        if path.is_file():
            path.unlink()
            gone.append(path)
    if os.name == "nt":
        import winreg

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Mozilla\NativeMessagingHosts\{NAME}")
        except OSError:
            pass
    return gone


# Where the RPM and the .deb put it, for every user (and macOS's folder of the whole system)
SYSTEM_FOLDERS = (Path("/usr/lib64/mozilla/native-messaging-hosts"), Path("/usr/lib/mozilla/native-messaging-hosts"),
                  Path("/Library/Application Support/Mozilla/NativeMessagingHosts"))


def installed() -> list[Path]:
    """The manifests of this host that Firefox would find: the user's, and those the RPM or the .deb put."""
    return [p for p in (_user_folder() / f"{NAME}.json", *(f / f"{NAME}.json" for f in SYSTEM_FOLDERS)) if p.is_file()]


# --- py-slowdown firefox-bridge install | uninstall | status ---

def build_parser(prog: str = "py-slowdown firefox-bridge"):
    """The options of py-slowdown firefox-bridge (also in the manual page: tools/manpage.py)."""
    import argparse

    p = argparse.ArgumentParser(prog=prog, description=tr(
        "The bridge with Firefox's extension 'Open in py-slowdown': the program Firefox gives the YouTube links to. "
        "The RPM and the .deb install it for everyone; with the AppImage, pip or the source, install it for "
        "yourself."))
    sub = p.add_subparsers(dest="command", metavar=tr("COMMAND"), required=True)
    sub.add_parser("install", help=tr("let Firefox's extension give YouTube links to this py-slowdown (for this "
                                      "user)"))
    sub.add_parser("uninstall", help=tr("take that away again"))
    sub.add_parser("status", help=tr("where Firefox finds the bridge, if it does"))
    return p


def main(argv: list[str] | None = None, prog: str = "py-slowdown firefox-bridge") -> int:
    a = build_parser(prog).parse_args(argv)
    try:
        if a.command == "install":
            path = install()
            print(tr("Firefox's extension can now give YouTube links to py-slowdown (the manifest: {path})",
                     path=path))
        elif a.command == "uninstall":
            gone = uninstall()
            for path in gone:
                print(tr("Removed {path}", path=path))
            if not gone:
                print(tr("Nothing to remove for this user"))
        else:
            found = installed()
            for path in found:
                print(path)
            if not found:
                print(tr("Firefox finds no bridge: run '{prog} install'", prog=prog))
                return 1
    except OSError as e:
        print(f"{prog}: {e}")
        return 1
    return 0


if __name__ == "__main__":  # (as Firefox runs it: python -m py_slowdown.bridge MANIFEST EXTENSION)
    sys.exit(host())
