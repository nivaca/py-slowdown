"""Abrir de YouTube: los enlaces que se reconocen, yt-dlp (uno falso, sin red) y lo que hace la ventana."""

import sys
import textwrap
import threading
import time

import pytest
from PySide6.QtCore import QMimeData, QSettings, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from py_slowdown import youtube, youtubedialog
from py_slowdown.bookmarks import Store
from py_slowdown.engine import Player
from py_slowdown.window import Window

ID = "1ORFirKSpXs"

# Un yt-dlp falso: escribe las líneas que el verdadero escribe con nuestros --print y --progress-template, y
# copia FAKE_SOURCE a la carpeta (-P) como «Liberia [ID].wav». FAKE_MODE=fail falla como un video que no está;
# FAKE_MODE=slow deja un .part y no termina nunca (hasta que lo detienen); FAKE_MODE=cookies falla como cuando no
# encuentra las cookies del navegador, y FAKE_MODE=solver como cuando no resuelve el acertijo de JavaScript.
FAKE = textwrap.dedent('''
    import os, shutil, sys, time
    args = sys.argv[1:]
    folder = args[args.index("-P") + 1]
    url = args[-1]
    video = url.split("v=")[1]
    mode = os.environ.get("FAKE_MODE", "ok")
    with open(os.path.join(folder, "calls.txt"), "a") as log:
        log.write(" ".join(args) + "\\n")
    if mode == "fail":
        print("ERROR: [youtube] " + video + ": Video unavailable", flush=True)
        sys.exit(1)
    if mode == "cookies":
        print("ERROR: could not find firefox cookies database in /nowhere", flush=True)
        sys.exit(1)
    if mode == "solver":
        print("WARNING: [youtube] " + video + ": n challenge solving failed: Some formats may be missing", flush=True)
        print("ERROR: [youtube] " + video + ": Requested format is not available", flush=True)
        sys.exit(1)
    print("@@T Liberia", flush=True)
    print("@@A opus 301.2", flush=True)
    if mode == "slow":
        open(os.path.join(folder, f"Liberia [{video}].webm.part"), "w").write("half")
        while True:
            print("@@P 10 100 NA", flush=True)
            time.sleep(0.05)
    for done in (25, 50, 100):
        print(f"@@P {done} 100 NA", flush=True)
    target = os.path.join(folder, f"Liberia [{video}].wav")
    shutil.copy(os.environ["FAKE_SOURCE"], target)
    print("[download] 100% of 1.0MiB", flush=True)
    print("@@F " + target, flush=True)
''')


@pytest.fixture
def fake(tmp_path, monkeypatch, wav):
    script = tmp_path / "fake-yt-dlp.py"
    script.write_text(FAKE)
    monkeypatch.setattr(youtube, "command", lambda: [sys.executable, str(script)])
    monkeypatch.setenv("FAKE_SOURCE", str(wav))
    return script


@pytest.mark.parametrize("link, found", [
    ("https://www.youtube.com/watch?v=1ORFirKSpXs&list=RD1ORFirKSpXs", ID),
    # (lo que YouTube añade después, de la radio o de la búsqueda, no cuenta)
    ("https://www.youtube.com/watch?v=1ORFirKSpXs&list=RD1ORFirKSpXs&start_radio=1"
     "&pp=ygUQY29sdHJhbmUgbGliZXJpYaAHAQ%3D%3D", ID),
    ("https://www.youtube.com/watch?list=RD1ORFirKSpXs&start_radio=1&v=1ORFirKSpXs&pp=ygUQ%3D%3D", ID),
    ("https://music.youtube.com/watch?v=1ORFirKSpXs&list=RD1ORFirKSpXs&si=Xy_1-2&feature=share", ID),
    ("https://music.youtube.com/watch?v=1ORFirKSpXs&si=abc", ID),
    ("youtube.com/watch?v=1ORFirKSpXs", ID),
    ("  https://youtu.be/1ORFirKSpXs?t=42 ", ID),
    ("https://m.youtube.com/watch?feature=share&v=1ORFirKSpXs", ID),
    ("https://www.youtube.com/shorts/1ORFirKSpXs", ID),
    ("https://www.youtube-nocookie.com/embed/1ORFirKSpXs", ID),
    ("https://www.youtube.com/playlist?list=RD1ORFirKSpXs", None),
    ("https://www.youtube.com/watch?v=short", None),
    ("https://notyoutube.com/watch?v=1ORFirKSpXs", None),
    ("https://vimeo.com/1ORFirKSpXs", None),
    ("ftp://youtube.com/watch?v=1ORFirKSpXs", None),
    ("/home/me/Liberia.mp3", None),
    ("", None),
    ("two words", None),
])
def test_video_id(link, found):
    assert youtube.video_id(link) == found


def test_arguments_with_an_account():
    args = youtube.arguments(ID, youtube.Path("/music"), "firefox", ["--js-runtimes", "node:/usr/bin/node"])
    assert args[:4] == ["--cookies-from-browser", "firefox", "--js-runtimes", "node:/usr/bin/node"]
    assert "--cookies-from-browser" not in youtube.arguments(ID, youtube.Path("/music"))


def test_only_firefox_and_chrome():
    assert youtube.browsers() == [("firefox", "Firefox"), ("chrome", "Google Chrome")]


def test_js_runtime(tmp_path, monkeypatch):
    """Deno, which yt-dlp looks for by itself, also where it installs itself; else Node.js; nothing for a yt-dlp
    too old to know the option."""
    monkeypatch.setattr(youtube.Path, "home", lambda: tmp_path)
    found = {"node": "/usr/bin/node"}
    monkeypatch.setattr(youtube.shutil, "which", lambda name: found.get(name))
    monkeypatch.setattr(youtube, "version", lambda run: "2026.12.06")
    assert youtube.js_runtime(["yt-dlp"]) == ["--js-runtimes", "node:/usr/bin/node"]
    deno = tmp_path / ".deno" / "bin" / "deno"
    deno.parent.mkdir(parents=True)
    deno.write_text("")
    assert youtube.js_runtime(["yt-dlp"]) == ["--js-runtimes", f"deno:{deno}"]
    monkeypatch.setattr(youtube, "version", lambda run: "2025.10.22")
    assert youtube.js_runtime(["yt-dlp"]) == []
    monkeypatch.setattr(youtube, "version", lambda run: "")
    assert youtube.js_runtime(["yt-dlp"]) == []


def test_audio_of():
    assert youtube.audio_of("opus 301.2") == "Opus, 301 kbps"
    assert youtube.audio_of("mp4a.40.2 258") == "AAC, 258 kbps"
    assert youtube.audio_of("opus NA") == "Opus"
    assert youtube.audio_of("none NA") == ""


def test_arguments_ask_for_the_video_alone():
    args = youtube.arguments(ID, youtube.Path("/music"))
    assert args[-1] == "https://www.youtube.com/watch?v=1ORFirKSpXs"
    assert "--no-playlist" in args and "--ignore-config" in args
    assert args[args.index("-f") + 1] == "bestaudio/best"
    assert args[args.index("-P") + 1] == "/music"


def test_share():
    assert youtube.share("50 200 NA") == 0.25
    assert youtube.share("50 NA 100") == 0.5  # (sin total: el calculado)
    assert youtube.share("300 200 NA") == 1.0
    assert youtube.share("50 NA NA") is None
    assert youtube.share("NA 100 NA") is None


def test_command_found_in_local_bin(tmp_path, monkeypatch):
    monkeypatch.setattr(youtube.shutil, "which", lambda name: None)
    monkeypatch.setattr(youtube.Path, "home", lambda: tmp_path)
    assert youtube.command() is None
    local = tmp_path / ".local" / "bin" / "yt-dlp"
    local.parent.mkdir(parents=True)
    local.write_text("#!/bin/sh\n")
    local.chmod(0o755)
    assert youtube.command() == [str(local)]


def test_downloaded(tmp_path):
    assert youtube.downloaded(tmp_path / "none", ID) is None
    (tmp_path / f"Liberia [{ID}].webm.part").write_text("")
    (tmp_path / f"Liberia [{ID}].slx").write_text("")
    (tmp_path / "Liberia [otherid0000].webm").write_text("")
    assert youtube.downloaded(tmp_path, ID) is None
    (tmp_path / f"Liberia [{ID}].webm").write_text("")
    assert youtube.downloaded(tmp_path, ID) == tmp_path / f"Liberia [{ID}].webm"


def test_download(fake, tmp_path):
    folder = tmp_path / "Music" / "py-slowdown"
    shares, titles = [], []
    path = youtube.download(ID, folder, shares.append, titles.append)
    assert path == folder / f"Liberia [{ID}].wav" and path.is_file()
    assert shares == [0.25, 0.5, 1.0] and titles == ["Liberia"]
    # (la lista del enlace no llega a yt-dlp)
    assert "list=" not in (folder / "calls.txt").read_text()


def test_download_fails(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "fail")
    with pytest.raises(youtube.YouTubeError, match="Video unavailable") as error:
        youtube.download(ID, tmp_path)
    assert not error.value.cookies and not error.value.solver


def test_download_with_an_account(fake, tmp_path):
    heard = []
    youtube.download(ID, tmp_path, browser="firefox", heard=heard.append)
    assert "--cookies-from-browser firefox" in (tmp_path / "calls.txt").read_text()
    assert heard == ["Opus, 301 kbps"]


@pytest.mark.parametrize("mode, cookies, solver", [("cookies", True, False), ("solver", False, True)])
def test_what_failed_with_an_account(fake, tmp_path, monkeypatch, mode, cookies, solver):
    monkeypatch.setenv("FAKE_MODE", mode)
    with pytest.raises(youtube.YouTubeError) as error:
        youtube.download(ID, tmp_path, browser="firefox")
    assert (error.value.cookies, error.value.solver) == (cookies, solver)


def test_download_stopped(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "slow")
    stop = threading.Event()
    threading.Timer(0.5, stop.set).start()
    start = time.monotonic()
    with pytest.raises(youtube.Cancelled):
        youtube.download(ID, tmp_path, cancelled=stop.is_set)
    assert time.monotonic() - start < 5
    # (lo que quedó a medias, borrado)
    assert not list(tmp_path.glob("*.part"))


def test_without_yt_dlp(monkeypatch, tmp_path):
    monkeypatch.setattr(youtube, "command", lambda: None)
    with pytest.raises(youtube.YouTubeError):
        youtube.download(ID, tmp_path)


# --- la ventana

@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, output, tmp_path, monkeypatch):
    monkeypatch.setattr("py_slowdown.window.Output", type(output))
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("youtube/folder", str(tmp_path / "downloads"))
    w = Window(player=Player(output), store=Store(tmp_path / "bookmarks.json"), settings=settings)
    w.show()
    yield w
    w.close()


def test_open_from_youtube(window, app, fake, tmp_path, monkeypatch):
    """File > Open from YouTube asks for the link (from the clipboard) and says where and how it downloads; its
    Settings… changes that (as Settings > YouTube) and the line follows. The audio is downloaded and opened; the
    same link again opens what is there, without downloading it again."""
    QGuiApplication.clipboard().setText(f"https://www.youtube.com/watch?v={ID}&list=RD{ID}")
    chosen = tmp_path / "chosen"

    def settings_exec(dialog):
        assert dialog.folder == tmp_path / "downloads" and dialog.browser() == ""
        dialog.folder = chosen
        dialog.account.setCurrentIndex(dialog.account.findData("firefox"))
        return True

    def exec_(dialog):
        assert dialog.link.text().endswith(f"list=RD{ID}") and dialog.ok.isEnabled()
        assert str(tmp_path / "downloads") in dialog.summary.text() and "not signed in" in dialog.summary.text()
        dialog.settings_button.click()
        assert str(chosen) in dialog.summary.text() and "Firefox" in dialog.summary.text()
        return True

    monkeypatch.setattr(youtubedialog.YouTubeSettings, "exec", settings_exec)
    monkeypatch.setattr(youtubedialog.YouTubeDialog, "exec", exec_)
    window.a_open_youtube.trigger()
    assert window.audio is not None and window.audio.path == chosen / f"Liberia [{ID}].wav"
    assert window.settings.value("youtube/folder") == str(chosen)
    assert window.settings.value("youtube/browser") == "firefox"
    assert "--cookies-from-browser firefox" in (chosen / "calls.txt").read_text()
    assert "Opus, 301 kbps" in window.statusBar().currentMessage()
    assert len((chosen / "calls.txt").read_text().splitlines()) == 1
    window.close_file()
    assert window.open_youtube(ID)
    assert len((chosen / "calls.txt").read_text().splitlines()) == 1  # (ya estaba: no se descarga otra vez)


def test_paste_a_link(window, app, fake, tmp_path):
    """Ctrl+V with a YouTube link in the clipboard opens its audio; with anything else it only says so."""
    QGuiApplication.clipboard().setText("not a link")
    window.a_paste_link.trigger()
    assert window.audio is None
    QGuiApplication.clipboard().setText(f"https://www.youtube.com/watch?v={ID}&list=RD{ID}&start_radio=1"
                                        "&pp=ygUQY29sdHJhbmUgbGliZXJpYaAHAQ%3D%3D")
    window.a_paste_link.trigger()
    assert window.audio.path == tmp_path / "downloads" / f"Liberia [{ID}].wav"
    # (yt-dlp recibe solo la dirección del video: nada de la lista, la radio o la búsqueda)
    call = (tmp_path / "downloads" / "calls.txt").read_text()
    assert call.rstrip().endswith(f"-- https://www.youtube.com/watch?v={ID}")
    assert "list=" not in call and "start_radio" not in call and "pp=" not in call


def test_drop_a_link(window, app, fake, tmp_path):
    """A YouTube link dropped from the browser is downloaded and opened."""
    data = QMimeData()
    data.setUrls([QUrl(f"https://music.youtube.com/watch?v={ID}")])

    class Drop:
        def mimeData(self):
            return data

    window.dropEvent(Drop())
    app.processEvents()
    assert window.audio.path == tmp_path / "downloads" / f"Liberia [{ID}].wav"


def test_download_fails_in_the_window(window, app, fake, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "fail")
    said = []
    monkeypatch.setattr(youtubedialog.QMessageBox, "warning", lambda *a: said.append(a[2]))
    assert not window.open_youtube(ID)
    assert window.audio is None and "Video unavailable" in said[0]


def test_a_browser_no_longer_there(window, app, fake, tmp_path, monkeypatch):
    """The browser chosen once, if it is not there any more, is not used (nor offered in the dialog)."""
    window.settings.setValue("youtube/browser", "opera")
    monkeypatch.setattr(youtube, "browsers", lambda: [("firefox", "Firefox")])
    assert window._youtube_browser() == ""
    assert window.open_youtube(ID)
    assert "--cookies-from-browser" not in (tmp_path / "downloads" / "calls.txt").read_text()


@pytest.mark.parametrize("mode, hint", [("cookies", "None (not signed in)"), ("solver", "JavaScript runtime")])
def test_what_to_do_when_the_account_fails(window, app, fake, monkeypatch, mode, hint):
    monkeypatch.setenv("FAKE_MODE", mode)
    window.settings.setValue("youtube/browser", "firefox")
    monkeypatch.setattr(youtube, "browsers", lambda: [("firefox", "Firefox")])
    said = []
    monkeypatch.setattr(youtubedialog.QMessageBox, "warning", lambda *a: said.append(a[2]))
    assert not window.open_youtube(ID)
    assert hint in said[0]


def test_without_yt_dlp_the_window_explains(window, app, monkeypatch):
    monkeypatch.setattr(youtube, "command", lambda: None)
    said = []
    monkeypatch.setattr(youtubedialog.QMessageBox, "information", lambda *a: said.append(a[2]))
    window.a_open_youtube.trigger()
    assert "dnf install yt-dlp" in said[0]
    assert not window.open_youtube(ID)
    assert len(said) == 2


def test_settings(window, app, tmp_path, monkeypatch):
    """Settings > YouTube…: one dialog with the folder of the downloads, the account (None, Firefox or Google
    Chrome) and, for a browser, the folder of its cookies; kept with OK, not with Cancel."""
    assert window.a_youtube_settings in window.menuBar().actions()[-2].menu().actions()
    chosen = tmp_path / "elsewhere"
    chosen.mkdir()
    monkeypatch.setattr(youtubedialog.QFileDialog, "getExistingDirectory", lambda *a: str(chosen))
    seen = []

    def exec_(dialog):
        seen.append((dialog.folder, dialog.browser(), [dialog.account.itemText(i) for i in
                                                       range(dialog.account.count())]))
        # (sin cuenta, la fila de las cookies no se ve)
        assert dialog.cookie_place.isHidden() == (dialog.browser() == "")
        dialog.findChildren(youtubedialog.QPushButton)[0].click()  # Change…
        dialog.account.setCurrentIndex(dialog.account.findData("chrome"))
        assert not dialog.cookie_place.isHidden() and "usual" not in dialog.cookie_place.text()
        return len(seen) == 1  # (la primera vez OK; la segunda, Cancel)

    monkeypatch.setattr(youtubedialog.YouTubeSettings, "exec", exec_)
    window.a_youtube_settings.trigger()
    assert seen[0] == (tmp_path / "downloads", "", ["None (not signed in)", "Firefox", "Google Chrome"])
    assert window._youtube_folder() == chosen and window._youtube_browser() == "chrome"
    window.settings.setValue("youtube/folder", str(tmp_path / "downloads"))
    assert not window.youtube_settings()
    assert window._youtube_folder() == tmp_path / "downloads" and seen[1][1] == "chrome"


def chrome_profile(tmp_path):
    folder = tmp_path / "chrome-data"
    (folder / "Default").mkdir(parents=True)
    (folder / "Default" / "Cookies").write_text("")
    return folder


def test_cookie_folder(window, app, fake, tmp_path, monkeypatch):
    """Where the cookies of the browser chosen are: a folder without them is refused; the one chosen reaches
    yt-dlp and is kept for that browser alone; Usual place forgets it."""
    folder = chrome_profile(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    answers = [str(empty), str(folder)]
    monkeypatch.setattr(youtubedialog.QFileDialog, "getExistingDirectory", lambda *a: answers.pop(0))
    warned = []
    monkeypatch.setattr(youtubedialog.QMessageBox, "warning", lambda *a: warned.append(a[2]))

    def exec_(dialog):
        dialog.account.setCurrentIndex(dialog.account.findData("chrome"))
        assert not dialog.cookie_auto.isEnabled()
        dialog.cookie_choose.click()
        assert warned and dialog.cookies.get("chrome", "") == ""
        dialog.cookie_choose.click()
        assert dialog.cookies["chrome"] == str(folder) and str(folder) in dialog.cookie_place.text()
        # (cada navegador, la suya: Firefox sigue donde la guarda)
        dialog.account.setCurrentIndex(dialog.account.findData("firefox"))
        assert str(folder) not in dialog.cookie_place.text() and not dialog.cookie_auto.isEnabled()
        dialog.account.setCurrentIndex(dialog.account.findData("chrome"))
        assert dialog.cookie_auto.isEnabled()
        return True

    monkeypatch.setattr(youtubedialog.YouTubeSettings, "exec", exec_)
    window.a_youtube_settings.trigger()
    assert window._cookie_folder("chrome") == str(folder) and window._cookie_folder("firefox") == ""
    assert window.open_youtube(ID)
    assert f"--cookies-from-browser chrome:{folder}" in (tmp_path / "downloads" / "calls.txt").read_text()
    dialog = youtubedialog.YouTubeSettings(window, tmp_path, "chrome", {"chrome": str(folder)})
    dialog.cookie_auto.click()
    assert dialog.cookies["chrome"] == "" and not dialog.cookie_auto.isEnabled()


def test_default_folder(tmp_path, monkeypatch):
    """Downloads go to py-slowdown in the Music folder; a Music folder that is the home folder (as xdg-user-dirs
    writes when there was none) gives ~/Music/py-slowdown instead."""
    monkeypatch.setattr(youtubedialog.Path, "home", staticmethod(lambda: tmp_path))
    music = tmp_path / "Música"
    where = {"music": str(music)}
    monkeypatch.setattr(youtubedialog.QStandardPaths, "writableLocation", staticmethod(lambda kind: where["music"]))
    assert youtubedialog.default_folder() == music / "py-slowdown"
    # La carpeta personal, con o sin barra final, no es una carpeta de música
    for home in (str(tmp_path), str(tmp_path) + "/"):
        where["music"] = home
        assert youtubedialog.default_folder() == tmp_path / "Music" / "py-slowdown"
    where["music"] = ""
    assert youtubedialog.default_folder() == tmp_path / "Music" / "py-slowdown"
