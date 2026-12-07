"""El arranque de py-slowdown: py-slowdown [ARCHIVO], donde ARCHIVO puede ser también un enlace de YouTube (el que
manda el puente con Firefox, bridge.py); y py-slowdown firefox-bridge install | uninstall | status."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, interface
from .interface import tr

# La descripción del programa, en inglés (la clave de su traducción).
USAGE = "Play audio slower or faster without changing its pitch, with a waveform and bookmarks."


def build_parser() -> argparse.ArgumentParser:
    """The options of the command line, in the language of the interface."""
    parser = argparse.ArgumentParser(prog="py-slowdown", description=tr(USAGE), add_help=False)
    parser.add_argument("file", nargs="?", metavar=tr("FILE"), help=tr("an audio or video file to open, its .slx, a file of Transcribe! (.xsc), or the link of a YouTube video"))
    parser.add_argument("-h", "--help", action="help", help=tr("show this help and quit"))
    parser.add_argument("--version", action="version", version=f"py-slowdown {__version__}",
                        help=tr("show the version and quit"))
    return parser


def settings():
    from PySide6.QtCore import QSettings

    return QSettings("py-slowdown", "py-slowdown")


def translate_qt(app) -> None:
    """Qt's own words (OK, Cancel, the names of the keys in the menus) in the language of the interface."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    code = interface.current()
    if code == interface.REFERENCE:
        return
    QLocale.setDefault(QLocale(code))  # (también los números: 0,75×)
    translator = QTranslator(app)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(f"qtbase_{code}", folder):
        app.installTranslator(translator)
        app._qt_translator = translator  # (que no se lo lleve el recolector)


def application_class():
    """The QApplication of the program, which also takes the files that macOS sends as events (Open With in
    the Finder, a file dropped on the icon in the Dock): to the window, or kept until there is one."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    class Application(QApplication):
        window = None

        def event(self, event):
            if event.type() == QEvent.Type.FileOpen and event.file():
                if self.window is not None:
                    self.window.open_file(event.file())
                else:
                    self.waiting.append(event.file())
                return True
            return super().event(event)

    return Application


def main(argv: list[str] | None = None) -> int:
    config = settings()
    interface.use(config.value("interface", "") or interface.system_code())
    interface.translate_argparse()
    # (macOS antiguo añadía -psn_... al abrir una aplicación desde el Finder)
    argv = [a for a in (sys.argv[1:] if argv is None else argv) if not a.startswith("-psn_")]
    # El puente con la extensión de Firefox: se instala o se quita (bridge.py), sin ventana
    if argv[:1] == ["firefox-bridge"]:
        from . import bridge

        return bridge.main(argv[1:])
    args = build_parser().parse_args(argv)
    # Un enlace de YouTube (de Firefox, por el puente): su video, que se baja
    from . import youtube

    # (a file that is there is a file, even if its name looks like a link)
    video = youtube.video_id(args.file) if args.file and not Path(args.file).exists() else None

    app = application_class()(sys.argv[:1])
    app.waiting = []
    app.setApplicationName("py-slowdown")
    app.setOrganizationName("py-slowdown")
    app.setDesktopFileName("py-slowdown")
    translate_qt(app)

    from . import instance

    # Si ya corre una ventana, ella baja el video: no se abre otra
    if video and instance.send(video):
        return 0

    from .window import Window

    window = Window(settings=config)
    window.show()
    app.window = window
    # (la primera ventana recibe los enlaces de los arranques siguientes)
    server = instance.Server(window.take_youtube, app)
    server.start()
    if video:
        window.take_youtube(video)
    else:
        window.open_at_start(args.file)
    for path in app.waiting:
        window.open_file(path)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
