"""El diálogo de Archivo > Abrir de YouTube, y la descarga con su barra de progreso.

YouTubeDialog pide el enlace (lo toma del portapapeles si hay uno de YouTube) y muestra la carpeta donde se guarda
el audio, que se puede cambiar. run_download descarga el audio en un hilo aparte (youtube.download) con un diálogo de
progreso que la puede cancelar. Sin yt-dlp, missing_downloader explica cómo instalarlo.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import youtube
from .interface import tr


def default_folder() -> Path:
    """Where downloads go unless another folder is chosen: py-slowdown in the user's Music folder."""
    music = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation)
    return Path(music or Path.home() / "Music") / "py-slowdown"


def clipboard_link() -> str:
    """The clipboard's text, if it is a link to a YouTube video; else ''."""
    text = QGuiApplication.clipboard().text().strip()
    return text if youtube.video_id(text) else ""


def missing_downloader(parent: QWidget) -> None:
    """Explain that yt-dlp is needed, and how to install it."""
    QMessageBox.information(parent, tr("Open from YouTube"), tr(
        "<p>To open the audio of a YouTube video, py-slowdown uses the program <b>yt-dlp</b>, which is not "
        "installed.</p><p>On Fedora: <code>sudo dnf install yt-dlp</code><br>"
        "On Debian or Ubuntu: <code>sudo apt install yt-dlp</code><br>"
        "Anywhere: <code>pip install --user yt-dlp</code></p>"
        "<p>YouTube changes often, and an old yt-dlp stops working: keep it up to date. More at "
        "<a href='https://github.com/yt-dlp/yt-dlp'>github.com/yt-dlp/yt-dlp</a>.</p>"))


class YouTubeDialog(QDialog):
    """The link of a video, and the folder where its audio is saved."""

    def __init__(self, parent: QWidget | None, folder: Path, link: str = ""):
        super().__init__(parent)
        self.setWindowTitle(tr("Open from YouTube"))
        self.folder = folder
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("The link of a video on YouTube or YouTube Music (of a list, only its "
                                   "video):")))
        self.link = QLineEdit(link or clipboard_link())
        self.link.setPlaceholderText("https://www.youtube.com/watch?v=…")
        self.link.setMinimumWidth(480)
        self.link.textChanged.connect(self._check)
        layout.addWidget(self.link)
        form = QFormLayout()
        row = QHBoxLayout()
        self.where = QLabel()
        self.where.setWordWrap(True)
        change = QPushButton(tr("Change…"))
        change.clicked.connect(self._choose_folder)
        row.addWidget(self.where, 1)
        row.addWidget(change)
        form.addRow(tr("Save the audio in:"), row)
        layout.addLayout(form)
        layout.addWidget(QLabel(tr("<small>The audio is kept as YouTube sends it (Opus or AAC). Download only what "
                                   "you may.</small>")))
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.ok = self.buttons.addButton(tr("Download and open"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self._show_folder()
        self._check()

    def video(self) -> str | None:
        """The id of the video the link is of, if it is one."""
        return youtube.video_id(self.link.text())

    def _check(self) -> None:
        self.ok.setEnabled(self.video() is not None)

    def _show_folder(self) -> None:
        self.where.setText(str(self.folder))

    def _choose_folder(self) -> None:
        # (la carpeta aún puede no existir: se ofrece la más cercana que sí)
        start = self.folder
        while not start.is_dir() and start.parent != start:
            start = start.parent
        chosen = QFileDialog.getExistingDirectory(self, tr("Save the audio in"), str(start))
        if chosen:
            self.folder = Path(chosen)
            self._show_folder()


def run_download(parent: QWidget, id_: str, folder: Path) -> Path | None:
    """Download the audio of video ID with a progress dialog: its path when done; None if cancelled, or after an
    error (it is shown)."""
    cancel = threading.Event()
    state: dict = {"share": 0.0, "title": "", "path": None, "error": None, "done": False}

    def work():
        try:
            state["path"] = youtube.download(id_, folder, lambda s: state.__setitem__("share", s),
                                             lambda t: state.__setitem__("title", t), cancel.is_set)
        except youtube.Cancelled:
            pass
        except Exception as error:  # noqa: BLE001 (se muestra)
            state["error"] = error
        state["done"] = True

    progress = QProgressDialog(tr("Downloading from YouTube…"), tr("Cancel"), 0, 1000, parent)
    progress.setWindowTitle(tr("Open from YouTube"))
    progress.setMinimumDuration(0)
    progress.setAutoClose(False)
    progress.setAutoReset(False)
    thread = threading.Thread(target=work, name="youtube", daemon=True)
    timer = QTimer(progress)

    def poll():
        progress.setValue(int(state["share"] * 1000))
        if state["title"]:
            progress.setLabelText(tr("Downloading {title}…", title=state["title"]))
        if state["done"]:
            timer.stop()
            progress.close()

    timer.timeout.connect(poll)
    progress.canceled.connect(cancel.set)
    thread.start()
    timer.start(50)
    progress.exec()
    if not state["done"]:
        cancel.set()  # (se cerró el diálogo sin terminar: Cancelar)
    thread.join()
    if state["error"] is not None:
        QMessageBox.warning(parent, tr("Open from YouTube"),
                            tr("Cannot download {link}:\n{error}", link=youtube.watch_url(id_), error=state["error"]))
        return None
    return state["path"]
