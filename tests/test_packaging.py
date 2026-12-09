"""Tests of the packaging: the versions agree, and the files that make the
RPM and the AppImage are sound."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

import pytest

from py_slowdown import __version__

ROOT = Path(__file__).resolve().parent.parent


def spec_field(name: str) -> str:
    m = re.search(rf"^{name}:\s*(\S+)", (ROOT / "packaging/py-slowdown.spec").read_text(), re.M)
    return m.group(1) if m else ""


def test_versions_agree():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["version"] == __version__
    assert spec_field("Version") == __version__, "bump the spec: rpmdev-bumpspec -n VERSION"
    metainfo = (ROOT / "packaging/io.github.nivaca.py-slowdown.metainfo.xml").read_text()
    assert re.search(r'<release version="([^"]+)"', metainfo)[1] == __version__, "add the release to the metainfo"


def test_licence():
    """GPL-3.0-or-later everywhere, and pylibrb (GPL 2 only) not among the dependencies."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["license"] == "GPL-3.0-or-later" and spec_field("License") == "GPL-3.0-or-later"
    assert "<project_license>GPL-3.0-or-later</project_license>" in (
        ROOT / "packaging/io.github.nivaca.py-slowdown.metainfo.xml").read_text()
    assert not any(d.startswith("pylibrb") for d in project["dependencies"])


def test_spec_changelog_has_this_version():
    changelog = (ROOT / "packaging/py-slowdown.spec").read_text().split("%changelog", 1)[1]
    first = next(line for line in changelog.splitlines() if line.startswith("*"))
    assert first.rstrip().endswith(f"- {__version__}-{spec_field('Release').split('%')[0]}")


@pytest.mark.skipif(not shutil.which("desktop-file-validate"), reason="desktop-file-utils not installed")
def test_desktop_file():
    r = subprocess.run(["desktop-file-validate", str(ROOT / "packaging/py-slowdown.desktop")],
                       capture_output=True, text=True)
    assert r.stdout + r.stderr == ""


def test_slx_type():
    """The .slx files are a type of their own (shared-mime-info), which the menu entry opens and every package
    installs: the RPM, the Debian package, the AppImage (for its installer) and install.py."""
    import xml.etree.ElementTree as ET

    ns = {"m": "http://www.freedesktop.org/standards/shared-mime-info"}
    kind = ET.parse(ROOT / "packaging/py-slowdown-mime.xml").getroot().find("m:mime-type", ns)
    assert kind.get("type") == "application/x-py-slowdown"
    assert kind.find("m:glob", ns).get("pattern") == "*.slx"
    assert "application/x-py-slowdown;" in (ROOT / "packaging/py-slowdown.desktop").read_text()
    spec = (ROOT / "packaging/py-slowdown.spec").read_text()
    assert "%{buildroot}%{_datadir}/mime/packages/py-slowdown.xml" in spec
    assert "\n%{_datadir}/mime/packages/py-slowdown.xml\n" in spec
    for tool in ("bundle-deb.py", "bundle-appimage.py"):
        assert '-mime.xml"' in (ROOT / "tools" / tool).read_text(), tool
    assert '"packaging" / f"{NAME}-mime.xml"' in (ROOT / "install/install.py").read_text()
    assert '"$SHARE/mime/packages/$NAME.xml"' in (ROOT / "packaging/installer/install-run.sh").read_text()
    if shutil.which("update-mime-database"):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "packages").mkdir()
            shutil.copy(ROOT / "packaging/py-slowdown-mime.xml", Path(folder) / "packages" / "py-slowdown.xml")
            subprocess.run(["update-mime-database", folder], check=True, capture_output=True)
            assert "application/x-py-slowdown:*.slx" in (Path(folder) / "globs2").read_text()


def test_scripts_parse():
    assert subprocess.run(["bash", "-n", str(ROOT / "packaging/build-rpm.sh")]).returncode == 0
    for tool in ("release.py", "bundle-appimage.py", "bundle-deb.py", "build-libs.py", "icons.py"):
        compile((ROOT / "tools" / tool).read_text(), tool, "exec")


@pytest.mark.skipif(not shutil.which("rpmspec"), reason="rpm-build not installed")
def test_spec_parses():
    r = subprocess.run(["rpmspec", "-q", "--srpm", "--qf", "%{version}", str(ROOT / "packaging/py-slowdown.spec")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == __version__, r.stderr


def pinned_key() -> str:
    m = re.search(r'SIGNING_KEY="\$\{SIGNING_KEY:-([0-9A-F]{40})\}"', (ROOT / "packaging/build-rpm.sh").read_text())
    assert m, "build-rpm.sh must pin the project's signing key"
    return m.group(1)


@pytest.mark.skipif(not shutil.which("gpg"), reason="gpg not installed")
def test_the_shipped_key_is_the_pinned_one(tmp_path):
    r = subprocess.run(["gpg", "--batch", "--with-colons", "--show-keys",
                        str(ROOT / "packaging/RPM-GPG-KEY-py-slowdown")],
                       capture_output=True, text=True, env={"GNUPGHOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    fprs = [line.split(":")[9] for line in r.stdout.splitlines() if line.startswith("fpr:")]
    assert fprs and fprs[0] == pinned_key()


@pytest.mark.skipif(not all(shutil.which(t) for t in ("gpg", "git", "rpmbuild", "rpmspec")),
                    reason="gpg, git or rpm-build not installed")
def test_signing_without_the_key_says_how_to_import_it(tmp_path):
    """--sign uses only the pinned key: with an empty keyring it stops before building."""
    env = {"GNUPGHOME": str(tmp_path), "PATH": "/usr/bin:/bin", "RPMSIGN": "/bin/true"}
    r = subprocess.run(["bash", str(ROOT / "packaging/build-rpm.sh"), "--sign"], capture_output=True, text=True,
                       env=env)
    assert r.returncode == 1
    assert f"no secret key matching {pinned_key()}" in r.stderr and "gpg --import" in r.stderr


@pytest.mark.skipif(not (ROOT / "install").is_dir(), reason="the installers are not here")
def test_installers(tmp_path):
    """The installer parses, explains itself, and refuses what it can't do."""
    sh = ROOT / "install/install.sh"
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    # install.sh only finds a Python and runs install.py with it, which does the rest
    py = ROOT / "install/install.py"
    assert os.access(sh, os.X_OK) and os.access(py, os.X_OK)
    assert 'exec "$PYTHON" "$HERE/install.py" "$@"' in sh.read_text()
    r = subprocess.run(["bash", str(sh), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--uninstall" in r.stdout and "#" not in r.stdout
    r = subprocess.run(["bash", str(sh), "--unisntall"], capture_output=True, text=True,
                       env={"HOME": str(tmp_path), "PATH": os.environ["PATH"]})
    assert r.returncode == 1 and "unknown option: --unisntall" in r.stderr
    r = subprocess.run(["bash", str(sh), "--python"], capture_output=True, text=True)
    assert r.returncode == 1 and "--python needs a Python" in r.stderr
    # with no Python at all on the PATH (only what the starter itself needs)
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("uname", "dirname"):
        (tools / name).symlink_to(shutil.which(name))
    r = subprocess.run(["/bin/bash", str(sh)], capture_output=True, text=True,
                       env={"HOME": str(tmp_path), "PATH": str(tools)})
    assert r.returncode == 1 and "needs Python 3.14 or later" in r.stderr and "uv python install" in r.stderr
    r = subprocess.run(["bash", str(sh), "--python", str(tmp_path / "none")], capture_output=True, text=True,
                       env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 1 and "3.14 or later" in r.stderr
    assert not (tmp_path / ".local").exists()  # (nothing made)


def test_the_libraries_are_pinned():
    """tools/build-libs.py builds from sources checked by their SHA-256, for glibc 2.28."""
    text = (ROOT / "tools/build-libs.py").read_text()
    assert len(re.findall(r'"sha256": "[0-9a-f]{64}"', text)) == 2
    assert 'TARGET = "x86_64-linux-gnu.2.28"' in text and re.search(r'"ziglang==[0-9.]+"', text)


def test_the_manual_is_up_to_date():
    """The manual pages are the help of the command line (tools/manpage.py)."""
    import sys

    r = subprocess.run([sys.executable, str(ROOT / "tools/manpage.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(not shutil.which("appstreamcli"), reason="appstream not installed")
def test_metainfo():
    r = subprocess.run(["appstreamcli", "validate", "--no-net", "--pedantic",
                        str(ROOT / "packaging/io.github.nivaca.py-slowdown.metainfo.xml")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_icons():
    """The icons of every size, made from the SVG by tools/icons.py, for the menus, macOS and Windows."""
    icons = ROOT / "src/py_slowdown/icons"
    for n in (16, 22, 24, 32, 48, 64, 96, 128, 192, 256, 512):
        assert (icons / f"linux/hicolor/{n}x{n}/apps/py-slowdown.png").is_file()
    assert (icons / "linux/hicolor/scalable/apps/py-slowdown.svg").read_bytes() == (icons / "py-slowdown.svg").read_bytes()
    assert (icons / "macos/py-slowdown.icns").read_bytes()[:4] == b"icns"
    assert (icons / "windows/py-slowdown.ico").is_file()


@pytest.mark.skipif(shutil.which("bash") is None or __import__("os").name == "nt", reason="AppRun is bash, for Linux")
def test_the_appimage_starts_the_window(tmp_path):
    """The AppImage's AppRun runs the program with its own Python, passing on what it was given."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("bundle", ROOT / "tools" / "bundle-appimage.py")
    bundle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bundle)
    fake = tmp_path / "python"
    fake.write_text('#!/bin/bash\necho "$@"\n')  # (says what it was asked to run)
    fake.chmod(0o755)
    apprun = tmp_path / "AppRun"
    apprun.write_text(bundle.APPRUN % {"python": "python"})
    apprun.chmod(0o755)
    out = subprocess.run([str(apprun), "talk.mp3"], capture_output=True, text=True, check=True,
                         env={"PATH": "/usr/bin:/bin", "PYTHONPATH": "/elsewhere"}).stdout.strip()
    assert out == "-m py_slowdown talk.mp3"


def test_keep_in_dist(tmp_path):
    """dist/ keeps the newest source package and ZIP, in place of older ones; anything else there stays."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("release", ROOT / "tools" / "release.py")
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    out = tmp_path / "build" / "release"
    out.mkdir(parents=True)
    for made, _ in release.KEPT:
        (tmp_path / made).write_text("new")
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "py_slowdown-0.0.1.tar.gz").write_text("old")
    (dist / "py-slowdown-0.0.1.zip").write_text("old")
    (dist / "py-slowdown-0.0.1-1.fc45.noarch.rpm").write_text("rpm")
    assert release.keep_in_dist(tmp_path) == 0
    names = sorted(p.name for p in dist.iterdir())
    assert names == sorted(["py-slowdown-0.0.1-1.fc45.noarch.rpm", Path(release.SDIST).name, Path(release.ZIP).name])
