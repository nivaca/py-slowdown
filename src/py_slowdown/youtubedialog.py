"""El diálogo de Archivo > Abrir de YouTube, y la descarga con su barra de progreso.

YouTubeDialog pide el enlace (lo toma del portapapeles si hay uno de YouTube) y dice en una línea dónde y con
qué cuenta se descarga. YouTubeSettings, el de Configuración > YouTube, elige la carpeta donde se guarda el audio,
el navegador con cuya cuenta de YouTube se descarga (sus cookies), o ninguno, y dónde están esas cookies.
run_download descarga el audio en un hilo aparte (youtube.download) con un diálogo de
progreso que la puede cancelar. Sin yt-dlp, missing_downloader explica cómo instalarlo.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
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
    home = Path.home()
    # xdg-user-dirs pone la carpeta personal cuando no había carpeta de música: eso no cuenta como una
    if not music or Path(music).resolve() == home.resolve():
        return home / "Music" / "py-slowdown"
    return Path(music) / "py-slowdown"


def clipboard_link() -> str:
    """The clipboard's text, if it is a link to a YouTube video; else ''."""
    text = QGuiApplication.clipboard().text().strip()
    return text if youtube.video_id(text) else ""


def choose_cookie_folder(parent: QWidget, browser: str, current: str = "") -> str | None:
    """Ask for the folder where BROWSER keeps its cookies (a profile, or the folder of its profiles): the folder,
    or None if cancelled or if it holds none (that is said)."""
    shown = dict(youtube.browsers()).get(browser, browser)
    start = current if current and Path(current).is_dir() else str(youtube.usual_folder(browser))
    chosen = QFileDialog.getExistingDirectory(parent, tr("The cookies of {browser}", browser=shown), start)
    if not chosen:
        return None
    if not youtube.has_cookies(browser, Path(chosen)):
        QMessageBox.warning(parent, tr("Open from YouTube"), tr(
            "There are no cookies of {browser} in {folder}. Choose the folder of a profile, or the one that "
            "holds the profiles.", browser=shown, folder=chosen))
        return None
    return chosen


def missing_downloader(parent: QWidget) -> None:
    """Explain that yt-dlp is needed, and how to install it."""
    QMessageBox.information(parent, tr("Open from YouTube"), tr(
        "<p>To open the audio of a YouTube video, py-slowdown uses the program <b>yt-dlp</b>, which is not "
        "installed.</p><p>On Fedora: <code>sudo dnf install yt-dlp</code><br>"
        "On Debian or Ubuntu: <code>sudo apt install yt-dlp</code><br>"
        "Anywhere: <code>pip install --user yt-dlp</code></p>"
        "<p>YouTube changes often, and an old yt-dlp stops working: keep it up to date. More at "
        "<a href='https://github.com/yt-dlp/yt-dlp'>github.com/yt-dlp/yt-dlp</a>.</p>"))


class YouTubeSettings(QDialog):
    """Settings > YouTube: the folder of the downloads, the browser whose account is used (or none), and the
    folder of its cookies (each browser keeps its own; only that of the browser chosen is shown)."""

    def __init__(self, parent: QWidget | None, folder: Path, browser: str = "",
                 cookies: dict[str, str] | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("YouTube"))
        self.folder = folder
        # La carpeta de las cookies de cada navegador ('' si yt-dlp la busca donde él las guarda)
        self.cookies = dict(cookies or {})
        layout = QVBoxLayout(self)
        form = QFormLayout()
        # Dónde se guarda el audio
        row = QHBoxLayout()
        self.where = QLabel()
        self.where.setWordWrap(True)
        self.where.setMinimumWidth(360)
        change = QPushButton(tr("Change…"))
        change.clicked.connect(self._choose_folder)
        row.addWidget(self.where, 1)
        row.addWidget(change)
        form.addRow(tr("Save the audio in:"), row)
        # Con qué cuenta: la del navegador elegido (sus cookies), o ninguna
        self.account = QComboBox()
        self.account.addItem(tr("None (not signed in)"), "")
        for name, shown in youtube.browsers():
            self.account.addItem(shown, name)
        self.account.setCurrentIndex(max(0, self.account.findData(browser)))
        form.addRow(tr("Sign in as in:"), self.account)
        # Dónde están sus cookies: donde el navegador las guarda, o una carpeta elegida
        row = QHBoxLayout()
        self.cookie_place = QLabel()
        self.cookie_place.setWordWrap(True)
        self.cookie_choose = QPushButton(tr("Choose…"))
        self.cookie_choose.clicked.connect(self._choose_cookies)
        self.cookie_auto = QPushButton(tr("Usual place"))
        self.cookie_auto.clicked.connect(self._cookies_by_itself)
        row.addWidget(self.cookie_place, 1)
        row.addWidget(self.cookie_choose)
        row.addWidget(self.cookie_auto)
        self.cookie_label = QLabel(tr("Cookies in:"))
        form.addRow(self.cookie_label, row)
        self.account.currentIndexChanged.connect(self._show_cookies)
        layout.addLayout(form)
        note = QLabel(tr("<small>With a browser where you are signed in to YouTube, its account is used: with "
                         "Premium the audio is better (up to about 300 kbps), and videos that ask for an account "
                         "can be opened. Downloading a great deal with an account may get it limited.</small>"))
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._show_folder()
        self._show_cookies()

    def browser(self) -> str:
        """yt-dlp's name of the browser whose account is used, or '' (none)."""
        return self.account.currentData() or ""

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

    def _show_cookies(self) -> None:
        # Sin cuenta no hay cookies: la fila no se ve
        browser = self.browser()
        for widget in (self.cookie_label, self.cookie_place, self.cookie_choose, self.cookie_auto):
            widget.setVisible(bool(browser))
        folder = self.cookies.get(browser, "")
        self.cookie_place.setText(folder or tr("Where the browser keeps them"))
        self.cookie_auto.setEnabled(bool(folder))

    def _choose_cookies(self) -> None:
        browser = self.browser()
        chosen = choose_cookie_folder(self, browser, self.cookies.get(browser, ""))
        if chosen:
            self.cookies[browser] = chosen
            self._show_cookies()

    def _cookies_by_itself(self) -> None:
        self.cookies[self.browser()] = ""
        self._show_cookies()


class YouTubeDialog(QDialog):
    """File > Open from YouTube: the link of a video, and one line that says where and how it is downloaded,
    with a button to the YouTube settings (SETTINGS, which changes them and returns the new line)."""

    def __init__(self, parent: QWidget | None, summary: str, settings: Callable[[], str] | None = None,
                 link: str = ""):
        super().__init__(parent)
        self.setWindowTitle(tr("Open from YouTube"))
        self._settings = settings
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("The link of a video on YouTube or YouTube Music (of a list, only its "
                                   "video):")))
        self.link = QLineEdit(link or clipboard_link())
        self.link.setPlaceholderText("https://www.youtube.com/watch?v=…")
        self.link.setMinimumWidth(480)
        self.link.textChanged.connect(self._check)
        layout.addWidget(self.link)
        row = QHBoxLayout()
        self.summary = QLabel(summary)
        self.summary.setWordWrap(True)
        row.addWidget(self.summary, 1)
        self.settings_button = QPushButton(tr("Settings…"))
        self.settings_button.clicked.connect(self._open_settings)
        self.settings_button.setVisible(settings is not None)
        row.addWidget(self.settings_button)
        layout.addLayout(row)
        layout.addWidget(QLabel(tr("<small>The audio is kept as YouTube sends it (Opus or AAC). Download only what "
                                   "you may.</small>")))
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.ok = self.buttons.addButton(tr("Download and open"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self._check()

    def video(self) -> str | None:
        """The id of the video the link is of, if it is one."""
        return youtube.video_id(self.link.text())

    def _check(self) -> None:
        self.ok.setEnabled(self.video() is not None)

    def _open_settings(self) -> None:
        if self._settings is not None:
            self.summary.setText(self._settings())


def run_download(parent: QWidget, id_: str, folder: Path, browser: str = "") -> tuple[Path, str] | None:
    """Download the audio of video ID with a progress dialog, with the account of BROWSER if given: its path and
    its audio in words ('Opus, 301 kbps') when done; None if cancelled, or after an error (it is shown)."""
    cancel = threading.Event()
    state: dict = {"share": 0.0, "title": "", "audio": "", "path": None, "error": None, "done": False}

    def work():
        try:
            state["path"] = youtube.download(id_, folder, lambda s: state.__setitem__("share", s),
                                             lambda t: state.__setitem__("title", t), cancel.is_set, browser or None,
                                             lambda a: state.__setitem__("audio", a))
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
    error = state["error"]
    if error is not None:
        said = tr("Cannot download {link}:\n{error}", link=youtube.watch_url(id_), error=error)
        # Lo que se puede hacer, según lo que falló
        if getattr(error, "cookies", False):
            said += "\n\n" + tr("The browser's cookies could not be read. Close the browser and try again, or "
                                  "choose None (not signed in) in Settings > YouTube.")
        if getattr(error, "solver", False):
            said += "\n\n" + tr("yt-dlp needs a JavaScript runtime (Deno or Node.js) and its solver of YouTube's "
                                  "challenges, which comes with pip install -U \"yt-dlp[default]\". See "
                                  "github.com/yt-dlp/yt-dlp/wiki/EJS.")
        QMessageBox.warning(parent, tr("Open from YouTube"), said)
        return None
    return (state["path"], state["audio"]) if state["path"] else None
