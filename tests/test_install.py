"""install/install.py, el instalador desde el código fuente (Linux y macOS): las carpetas que elige, los enlaces
de las órdenes, la entrada del menú y sus iconos, la aplicación de macOS y lo que quita, todo en una carpeta
personal hecha para la prueba. No hace el entorno ni llama a pip: eso lo prueba installers.yml."""

from __future__ import annotations

import importlib.util
import os
import plistlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "install" / "install.py").is_file(), reason="the installers are not here")


@pytest.fixture
def installer(tmp_path, monkeypatch):
    """The module install.py, with a home folder of the test's own."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "nothing"))  # (no update-desktop-database, no iconutil)
    (tmp_path / "home").mkdir()
    spec = importlib.util.spec_from_file_location("installer", ROOT / "install" / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_places(installer, tmp_path, monkeypatch):
    home = tmp_path / "home"
    where = installer.places("linux")
    assert where["venv"] == home / ".local/share/py-slowdown/venv"
    assert where["applications"] == home / ".local/share/applications"
    assert where["bin"] == home / ".local/bin"
    # ~/bin, when it exists; XDG_DATA_HOME, unless empty
    (home / "bin").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    where = installer.places("linux")
    assert where["bin"] == home / "bin" and where["venv"] == tmp_path / "data/py-slowdown/venv"
    monkeypatch.setenv("XDG_DATA_HOME", "")
    assert installer.places("linux")["data"] == home / ".local/share/py-slowdown"
    mac = installer.places("macos")
    assert mac["venv"] == home / "Library/Application Support/py-slowdown/venv"
    assert mac["app"] == home / "Applications/py-slowdown.app"


def test_good_python(installer, tmp_path):
    assert installer.good_python(sys.executable)
    assert not installer.good_python(str(tmp_path / "none"))


def test_links(installer, tmp_path, capsys):
    where = installer.places("linux")
    installer.link_command("py-slowdown", where)
    link = where["bin"] / "py-slowdown"
    assert os.readlink(link) == str(where["venv"] / "bin/py-slowdown")
    assert "is not on your PATH" in capsys.readouterr().out
    # a link elsewhere is replaced; a file is left alone
    link.unlink()
    link.symlink_to("/elsewhere")
    installer.link_command("py-slowdown", where)
    assert os.readlink(link) == str(where["venv"] / "bin/py-slowdown")
    assert "which pointed to /elsewhere" in capsys.readouterr().out
    link.unlink()
    link.write_text("mine")
    installer.link_command("py-slowdown", where)
    assert link.read_text() == "mine" and "is not a link" in capsys.readouterr().err


def test_menu_and_uninstall(installer, tmp_path, capsys):
    where = installer.places("linux")
    for command in installer.COMMANDS:
        installer.link_command(command, where)
    installer.menu_linux(where)
    entry = (where["applications"] / "py-slowdown.desktop").read_text()
    assert f'\nExec="{where["venv"]}/bin/py-slowdown" %f\n' in entry
    assert entry.count("Exec=") == (ROOT / "packaging/py-slowdown.desktop").read_text().count("Exec=")
    icon = where["hicolor"] / "48x48/apps/py-slowdown.png"
    # the type of the .slx files, from packaging/
    assert (where["mime"] / "packages/py-slowdown.xml").read_bytes() == \
        (ROOT / "packaging/py-slowdown-mime.xml").read_bytes()
    assert icon.read_bytes() == (installer.ICONS / "48x48/apps/py-slowdown.png").read_bytes()
    # a file of the user's own in ~/.local/bin stays; the settings are not touched
    (where["bin"] / "other").write_text("x")
    (where["venv"] / "bin").mkdir(parents=True)
    installer.uninstall()
    out = capsys.readouterr().out
    assert not (where["bin"] / "py-slowdown").is_symlink() and not where["venv"].exists()
    assert not where["data"].exists() and (where["bin"] / "other").exists()
    assert not (where["applications"] / "py-slowdown.desktop").exists() and not icon.exists()
    assert "its icons" in out and "the type of the .slx files" in out and "The settings were kept" in out
    assert not (where["mime"] / "packages/py-slowdown.xml").exists()


def test_uninstall_leaves_what_is_not_its_own(installer, capsys):
    where = installer.places("linux")
    where["bin"].mkdir(parents=True)
    (where["bin"] / "py-slowdown").symlink_to("/elsewhere/py-slowdown")
    where["applications"].mkdir(parents=True)
    (where["applications"] / "py-slowdown.desktop").write_text("[Desktop Entry]\nExec=py-slowdown %f\n")
    installer.uninstall()
    assert (where["bin"] / "py-slowdown").is_symlink()
    assert (where["applications"] / "py-slowdown.desktop").exists()
    assert "its icons" not in capsys.readouterr().out


def test_app_macos(installer):
    where = installer.places("macos")
    installer.app_macos(where, version="1.2.3")
    app = where["app"]
    starter = app / "Contents/MacOS/py-slowdown"
    assert starter.stat().st_mode & 0o777 == 0o755
    assert starter.read_text() == f'#!/bin/sh\nexec "{where["venv"]}/bin/python" -m py_slowdown "$@"\n'
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == "1.2.3" and info["CFBundleExecutable"] == "py-slowdown"
    assert info["CFBundleIdentifier"] == "io.github.nivaca.py-slowdown" and info["LSMinimumSystemVersion"] == "13.0"
    assert "slx" in info["UTExportedTypeDeclarations"][0]["UTTypeTagSpecification"]["public.filename-extension"]
    # every size of the .icns has its PNG among the icons
    for _name, size in installer.ICONSET:
        assert (installer.ICONS / f"{size}x{size}/apps/py-slowdown.png").is_file()


def test_missing_libraries(installer):
    with pytest.raises(SystemExit, match="rubberband-libs portaudio"):
        installer.missing_libraries("linux")
    with pytest.raises(SystemExit, match="brew install rubberband"):
        installer.missing_libraries("macos")


def test_options(installer, capsys):
    with pytest.raises(SystemExit, match="unknown option: --unisntall"):
        installer.main(["--unisntall"])
    with pytest.raises(SystemExit, match="needs Python 3.14 or later"):
        installer.install("/nonexistent/python")
