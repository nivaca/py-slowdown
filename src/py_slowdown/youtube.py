"""El audio de un video de YouTube (o de YouTube Music), descargado con el programa yt-dlp.

video_id reconoce el enlace (watch?v=, youtu.be/, shorts/, music.youtube.com…) y se queda solo con el video,
aunque el enlace sea de una lista. download corre yt-dlp, que guarda el audio tal como YouTube lo manda (Opus o
AAC, sin convertirlo), con el título y la identidad del video en el nombre: «Título [ID].webm». Si ese archivo ya
está en la carpeta, downloaded lo encuentra y no se descarga otra vez.

yt-dlp no es una dependencia de py-slowdown sino un programa aparte, que el usuario instala y pone al día (YouTube
cambia a menudo, y un yt-dlp viejo deja de servir); command lo busca.

Con una cuenta (YouTube Premium, por ejemplo), yt-dlp toma las cookies de un navegador donde se haya entrado a
YouTube (browsers dice cuáles hay): así llegan el audio de 256 kbps o más y los videos que piden la cuenta. Con la
cuenta, YouTube exige resolver un acertijo en JavaScript, y yt-dlp solo busca Deno por su cuenta; js_runtime le
da Node.js (o Bun, o QuickJS) si es lo que hay.
"""

from __future__ import annotations

import functools
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Los sitios de YouTube cuyos enlaces se reconocen
HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")
# Una identidad de video: once letras, cifras, «-» o «_»
ID = re.compile(r"[A-Za-z0-9_-]{11}")
# Lo que yt-dlp deja a medio descargar, o de paso; nunca se abre
PARTIAL = (".part", ".ytdl", ".temp", ".slx")
# Las líneas que yt-dlp escribe para nosotros (--print y --progress-template) empiezan así
MARK = "@@"
# Los navegadores cuya cuenta de YouTube se puede usar (sus cookies): su nombre para yt-dlp y el que se muestra.
# Solo estos dos, aunque yt-dlp sepa leer otros.
BROWSERS = (("firefox", "Firefox"), ("chrome", "Google Chrome"))
# El archivo donde cada uno guarda sus cookies, en la carpeta de un perfil
COOKIE_FILES = {"firefox": "cookies.sqlite", "chrome": "Cookies"}
# Donde suelen estar sus perfiles (relativas a la carpeta personal): desde allí se empieza a buscar
USUAL_FOLDERS = {
    "firefox": (".config/mozilla/firefox", ".mozilla/firefox", "snap/firefox/common/.mozilla/firefox",
                "Library/Application Support/Firefox/Profiles", "AppData/Roaming/Mozilla/Firefox/Profiles"),
    "chrome": (".config/google-chrome", "Library/Application Support/Google/Chrome",
               "AppData/Local/Google/Chrome/User Data"),
}
# La primera versión de yt-dlp con --js-runtimes
JS_RUNTIMES_SINCE = "2025.11.12"


class YouTubeError(Exception):
    """yt-dlp could not download the audio (its message says why). COOKIES: the browser's cookies could not be
    read; SOLVER: YouTube's JavaScript challenge was not solved (no runtime, or no solver)."""

    def __init__(self, message: str, cookies: bool = False, solver: bool = False):
        super().__init__(message)
        self.cookies, self.solver = cookies, solver


class Cancelled(Exception):
    """The download was stopped."""


def video_id(text: str) -> str | None:
    """The id of the YouTube video that TEXT links to, or None if it is not such a link. A link to a list
    (…&list=…) gives the video it shows, never the list."""
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return None
    if "://" not in text:
        text = "https://" + text  # (www.youtube.com/watch?v=… pegado sin el esquema)
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in HOSTS):
        return None
    path = [p for p in parts.path.split("/") if p]
    if host.endswith("youtu.be"):
        found = path[0] if path else None
    elif path[:1] == ["watch"]:
        found = (parse_qs(parts.query).get("v") or [None])[0]
    elif len(path) >= 2 and path[0] in ("shorts", "embed", "live", "v"):
        found = path[1]
    else:
        found = None
    return found if found and ID.fullmatch(found) else None


def watch_url(id_: str) -> str:
    """The plain address of the video ID (no list, no time)."""
    return f"https://www.youtube.com/watch?v={id_}"


def command() -> list[str] | None:
    """How to run yt-dlp here, or None if it is not installed."""
    found = shutil.which("yt-dlp")
    if found:
        return [found]
    # Lanzado desde el menú del escritorio, el PATH puede no tener ~/.local/bin (donde lo deja pip --user).
    local = Path.home() / ".local" / "bin" / "yt-dlp"
    if local.is_file() and os.access(local, os.X_OK):
        return [str(local)]
    return None


def browsers() -> list[tuple[str, str]]:
    """(yt-dlp's name, name shown) of the browsers whose account can be used: Firefox and Google Chrome, always
    (if one is not installed, yt-dlp says so when it is chosen)."""
    return list(BROWSERS)


def usual_folder(browser: str) -> Path:
    """The folder where BROWSER usually keeps its profiles, if it is here; else the home folder."""
    home = Path.home()
    for folder in USUAL_FOLDERS.get(browser, ()):
        if (home / folder).is_dir():
            return home / folder
    return home


def has_cookies(browser: str, folder: Path, depth: int = 3) -> bool:
    """Whether FOLDER holds the cookies of BROWSER: in it, or in a profile under it (DEPTH levels at most)."""
    name = COOKIE_FILES.get(browser)
    if not name or not folder.is_dir():
        return False
    level = [folder]
    for _ in range(depth + 1):
        if any((f / name).is_file() for f in level):
            return True
        level = [d for f in level for d in _folders(f)]
    return False


def _folders(folder: Path) -> list[Path]:
    # Las subcarpetas de FOLDER (las que no se pueden leer, ninguna)
    try:
        return [d for d in folder.iterdir() if d.is_dir() and not d.is_symlink()]
    except OSError:
        return []


def cookie_source(browser: str, folder: str | Path | None = None) -> str:
    """What --cookies-from-browser gets: BROWSER, or BROWSER:FOLDER when its cookies are in a folder chosen (a
    profile, or the folder of its profiles, where yt-dlp takes the newest)."""
    return f"{browser}:{folder}" if folder else browser


@functools.cache
def version(run: tuple[str, ...]) -> str:
    """The version of yt-dlp run by RUN (as 2026.12.06), or '' if it does not say."""
    try:
        done = subprocess.run([*run, "--version"], capture_output=True, text=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def js_runtime(run: list[str]) -> list[str]:
    """yt-dlp's option for a JavaScript runtime installed here (Deno, Node.js, Bun or QuickJS, in its order), if
    this yt-dlp has it; else nothing."""
    # (un yt-dlp anterior no conoce la opción y no correría con ella)
    if not version(tuple(run)) >= JS_RUNTIMES_SINCE:
        return []
    home = Path.home()
    for name, program, also in (("deno", "deno", home / ".deno" / "bin" / "deno"), ("node", "node", None),
                                ("bun", "bun", home / ".bun" / "bin" / "bun"), ("quickjs", "qjs", None)):
        # Fuera del PATH (el del menú del escritorio, sobre todo), en la carpeta donde se instala solo
        found = shutil.which(program) or (str(also) if also and also.is_file() else None)
        if found:
            return ["--js-runtimes", f"{name}:{found}"]
    return []


def downloaded(folder: Path, id_: str) -> Path | None:
    """The audio of video ID already downloaded in FOLDER, if any."""
    if not folder.is_dir():
        return None
    tail = f"[{id_}]"
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.stem.endswith(tail) and path.suffix.lower() not in PARTIAL:
            return path
    return None


def arguments(id_: str, folder: Path, browser: str | None = None, runtime: list[str] | None = None) -> list[str]:
    """yt-dlp's arguments to save the audio of video ID in FOLDER (with the cookies of BROWSER, and the
    JavaScript RUNTIME option), and to tell us, one line each, its title, its audio, how much it has downloaded
    and where the file ended up."""
    account = ["--cookies-from-browser", browser] if browser else []
    return [*account, *(runtime or []),
        "--no-playlist", "--no-mtime", "--newline", "--no-colors", "--ignore-config", "--no-simulate",
        # (el mejor audio, tal cual; si no lo hay aparte, el video entero, que también se lee)
        "-f", "bestaudio/best",
        "-P", str(folder),
        # (el título cortado a 150 bytes, que algunos sistemas de archivos no admiten nombres largos)
        "-o", "%(title).150B [%(id)s].%(ext)s",
        "--progress",
        "--progress-template", f"download:{MARK}P %(progress.downloaded_bytes)s %(progress.total_bytes)s "
                               "%(progress.total_bytes_estimate)s",
        "--print", f"before_dl:{MARK}T %(title)s",
        "--print", f"before_dl:{MARK}A %(acodec)s %(abr)s",
        "--print", f"after_move:{MARK}F %(filepath)s",
        "--", watch_url(id_),
    ]


def share(line: str) -> float | None:
    """The share downloaded (0 to 1) that a progress line of ours says, or None."""
    words = line.split()
    if len(words) < 2:
        return None
    try:
        done = float(words[0])
    except ValueError:
        return None
    # (el total, si yt-dlp lo sabe; si no, lo que calcula)
    for total in words[1:3]:
        try:
            if float(total) > 0:
                return min(1.0, done / float(total))
        except ValueError:
            continue
    return None


def audio_of(line: str) -> str:
    """The audio that a line of ours says (codec and kbit/s), in words: 'Opus, 301 kbps'."""
    words = line.split()
    codec = words[0] if words else "none"
    # (mp4a.40.2 es AAC)
    name = {"opus": "Opus", "vorbis": "Vorbis"}.get(codec, "AAC" if codec.startswith("mp4a") else codec)
    try:
        rate = round(float(words[1]))
    except (IndexError, ValueError):
        return name if codec != "none" else ""
    return f"{name}, {rate} kbps"


def download(id_: str, folder: Path, progress: Callable[[float], None] | None = None,
             titled: Callable[[str], None] | None = None,
             cancelled: Callable[[], bool] | None = None, browser: str | None = None,
             heard: Callable[[str], None] | None = None) -> Path:
    """Download the audio of video ID into FOLDER with yt-dlp and return its path, with the cookies of BROWSER if
    given (for an account). PROGRESS gets the share done now and then, TITLED the video's title, HEARD its audio
    ('Opus, 301 kbps'); when CANCELLED() turns true, yt-dlp is stopped, what it left is removed and Cancelled is
    raised. YouTubeError if yt-dlp is missing or fails."""
    run = command()
    if run is None:
        raise YouTubeError("yt-dlp is not installed")
    folder.mkdir(parents=True, exist_ok=True)
    # Sin ventana de consola en Windows; en los demás, nada
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    process = subprocess.Popen(run + arguments(id_, folder, browser, js_runtime(run)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=env,
                               creationflags=flags)
    path = None
    errors: list[str] = []
    warnings: list[str] = []
    # Un hilo vigila CANCELLED: la lectura de abajo espera líneas, y yt-dlp puede tardar en dar la siguiente.
    stop = _watch(process, cancelled) if cancelled else None
    try:
        assert process.stdout is not None
        for line in process.stdout:
            line = line.rstrip("\r\n")
            if line.startswith(MARK + "P "):
                done = share(line[len(MARK) + 2:])
                if done is not None and progress:
                    progress(done)
            elif line.startswith(MARK + "T ") and titled:
                titled(line[len(MARK) + 2:])
            elif line.startswith(MARK + "A ") and heard:
                said = audio_of(line[len(MARK) + 2:])
                if said:
                    heard(said)
            elif line.startswith(MARK + "F "):
                path = Path(line[len(MARK) + 2:])
            elif line.startswith("ERROR:"):
                errors.append(line.removeprefix("ERROR:").strip())
            elif line.startswith("WARNING:"):
                warnings.append(line)
        status = process.wait()
    finally:
        if stop is not None:
            stop.set()
        if process.poll() is None:
            process.kill()
            process.wait()
    if cancelled and cancelled():
        _remove_partial(folder, id_)
        raise Cancelled
    if status != 0 or path is None or not path.is_file():
        _remove_partial(folder, id_)
        message = errors[-1] if errors else f"yt-dlp ended with status {status}"
        said = " ".join(errors + warnings).lower()
        # Lo que suele fallar con una cuenta: las cookies del navegador (la base de datos que no se encuentra,
        # el llavero que no las descifra), o el acertijo de JavaScript sin resolver (y entonces solo hay imágenes).
        raise YouTubeError(message, cookies=bool(browser) and "cookie" in said,
                           solver="challenge" in said or "only images" in said)
    return path


def _watch(process: subprocess.Popen, cancelled: Callable[[], bool]):
    """A thread that ends PROCESS as soon as CANCELLED() is true; the event it returns stops the watching."""
    import threading

    done = threading.Event()

    def watch():
        while not done.wait(0.1):
            if cancelled():
                process.terminate()
                return

    threading.Thread(target=watch, name="yt-dlp", daemon=True).start()
    return done


def _remove_partial(folder: Path, id_: str) -> None:
    # Lo que yt-dlp deja de una descarga que no terminó: «Título [ID].webm.part», «….ytdl» y semejantes.
    tail = f"[{id_}]"
    for path in folder.glob("*"):
        if tail in path.name and (path.suffix.lower() in PARTIAL[:3] or ".part" in path.suffixes):
            path.unlink(missing_ok=True)
