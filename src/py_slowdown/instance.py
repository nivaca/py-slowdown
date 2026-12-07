"""La ventana que ya corre recibe los enlaces de YouTube de otro arranque: py-slowdown ENLACE (lo que hace el puente
con Firefox, bridge.py) se lo da por un socket local, si hay una, y termina; si no, abre su propia ventana. Los
archivos no pasan por aquí: cada uno abre su ventana, como siempre. Es el esquema de py-pdftools (gui/instance.py)."""

from __future__ import annotations

import getpass
import json
import os
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

TIMEOUT_MS = 1500  # (to reach the window running: if it doesn't answer by then, another one is started)
MAX_PATH = 100  # (a Unix socket's path can't be longer than about 108 bytes)


def server_name() -> str:
    """The local socket of the window running: PY_SLOWDOWN_SOCKET if set (the tests' own); in the user's runtime
    folder where there is one (only the user can reach it); else a name of the user's."""
    if os.environ.get("PY_SLOWDOWN_SOCKET"):
        return os.environ["PY_SLOWDOWN_SOCKET"]
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and Path(runtime).is_dir() and len(str(Path(runtime) / "py-slowdown.socket")) <= MAX_PATH:
        return str(Path(runtime) / "py-slowdown.socket")
    try:
        user = getpass.getuser()
    except (OSError, KeyError):
        user = "user"
    return f"py-slowdown-{user}"


def _ask(message: dict) -> bool:
    # Un mensaje (una línea de JSON) a la ventana que corre; si respondió "ok"
    socket = QLocalSocket()
    socket.connectToServer(server_name())
    if not socket.waitForConnected(TIMEOUT_MS):
        return False
    socket.write(json.dumps(message).encode() + b"\n")
    if not socket.waitForBytesWritten(TIMEOUT_MS):
        return False
    # (the answer says it was read: else a window that is closing could lose the link)
    ok = socket.waitForReadyRead(TIMEOUT_MS) and socket.readAll().data().strip() == b"ok"
    socket.disconnectFromServer()
    return ok


def send(video: str) -> bool:
    """Give the YouTube video VIDEO (its id) to the window running, if there is one. Whether it took it."""
    return _ask({"youtube": video})


class Server(QObject):
    """The window's side: OPEN(video) for each video another start sends."""

    def __init__(self, open_video, parent=None):
        super().__init__(parent)
        self.open_video = open_video
        self.server: QLocalServer | None = None

    def start(self) -> bool:
        """Listen, unless another window does already (the first one keeps it). Whether this one listens."""
        if _ask({"ping": True}):
            return False
        # (a socket left by a window that stopped is removed first)
        QLocalServer.removeServer(server_name())
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        server.newConnection.connect(self._connection)
        if not server.listen(server_name()):
            return False
        self.server = server
        return True

    def stop(self) -> None:
        if self.server is not None:
            self.server.close()
            self.server = None

    def _connection(self):
        while self.server is not None and self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            # The other start writes its line as soon as it is connected: waited for here, a moment at most
            while not socket.canReadLine() and socket.waitForReadyRead(TIMEOUT_MS):
                pass
            self._read(socket)

    def _read(self, socket: QLocalSocket):
        if not socket.canReadLine():
            return
        try:
            message = json.loads(socket.readLine().data().decode())
        except ValueError:
            message = {}
        video = message.get("youtube") if isinstance(message, dict) else None
        socket.write(b"ok\n")
        # (escrito antes de colgar: si no, la respuesta se puede perder, y el otro arranque abre otra ventana)
        socket.waitForBytesWritten(TIMEOUT_MS)
        socket.disconnectFromServer()
        # Solo un video que parece serlo (once caracteres): lo demás, nada
        if isinstance(video, str):
            from . import youtube

            if youtube.video_id(youtube.watch_url(video)) == video:
                self.open_video(video)
