"""El puente con Firefox (bridge.py, firefox/) y la ventana que recibe los enlaces (instance.py): los mensajes de la
mensajería nativa, lo que se acepta (solo el enlace de un video de YouTube), el manifiesto que se instala y se quita,
la extensión de acuerdo con el programa, y py-slowdown ENLACE, que se lo da a la ventana que corre."""

from __future__ import annotations

import io
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from py_slowdown import __version__, bridge

ROOT = Path(__file__).resolve().parent.parent
FIREFOX = ROOT / "firefox"
VIDEO = "1ORFirKSpXs"


def framed(message) -> bytes:
    data = json.dumps(message).encode()
    return struct.pack("=I", len(data)) + data


def answers(raw: bytes) -> list[dict]:
    out, stream = [], io.BytesIO(raw)
    while (size := stream.read(4)):
        out.append(json.loads(stream.read(struct.unpack("=I", size)[0])))
    return out


def test_only_the_link_of_a_video():
    for link in (f"https://www.youtube.com/watch?v={VIDEO}&list=RD{VIDEO}&start_radio=1", f"https://youtu.be/{VIDEO}",
                 f"https://music.youtube.com/watch?v={VIDEO}&si=x", f"https://m.youtube.com/shorts/{VIDEO}"):
        assert bridge.video_of({"url": link}) == VIDEO
    for wrong in ({"url": "https://www.youtube.com/@someone"}, {"url": "https://example.org/watch?v=" + VIDEO},
                  {"url": "--help"}, {"url": "file:///etc/passwd"}, {"url": 3}, {"open": "/tmp/x.mp3"},
                  {"url": f"https://youtu.be/{VIDEO}", "also": "x"}, {"run": "rm -rf ~"}, {},
                  {"url": f"https://youtu.be/{VIDEO}?" + "x" * bridge.LINK}):
        with pytest.raises(bridge.BridgeError):
            bridge.video_of(wrong)


def test_the_host_answers_each_message(monkeypatch):
    opened = []
    monkeypatch.setattr(bridge, "open_in_window", opened.append)
    out = io.BytesIO()
    link = f"https://www.youtube.com/watch?v={VIDEO}&list=RD{VIDEO}&pp=ygUQ"
    assert bridge.host(io.BytesIO(framed({"url": link}) + framed({"url": "https://example.org"})), out) == 0
    first, second = answers(out.getvalue())
    # (solo el enlace rehecho, sin la lista ni lo demás)
    assert first == {"ok": True} and opened == [f"https://www.youtube.com/watch?v={VIDEO}"]
    assert second["ok"] is False and second["error"]
    # (un mensaje que dice ser enorme no se lee)
    out = io.BytesIO()
    assert bridge.host(io.BytesIO(struct.pack("=I", 1 << 30)), out) == 1 and answers(out.getvalue())[0]["ok"] is False


def test_as_firefox_runs_it(tmp_path):
    """python -m py_slowdown.bridge MANIFEST EXTENSION, a message on its input: a link that is no video is refused
    (nothing is started)."""
    env = {**os.environ, "XDG_CONFIG_HOME": str(tmp_path / "xdg")}
    done = subprocess.run([sys.executable, "-m", "py_slowdown.bridge", "manifest.json", bridge.EXTENSION],
                          input=framed({"url": "https://www.youtube.com/feed/library"}), capture_output=True,
                          env=env, timeout=60)
    assert done.returncode == 0
    (reply,) = answers(done.stdout)
    assert reply["ok"] is False and "YouTube" in reply["error"]


def test_the_window_command(monkeypatch, tmp_path):
    link = f"https://www.youtube.com/watch?v={VIDEO}"
    monkeypatch.delenv("APPIMAGE", raising=False)
    command = bridge.window_command(link)
    assert command[0] == sys.executable and command[-3:] == ["-m", "py_slowdown", link]
    image = tmp_path / "py-slowdown.AppImage"
    image.write_bytes(b"")
    monkeypatch.setenv("APPIMAGE", str(image))
    assert bridge.window_command(link) == [str(image), link]


@pytest.mark.skipif(os.name == "nt", reason="the user's folders of Linux and macOS")
def test_install_and_uninstall(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.delenv("APPIMAGE", raising=False)
    monkeypatch.setattr(bridge, "SYSTEM_FOLDERS", ())
    assert bridge.main(["status"]) == 1
    # (py-slowdown firefox-bridge install: app.py lo pasa al puente, sin ventana)
    from py_slowdown import app

    assert app.main(["firefox-bridge", "install"]) == 0
    target = bridge._user_folder() / f"{bridge.NAME}.json"
    found = json.loads(target.read_text())
    assert found["name"] == bridge.NAME and found["allowed_extensions"] == [bridge.EXTENSION]
    program = Path(found["path"])
    assert program.is_file() and os.access(program, os.X_OK) and "py_slowdown.bridge" in program.read_text()
    assert bridge.installed() == [target] and bridge.main(["status"]) == 0
    assert set(bridge.uninstall()) == {target, program} and bridge.installed() == []
    # (la AppImage: el lanzador nombra su archivo, que la abre con --firefox-host)
    monkeypatch.setenv("APPIMAGE", "/apps/py-slowdown.AppImage")
    assert '"/apps/py-slowdown.AppImage" --firefox-host "$@"' in bridge._launcher_text()[1]


def test_the_extension_matches_the_program():
    manifest = json.loads((FIREFOX / "manifest.json").read_text())
    assert manifest["browser_specific_settings"]["gecko"]["id"] == bridge.EXTENSION
    # Its version is its own, raised only when its code changes (tools/release.py): never newer than the program
    numbers = lambda v: tuple(int(n) for n in v.split(".")[:3])  # noqa: E731
    assert numbers(manifest["version"]) <= numbers(__version__)
    # (data_collection_permissions: Firefox 140 on the desktop, 142 on Android, or AMO warns)
    settings = manifest["browser_specific_settings"]
    assert float(settings["gecko"]["strict_min_version"]) >= 140
    assert float(settings["gecko_android"]["strict_min_version"]) >= 142
    for size in [*manifest["icons"].values(), *manifest["action"]["default_icon"].values()]:
        assert (FIREFOX / size).is_file()
    script = (FIREFOX / "background.js").read_text()
    assert f'const HOST = "{bridge.NAME}";' in script
    # Los enlaces del menú: los de youtube.com (también music. y m.) y los cortos de youtu.be
    assert '"*://*.youtube.com/*"' in script and '"*://youtu.be/*"' in script
    # (y en la página de un video, fuera de sus enlaces: la canción que suena en YouTube Music)
    assert 'id: "open-page"' in script and "documentUrlPatterns: PAGES" in script and '"watch*"' in script
    english, spanish = (json.loads((FIREFOX / "_locales" / lang / "messages.json").read_text())
                        for lang in ("en", "es"))
    assert set(english) == set(spanish)
    assert english["openLink"]["message"] == "Open in py-slowdown"
    assert spanish["openLink"]["message"] == "Abrir en py-slowdown"
    # (los textos que usan los scripts y las páginas, todos en los dos idiomas, y ninguno de más)
    used = set(re.findall(r"__MSG_(\w+)__", (FIREFOX / "manifest.json").read_text()))
    for path in FIREFOX.glob("*.js"):
        used |= {word.split('"')[0] for word in path.read_text().split('_("')[1:]}
    for path in FIREFOX.glob("*.html"):
        used |= set(re.findall(r'data-i18n="([^"]+)"', path.read_text()))
    assert used == set(english)
    # (los manifiestos del RPM y del .deb nombran el mismo programa que el módulo)
    template = json.loads((ROOT / "packaging" / "firefox" / f"{bridge.NAME}.json.in").read_text())
    assert template == bridge.manifest("@HOST@")


def test_the_packed_extension(tmp_path):
    """tools/bundle-firefox.py: every file of firefox/, the same .xpi each time."""
    import zipfile

    first, second = tmp_path / "a.xpi", tmp_path / "b.xpi"
    for out in (first, second):
        subprocess.run([sys.executable, str(ROOT / "tools" / "bundle-firefox.py"), "--output", str(out)], check=True,
                       capture_output=True)
    assert first.read_bytes() == second.read_bytes()
    names = set(zipfile.ZipFile(first).namelist())
    assert {"manifest.json", "background.js", "android.html", "_locales/es/messages.json"} <= names


# --- py-slowdown ENLACE: a la ventana que corre ---

def other_start(qapp, code: str) -> str:
    """CODE run by another py-slowdown (a process of its own, as a second start is), while this one serves; what
    it prints."""
    import time

    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    run = subprocess.Popen([sys.executable, "-c", "from py_slowdown import instance\n" + code], env=env,
                           stdout=subprocess.PIPE, text=True)
    end = time.monotonic() + 60
    while run.poll() is None and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.01)
    return run.communicate(timeout=10)[0].strip()


def test_the_window_running_takes_the_link(qapp):
    from py_slowdown import instance

    taken = []
    assert other_start(qapp, f"print(instance.send({VIDEO!r}))") == "False"  # (nadie escucha todavía)
    server = instance.Server(taken.append)
    assert server.start()
    try:
        # (una segunda ventana no le quita el socket a la primera)
        assert other_start(qapp, "print(instance.Server(print).start())") == "False"
        assert other_start(qapp, f"print(instance.send({VIDEO!r}))") == "True"
        qapp.processEvents()
        assert taken == [VIDEO]
        # (lo que no parece un video se responde, pero no se abre)
        assert other_start(qapp, "print(instance._ask({'youtube': '../../etc'}))") == "True"
        qapp.processEvents()
        assert taken == [VIDEO]
    finally:
        server.stop()


def test_a_link_on_the_command_line(qapp, monkeypatch, tmp_path):
    """py-slowdown ENLACE: to the window running, if there is one (no other window); a file whose name looks like
    a link stays a file."""
    from py_slowdown import app, instance

    sent = []
    monkeypatch.setattr(instance, "send", lambda video: sent.append(video) or True)
    monkeypatch.setattr(app, "application_class", lambda: type(qapp))
    monkeypatch.setattr(type(qapp), "__new__", lambda cls, *a: qapp, raising=False)
    monkeypatch.setattr(type(qapp), "__init__", lambda self, *a: None, raising=False)
    assert app.main([f"https://youtu.be/{VIDEO}?si=abc"]) == 0
    assert sent == [VIDEO]


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
