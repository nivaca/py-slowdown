#!/usr/bin/env python3
"""Publica una versión de py-slowdown en GitHub (con gh): la etiqueta vVERSIÓN (la versión de pyproject.toml), firmada, con el wheel, el
paquete del código, un ZIP del código, la AppImage, el paquete de Debian y el RPM firmado adjuntos (el RPM
también en Copr), y el código de la biblioteca Rubber Band que llevan dentro la AppImage y el paquete de Debian
(la GPL lo pide), cada uno con su firma (ARCHIVO.asc), con SHA256SUMS y su firma, y con la clave pública que
las comprueba todas; y (--pypi) el wheel y el paquete del código en PyPI.

Todo se firma con la clave del proyecto (SIGNING_KEY de packaging/build-rpm.sh), y cada firma se comprueba
con la clave pública que se publica, antes de publicar nada.

    uv run python tools/release.py [--notes TEXT | --notes-file FILE] [--no-rpm | --no-copr] [--pypi]
                                   [--no-build] [--no-appimage] [--no-firefox] [--no-tests] [--redo]
                                   [--dry-run] [--yes]

Los instaladores de Windows y macOS no se publican: quien necesite uno lo hace en su sistema con
tools/bundle-installer.py (véase el README).

En orden, cada paso solo si hace falta:

1. comprueba que el repositorio esté en main, sin nada por confirmar, que
   las versiones coincidan (pyproject.toml, __init__.py y, salvo con --no-rpm,
   el spec), que las herramientas estén instaladas (gh, gpg; salvo con
   --no-rpm, rpmbuild y copr-cli) y que la clave de firma esté en gpg;
2. corre las pruebas (salvo con --no-tests);
3. hace el wheel y el paquete del código (uv build), el ZIP del código
   (git archive de HEAD), las bibliotecas de la AppImage
   (tools/build-libs.py), la AppImage (tools/bundle-appimage.py),
   y el paquete de Debian y el instalador para Linux (.run) que salen de ella
   (tools/bundle-deb.py, tools/bundle-run.py), y, salvo con --no-firefox, la
   extensión de Firefox “Abrir en py-slowdown” si cambió (su versión, en
   firefox/manifest.json, es entonces la de esta entrega; si cambió sin versión
   nueva, se detiene antes de empezar; sin cambios no sale, y las notas dicen en
   qué entrega está la última) (tools/bundle-firefox.py), que Mozilla firma (tools/amo.py: se manda a addons.mozilla.org sin listar, con
   las claves de la API del llavero, y se baja firmada),
   en build/release/, salvo con --no-build (entonces se usan los que haya en
   build/release/); salvo con --no-rpm, también el RPM firmado en build/rpm/
   (packaging/build-rpm.sh --sign, que comprueba su firma; gpg pide la
   frase de contraseña); luego firma cada archivo (tools/sign_release.py:
   ARCHIVO.asc, build/release/SHA256SUMS y su .asc) y comprueba cada firma solo
   con la clave pública que se publica (packaging/RPM-GPG-KEY-py-slowdown);
4. salvo con --no-rpm o --no-copr, manda el RPM de código firmado a Copr (copr-cli build, proyecto
   nivaca/py-slowdown). Copr lo compila para cada Fedora del proyecto y lo
   firma con su propia clave. Cada compilación necesita una versión-revisión
   mayor que la anterior, así que el spec debe haberse subido antes
   (rpmdev-bumpspec; véase packaging/RELEASING.md). Va primero, y espera su resultado: Copr vuelve a correr las
   pruebas en cada Fedora, y si falla, el script se detiene antes de la etiqueta, sin
   haber publicado nada en GitHub;
5. pone en HEAD la etiqueta vVERSIÓN, firmada con la misma clave (git tag
   --sign), y la comprueba (git tag -v). Si la etiqueta ya está en otro
   commit, se detiene, salvo que --redo la mueva;
6. sube main y la etiqueta a origin, que es GitHub (--redo sube la etiqueta
   con --force);
7. en GitHub, hace la versión de la etiqueta, o conserva la que haya,
   y le adjunta los archivos, en lugar de los que tengan el mismo nombre;
8. salvo con --no-apt (o --no-appimage, con el que no hay paquete de Debian),
   añade el paquete de Debian al repositorio APT de estos programas,
   github.com/nivaca/apt, con su herramienta (../apt/tools/apt_repo.py: el
   índice firmado y comprobado);
9. con --pypi, sube el wheel y el paquete del código a PyPI (uv publish,
   con el token de la API en $UV_PUBLISH_TOKEN). PyPI nunca acepta dos veces
   un archivo: con --redo, los que ya están se saltan, no se reemplazan.

Hecha la publicación, aquí solo quedan, en dist/, el RPM (que packaging/build-rpm.sh copia allí y deja
también en build/rpm/), el paquete fuente (.tar.gz), el ZIP del código y la extensión de Firefox firmada
(.xpi), cada uno en lugar de los de versiones anteriores; lo demás (la rueda, la AppImage, SHA256SUMS y todas las firmas) ya lo tienen GitHub
y Zenodo. Al final se borran build/release/ y build/zenodo/, y la firma del código de Rubber Band (build/libs/
conserva el código mismo, para la compilación siguiente), porque GitHub y Zenodo ya tienen lo que
contenían.

Antes de hacer nada, muestra las órdenes que va a correr y pregunta; con --yes
no pregunta, y con --dry-run solo las muestra. Las notas de una versión nueva son
--notes, --notes-file o, si no, las que hace GitHub con los commits; una versión
que ya está conserva sus notas.

El depósito para Zenodo se reúne en build/zenodo/ después de la etiqueta (tools/zenodo.py collect: el árbol
de la etiqueta, firmado, con SHA256SUMS y la clave pública), y al final se sube a Zenodo y se publica (el token
está en $ZENODO_TOKEN o en el llavero, véase tools/zenodo.py), salvo con --no-zenodo. Allí se publica con un
DOI nuevo; con --zenodo-draft queda como borrador, para publicarlo a mano.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
TAG = f"v{VERSION}"
TITLE = f"py-slowdown {VERSION}"
BRANCH = "main"
# Lo que se publica se hace en build/release/, no en dist/: en local se guardan, en dist/, solo el RPM, el paquete
# fuente y el ZIP, la última versión de cada uno
OUT = "build/release"
WHEEL = f"{OUT}/py_slowdown-{VERSION}-py3-none-any.whl"
SDIST = f"{OUT}/py_slowdown-{VERSION}.tar.gz"
ZIP = f"{OUT}/py-slowdown-{VERSION}.zip"
# Los paquetes que se guardan en dist/ (además del RPM), la última versión de cada clase: (archivo, patrón de los viejos)
KEPT = ((SDIST, "py_slowdown-*.tar.gz"), (ZIP, "py-slowdown-*.zip"))
# La extensión de Firefox: sin firmar en build/firefox/, firmada por Mozilla la que se publica
XPI_UNSIGNED = f"build/firefox/py-slowdown-firefox-{VERSION}.xpi"
XPI = f"{OUT}/py-slowdown-firefox-{VERSION}.xpi"
# La extensión firmada también se guarda en dist/, la última: solo si la versión la hizo (no con --no-firefox)
KEPT_IF_MADE = ((XPI, "py-slowdown-firefox-*.xpi"),)
MANIFEST = "firefox/manifest.json"


def extension_version() -> str:
    """The version of the Firefox extension: its own, raised only when its code changes (see extension_news)."""
    import json

    return json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))["version"]


def extension_news() -> str:
    """What changed in firefox/ since its version was last raised (the commit that last touched the "version"
    line of its manifest): '' if nothing, else the names of the files changed. Then the extension needs a
    new version, that of this release: Mozilla takes each number once, and only a new one is sent to it."""
    raised = subprocess.run(["git", "log", "-1", "--format=%H", "-G", '"version"', "--", MANIFEST], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    if not raised:
        return ""
    return subprocess.run(["git", "diff", "--name-only", raised, "HEAD", "--", "firefox"], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip().replace("\n", ", ")
APPIMAGE = f"{OUT}/py-slowdown-{VERSION}-x86_64.AppImage"
DEB = f"{OUT}/py-slowdown_{VERSION}-1_amd64.deb"  # (hecho de la AppImage, va con ella)
# La herramienta del repositorio APT de estos programas: el proyecto apt, junto a este (github.com/nivaca/apt)
APT_TOOL = Path(__file__).resolve().parent.parent.parent / "apt" / "tools" / "apt_repo.py"
# The source of the Rubber Band compiled into the AppImage and the .deb (tools/build-libs.py): it is published
# with them, as the GPL asks of whoever distributes a program built from it.
RUBBERBAND_SOURCE = "build/libs/rubberband-4.0.0.tar.bz2"
RUN = f"{OUT}/py-slowdown-{VERSION}-linux-x86_64.run"  # (el instalador para Linux, hecho de la AppImage)
SPEC = "packaging/py-slowdown.spec"
PUBLIC_KEY = "packaging/RPM-GPG-KEY-py-slowdown"  # (the public key published with every release)
SUMS = f"{OUT}/SHA256SUMS"
COPR_PROJECT = "py-slowdown"  # (of the copr-cli user, nivaca)
REMOTES = {"github": "origin"}  # (solo GitHub, desde el 1 de diciembre de 2026)


#  Quien firma la etiqueta lleva el correo de la clave, para que
#  GitHub la muestre como verificada (no cambia el de los commits)
TAGGER = ("-c", "user.email=nivaca@fastmail.com")


def signing_key() -> str:
    """The project's signing key, as packaging/build-rpm.sh pins it."""
    m = re.search(r'SIGNING_KEY="\$\{SIGNING_KEY:-([0-9A-F]{40})\}"', (ROOT / "packaging/build-rpm.sh").read_text())
    return m.group(1) if m else ""


def init_version() -> str:
    m = re.search(r'^__version__ = "([^"]+)"', (ROOT / "src/py_slowdown/__init__.py").read_text(), re.M)
    return m.group(1) if m else ""


def rpm_nvr() -> str:
    """NAME-VERSION-RELEASE of the RPM that build-rpm.sh makes (py-slowdown-0.1.0-1.fc45)."""
    try:
        nvr = subprocess.run(["rpmspec", "-q", "--srpm", "--qf", "%{name}-%{version}-%{release}", SPEC], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("release.py: rpmspec cannot read the spec (sudo dnf install rpm-build)")
    if not nvr.startswith(f"py-slowdown-{VERSION}-"):
        sys.exit(f"release.py: {SPEC} is not at version {VERSION} (rpmdev-bumpspec -n {VERSION} ...)")
    return nvr


def rpm() -> str:
    return f"build/rpm/RPMS/noarch/{rpm_nvr()}.noarch.rpm"


def srpm() -> str:
    return f"build/rpm/SRPMS/{rpm_nvr()}.src.rpm"


def outside_env() -> dict[str, str]:
    """The environment without this project's virtual environment (uv run's), for the
    RPM build: it builds and tests with Fedora's own Python and packages."""
    venv = os.environ.get("VIRTUAL_ENV")
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "UV_RUN_RECURSION_DEPTH")}
    if venv:
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if not p.startswith(venv))
    return env


class Release:
    """The steps, run (or only shown) in order."""

    def __init__(self, args):
        self.args = args
        self.planned: list[tuple[str, list[str]]] = []

    def read(self, *command, check=True) -> str:
        """The output of COMMAND (which only reads, so it runs even with --dry-run)."""
        out = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        if check and out.returncode != 0:
            sys.exit(f"release.py: {shlex.join(command)}: {(out.stderr or out.stdout).strip()}")
        return out.stdout.strip() if out.returncode == 0 else ""

    def plan(self, description: str, *command):
        self.planned.append((description, [str(c) for c in command]))

    def run_plan(self):
        print(f"Releasing {TAG}:")
        for description, command in self.planned:
            print(f"\n  # {description}\n  {shlex.join(command)}")
        print()
        if self.args.dry_run:
            return
        if not self.args.yes:
            answer = input("Run these commands? [y/N] ").strip().lower()
            if answer not in ("y", "yes", "s", "sí", "si"):
                sys.exit("Nothing done.")
        for description, command in self.planned:
            print(f"\n==> {description}", flush=True)
            if subprocess.run(command, cwd=ROOT, env=outside_env() if command[0].startswith("packaging/")
                              else None).returncode != 0:
                sys.exit(f"release.py: failed: {shlex.join(command)}\nThe steps before it were done; after fixing "
                         "the cause, run the script again (with --redo if the tag was already moved).")
        print(f"\nReleased {TAG}.")

    # -------------------------------------------------------------- checks

    def check(self):
        tools = ["git", "uv"] + [t for t, f in (("gh", "github"),) if f in self.forges]
        tools += ["gpg"]
        if self.args.rpm:
            tools += ["rpmbuild", "rpmsign"] + ([] if self.args.no_copr else ["copr-cli"])
        for tool in tools:
            if not shutil.which(tool):
                sys.exit(f"release.py: {tool} is not installed")
        if self.args.pypi and not os.environ.get("UV_PUBLISH_TOKEN"):
            sys.exit("release.py: --pypi needs a PyPI API token in $UV_PUBLISH_TOKEN (make one at "
                     "https://pypi.org/manage/account/token/)")
        # Todo se firma, siempre: sin la clave no hay versión.
        key = signing_key()
        have = subprocess.run(["gpg", "--batch", "--list-secret-keys", key], capture_output=True).returncode
        if not key or have != 0:
            sys.exit(f"release.py: the signing key {key or '(none pinned)'} is not in this machine's gpg "
                     "keyring; import it first (see packaging/RELEASING.md)")
        if not (ROOT / PUBLIC_KEY).is_file():
            sys.exit(f"release.py: there is no {PUBLIC_KEY}, the public key published with the release")
        if init_version() != VERSION:
            sys.exit(f"release.py: pyproject.toml says {VERSION}, src/py_slowdown/__init__.py says "
                     f"{init_version()}")
        branch = self.read("git", "rev-parse", "--abbrev-ref", "HEAD")
        if branch != BRANCH:
            sys.exit(f"release.py: on branch {branch}, not {BRANCH}")
        if self.read("git", "status", "--porcelain"):
            message = "there are changes not committed (see git status)"
            if not self.args.dry_run:
                sys.exit(f"release.py: {message}")
            print(f"release.py: (dry run) {message}", file=sys.stderr)
        # Una extensión cambiada sin versión nueva no saldría: se dice antes de empezar
        if not self.args.no_firefox and extension_version() != VERSION:
            changed = extension_news()
            if changed:
                sys.exit(f"release.py: the Firefox extension changed since its version {extension_version()} "
                         f"({changed}): set \"version\" in {MANIFEST} to {VERSION}, or --no-firefox")
        # (sin las claves de addons.mozilla.org se para aquí, antes de hacer nada)
        if XPI in self.files and not self.args.no_build:
            keys = subprocess.run([sys.executable, str(ROOT / "tools" / "amo.py"), "check-keys"], capture_output=True,
                                  text=True)
            if keys.returncode != 0:
                sys.exit(f"release.py: {keys.stderr.strip().removeprefix('tools/amo.py: ')} (or --no-firefox)")

    def repos(self) -> dict[str, str]:
        """{forge: owner/name}, from the push addresses of the remotes."""
        found = {}
        for forge in self.forges:
            url = self.read("git", "remote", "get-url", "--push", REMOTES[forge], check=False)
            m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
            if not m:
                sys.exit(f"release.py: the remote {REMOTES[forge]} does not push to {forge} (git remote -v)")
            found[forge] = m[1]
        return found

    # -------------------------------------------------------------- steps

    def tests(self):
        if not self.args.no_tests:
            # (a la vez, cada archivo en su proceso: tools/test.py, como el %check del RPM)
            self.plan("Run the tests", "uv", "run", "python", "tools/test.py")

    def build(self):
        if self.args.no_build:
            for f in self.files:
                if not (ROOT / f).is_file():
                    sys.exit(f"release.py: there is no {f} (leave out --no-build to make it)")
            return
        self.plan(f"Make the folder of the release, {OUT}/", "mkdir", "-p", OUT)
        self.plan("Make the wheel and the source package", "uv", "build", "--out-dir", OUT)
        self.plan("Make the ZIP of the source", "git", "archive", "--format=zip", f"--prefix=py-slowdown-{VERSION}/",
                  "--output", ZIP, "HEAD")
        if APPIMAGE in self.files:
            self.plan("Compile Rubber Band and PortAudio for the AppImage", "uv", "run", "python",
                      "tools/build-libs.py")
            self.plan("Make the AppImage", "uv", "run", "python", "tools/bundle-appimage.py", "--output", OUT)
            self.plan("Make the Debian package", "uv", "run", "python", "tools/bundle-deb.py", "--appimage", APPIMAGE,
                      "--output", OUT)
            self.plan("Make the installer for Linux", "uv", "run", "python", "tools/bundle-run.py", "--appimage",
                      APPIMAGE, "--output", OUT)
        if XPI in self.files:
            self.plan("Pack the Firefox extension", "uv", "run", "python", "tools/bundle-firefox.py", "--output",
                      XPI_UNSIGNED)
            self.plan("Have Mozilla sign it (unlisted on addons.mozilla.org)", "uv", "run", "python", "tools/amo.py",
                      "sign", XPI_UNSIGNED, "--output", XPI)
        if self.args.rpm:
            self.plan("Make the signed RPM", "packaging/build-rpm.sh", "--sign")

    def sign(self):
        """Every file published signed (FILE.asc), with SHA256SUMS and its signature, and each signature checked
        with only the public key published."""
        signed = [f for f in self.files if f != PUBLIC_KEY]
        self.plan("Sign the files, and check each signature with the published key", sys.executable,
                  "tools/sign_release.py", "--key", signing_key(), "--public", PUBLIC_KEY, "--sums", SUMS, *signed)
        self.files = signed + [f"{f}.asc" for f in signed] + [SUMS, f"{SUMS}.asc", PUBLIC_KEY]

    def tag(self):
        head = self.read("git", "rev-parse", "HEAD")
        tagged = self.read("git", "rev-parse", "--verify", "--quiet", f"refs/tags/{TAG}^{{commit}}", check=False)
        if tagged and tagged != head and not self.args.redo:
            sys.exit(f"release.py: {TAG} is already the tag of {tagged[:7]}, not of HEAD ({head[:7]}); --redo "
                     "moves it (and replaces the files of the releases)")
        if tagged != head:
            self.plan("Move the tag to HEAD, signed" if tagged else "Tag HEAD, signed", "git", *TAGGER, "tag", "--force",
                      "--sign", "--local-user", signing_key(), TAG, "--message", TITLE)
            self.plan("Check the signature of the tag", "git", "tag", "--verify", TAG)
        for forge in self.forges:
            remote = REMOTES[forge]
            self.plan(f"Push {BRANCH} to {remote}", "git", "push", remote, BRANCH)
            if self.args.redo:
                self.plan(f"Push the tag to {remote} (replacing it)", "git", "push", "--force", remote,
                          f"refs/tags/{TAG}")
                continue
            there = self.read("git", "ls-remote", "--tags", remote, f"refs/tags/{TAG}^{{}}", check=False)
            on_remote = there.split()[0] if there else ""
            if on_remote == head:
                continue
            if on_remote:
                sys.exit(f"release.py: on {remote}, {TAG} is the tag of {on_remote[:7]}; --redo moves it")
            self.plan(f"Push the tag to {remote}", "git", "push", remote, f"refs/tags/{TAG}")

    def notes(self) -> list[str]:
        # (sin extensión nueva, las notas dicen dónde está la última)
        tail = "" if XPI in self.files or self.args.no_firefox else (
            f"\n\nThe Firefox extension did not change: its latest version, {extension_version()}, is attached to "
            f"the release v{'.'.join(extension_version().split('.')[:3])}.\n")
        if self.args.notes_file:
            if not tail:
                return ["--notes-file", self.args.notes_file]
            return ["--notes", Path(self.args.notes_file).read_text(encoding="utf-8").rstrip("\n") + tail]
        if self.args.notes:
            return ["--notes", self.args.notes + tail]
        return ["--generate-notes"] + (["--notes", tail.strip()] if tail else [])

    def github(self, repo: str):
        exists = subprocess.run(["gh", "release", "view", TAG, "--repo", repo], cwd=ROOT,
                                capture_output=True).returncode == 0
        if exists:
            self.plan("GitHub: attach the files to the release (replacing those there)", "gh", "release", "upload",
                      TAG, *self.files, "--clobber", "--repo", repo)
        else:
            self.plan("GitHub: make the release", "gh", "release", "create", TAG, *self.files, "--title", TITLE,
                      "--verify-tag", *self.notes(), "--repo", repo)

    def copr(self):
        if self.args.no_build and not (ROOT / srpm()).is_file():
            sys.exit(f"release.py: there is no {srpm()} (leave out --no-build to make it)")
        self.plan(f"Copr: build the RPM (project {COPR_PROJECT})", "copr-cli", "build", COPR_PROJECT, srpm())

    def pypi(self):
        self.plan("PyPI: upload the wheel and the source package", "uv", "publish",
                  "--check-url", "https://pypi.org/simple/", WHEEL, SDIST)

    def apt(self):
        """The Debian package added to the APT repository of these programs (github.com/nivaca/apt), by its own
        tool, which keeps only the newest version, signs the index and checks it before uploading."""
        if not APT_TOOL.is_file():
            sys.exit(f"release.py: {APT_TOOL} is not there (clone github.com/nivaca/apt beside this project, "
                     "or use --no-apt)")
        self.plan("APT: add the Debian package to github.com/nivaca/apt", sys.executable, str(APT_TOOL), "add", DEB)

    def zenodo_collect(self):
        """The deposit of the release for Zenodo, in build/zenodo/ (tools/zenodo.py): the tree of the tag, signed,
        with SHA256SUMS and the public key, each signature checked with only that key."""
        self.plan("Zenodo: collect the deposit in build/zenodo/", sys.executable, "tools/zenodo.py", "collect",
                  "--tag", TAG)

    def zenodo_upload(self):
        """Unless --no-zenodo, build/zenodo/ uploaded to Zenodo and published (with
        --zenodo-draft, only as a draft, published there by hand)."""
        if self.args.no_zenodo:
            return
        # (sin token se para aquí, antes de hacer nada, y no al final de la versión)
        if not self.args.dry_run:
            done = subprocess.run([sys.executable, "tools/zenodo.py", "check-token"], cwd=ROOT, check=False,
                                  capture_output=True, text=True)
            if done.returncode != 0:
                sys.exit(f"release.py: the upload to Zenodo needs a token: {done.stderr.strip()}\n"
                         "(--no-zenodo leaves it out)")
        publish = [] if self.args.zenodo_draft else ["--publish"]
        what = " as a draft (not published)" if self.args.zenodo_draft else " and publish it"
        self.plan("Zenodo: upload the deposit" + what, sys.executable, "tools/zenodo.py", "upload", *publish)

    def __call__(self):
        a = self.args
        self.forges = ["github"]  # (GitHub only)
        a.rpm = not a.no_rpm  # (the signed RPM, always, unless --no-rpm)
        self.files = [WHEEL, SDIST, ZIP] + ([] if a.no_appimage else [APPIMAGE, DEB, RUN, RUBBERBAND_SOURCE])
        # La extensión de Firefox, solo si cambió: su versión es entonces la de esta entrega (ver extension_news)
        if not a.no_firefox and extension_version() == VERSION:
            self.files += [XPI]
        if a.rpm:
            self.files += [rpm()]
        self.files += [PUBLIC_KEY]
        self.check()
        repos = self.repos()
        self.tests()
        self.build()
        self.sign()
        # Siempre en este orden: Copr, la etiqueta, GitHub. Copr vuelve a correr las pruebas en cada
        # Fedora, y copr-cli espera su resultado: si falla, nada se ha publicado aún en GitHub.
        if a.rpm and not a.no_copr:
            self.copr()
        self.tag()
        self.zenodo_collect()
        for forge in self.forges:
            getattr(self, forge)(repos[forge])
        if not a.no_appimage and not a.no_apt:
            self.apt()
        if a.pypi:
            self.pypi()
        self.zenodo_upload()
        self.clean_up()
        self.run_plan()

    def clean_up(self):
        """Once all is published: dist/ keeps the RPM (copied by build-rpm.sh), the source package, the ZIP and the
        .xpi, the newest of each; the rest of build/release/ is deleted, as it is on GitHub and on Zenodo."""
        self.plan("Keep the source package, the ZIP and the .xpi in dist/, in place of older ones", sys.executable,
                  "tools/release.py", "--keep-in-dist")
        # (el código de Rubber Band se queda en build/libs/, donde tools/build-libs.py lo busca; su firma, no)
        # (también la extensión sin firmar de build/firefox/: la firmada queda en dist/, y nada se guarda dos veces)
        self.plan("Delete what was published from build/ (only the RPM stays there)", "rm", "-rf", OUT, "build/zenodo",
                  "build/firefox", f"{RUBBERBAND_SOURCE}.asc")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tools/release.py",
                                     description=f"Publish {TAG} on GitHub, with the wheel, the source "
                                                 "package, the ZIP, the AppImage, the Debian package, the Firefox "
                                                 "extension and the RPM (also on Copr), all signed.")
    notes = parser.add_mutually_exclusive_group()
    notes.add_argument("--notes", metavar="TEXT", help="the notes of a new release")
    notes.add_argument("--notes-file", metavar="FILE", help="the notes of a new release, from FILE")
    parser.add_argument("--rpm", action="store_true",
                        help="(the signed RPM, and a Copr build of it, are made always now: kept for older scripts)")
    parser.add_argument("--no-rpm", action="store_true", help="without the RPM (nor its Copr build)")
    parser.add_argument("--no-copr", action="store_true", help="don't send the RPM to Copr")
    parser.add_argument("--no-apt", action="store_true",
                        help="don't add the Debian package to the APT repository (github.com/nivaca/apt)")
    parser.add_argument("--pypi", action="store_true",
                        help="also upload the wheel and the source package to PyPI ($UV_PUBLISH_TOKEN)")
    parser.add_argument("--no-build", action="store_true",
                        help="use the files in build/release/ (and build/rpm/) as they are")
    parser.add_argument("--no-appimage", action="store_true", help="without the AppImage (nor the Debian package)")
    parser.add_argument("--no-firefox", action="store_true",
                        help="without the Firefox extension (which needs the API keys of "
                             "addons.mozilla.org in the keyring: see tools/amo.py)")
    parser.add_argument("--no-tests", action="store_true", help="don't run the tests first")
    parser.add_argument("--redo", action="store_true",
                        help=f"move {TAG} to HEAD if it is on another commit (here and on the remotes), and "
                             "replace the files of the releases")
    parser.add_argument("--no-zenodo", action="store_true",
                        help="don't upload build/zenodo/ to Zenodo (by default it is uploaded and "
                             "published, with the token in $ZENODO_TOKEN or the keyring)")
    parser.add_argument("--zenodo-draft", action="store_true",
                        help="upload it to Zenodo as a draft, not published")
    parser.add_argument("--zenodo", action="store_true",
                        help="(the upload to Zenodo is made always now, unless --no-zenodo: kept "
                             "for older scripts)")
    parser.add_argument("--keep-in-dist", action="store_true",
                        help="only copy the source package, the ZIP and the .xpi of build/release/ to dist/, in "
                             "place of older ones (the release does it at the end)")
    parser.add_argument("-n", "--dry-run", action="store_true", help="only show the commands")
    parser.add_argument("-y", "--yes", action="store_true", help="don't ask before running them")
    args = parser.parse_args(argv)
    if args.notes_file:
        args.notes_file = str(Path(args.notes_file).resolve())
    if args.keep_in_dist:
        sys.exit(keep_in_dist())
    Release(args)()


def keep_in_dist(root: Path = ROOT) -> int:
    """Copies the source package, the ZIP and (if made) the signed Firefox extension of build/release/ to dist/,
    deleting their older versions there. Copias, no movimientos: la publicación los borra de build/release/ después,
    con todo lo demás."""
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    for made, pattern in KEPT + KEPT_IF_MADE:
        source = root / made
        if not source.is_file():
            if (made, pattern) in KEPT_IF_MADE:  # (una versión sin la extensión: --no-firefox)
                continue
            print(f"release.py: there is no {made}", file=sys.stderr)
            return 1
        for old in dist.glob(pattern):
            if old.name != source.name:
                old.unlink()
        shutil.copy2(source, dist / source.name)
        print(f"Kept {source.name} in dist/")
    return 0


if __name__ == "__main__":
    main()
