"""La ventana principal de py-slowdown.

Arriba, la forma de onda; debajo, los mandos de la reproducción (al principio,
atrás, tocar o pausar, detener, adelante, al final), el tiempo y el volumen;
luego la velocidad y la altura (en semitonos y cents); a la derecha, el panel de los
marcadores y los bucles. Los menús repiten todo eso con sus atajos de teclado,
que se pueden cambiar.

La ventana tiene un solo archivo abierto a la vez. Al cerrarlo (o al abrir
otro, o al salir) guarda el punto donde iba, y al volver a abrirlo sigue de allí.
"""

from __future__ import annotations

import json
import math
import threading
from pathlib import Path

import numpy as np

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QAction, QActionGroup, QColor, QFont, QIcon, QKeySequence, QPainter, QPainterPath,
                           QPalette, QPen)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDial,
    QDialog,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStyle,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__, interface, rubberband
from .audio import EXTENSIONS, Audio, AudioError, thumbnail
from .bookmarks import Bookmark, Loop, Store, export_text
from . import equalizer, export, glyphs, notes, pitch, shortcuts, sidecar, transcribe, youtube, youtubedialog
from .countin import MAX_OFFSET, CountIn, CountInDialog, TapTempo, grid_offset, number, recording_tempo
from .exportdialog import ExportDialog, run_export, suggested_name
from .engine import MAX_BEATS, MAX_BPM, MAX_PITCH, MAX_SPEED, MIN_BPM, MIN_LOOP, MIN_SPEED, Output, Player, max_earlier
from .hearing import CHANNELS, FILTERS
from .interface import tr
from .panel import BookmarkPanel, LoopPanel
from .timefmt import clock
from .waveform import WaveformView

APP = "py-slowdown"
PLAY_ICON, PLAY_BIG = 29, 38  # píxeles de los íconos de la reproducción (24 y 32, por 1,2), y del de tocar
SPEED_STEP = 0.05
KNOB_GAP = 4  # píxeles entre las perillas de la altura y su botón 0
SEMITONE_TICK, CENT_TICK = 3, 5  # una marca cada tantos semitonos, o cents, alrededor de su perilla
MAX_CENTS = 50  # cents, centésimas de semitono, arriba o abajo: más allá, el semitono siguiente
SPEED_PRESETS = (50, 60, 70, 75, 80, 90, 100, 110, 125, 150)
COUNT_CHOICES = (1, 2, 3, 4, 5, 6, 7, 8, 12, 16)  # golpes de la cuenta previa, en su menú (el diálogo, de 1 a 16)
NORMAL_VOLUME = 100  # por ciento: el sonido de la grabación, lo más que da la perilla
# El tamaño de los mandos (Configuración): cuánto más grandes las perillas, los íconos y los textos de los botones
CONTROL_SIZES = {"normal": 1.0, "large": 1.15, "larger": 1.3}
BOOSTS = (1.2, 1.5, 1.8, 2.0, 2.5, 3.0)  # por cuánto puede multiplicar el sonido el refuerzo (Configuración)
BOOST = 1.8  # el de siempre; la perilla no cambia de número
OLD_MAX_VOLUME = 150  # por ciento: lo más que guardaban las versiones 1.3 (sin refuerzo, la perilla llegaba allí)
SPEED_TICKS = (25, 50, 75, 100, 150, 200, 250, 300)  # por ciento, alrededor de la perilla de la velocidad
VOLUME_TICKS = (0, 25, 50, 75, 100)
WARNING = QColor(200, 30, 30)  # lo que pasa de lo normal (el volumen por encima de 100 %)


def parse_speeds(text: str) -> list[int] | None:
    """The speeds, in percent, of TEXT ("50, 75%, 100"), in order and each once; None if one is not a whole
    number from MIN_SPEED to MAX_SPEED (25 to 300)."""
    speeds = set()
    for part in text.replace(";", ",").replace(" ", ",").split(","):
        part = part.strip().rstrip("%").strip()
        if not part:
            continue
        if not part.isdigit():
            return None
        value = int(part)
        if not round(MIN_SPEED * 100) <= value <= round(MAX_SPEED * 100):
            return None
        speeds.add(value)
    return sorted(speeds) or None
SKIPS = (1, 2, 5, 10, 15, 30, 60)
RECENT = 10


def split_pitch(pitch: float, cents_now: int = 0) -> tuple[int, int]:
    """PITCH (semitones, with decimals) as whole semitones and cents (-50 to 50): with CENTS_NOW, if those cents
    still fit (a semitone up keeps the cents of a tuning); else with the nearest semitone."""
    whole = pitch - cents_now / 100
    if abs(whole - round(whole)) < 0.005 and abs(round(whole)) <= MAX_PITCH:
        return int(round(whole)), cents_now
    semitones = math.floor(pitch + 0.5)
    return semitones, int(round((pitch - semitones) * 100))


def hearing_names() -> tuple[dict[str, str], dict[str, str]]:
    """The names of the ways of hearing, in the menu: ({channels: name}, {filter: name})."""
    return ({"both": tr("&Both channels"), "left": tr("&Left channel only"), "right": tr("&Right channel only"),
             "mono": tr("&Mono (both channels in one)"),
             "no_centre": tr("Without the &centre (what is in the middle of the mix)")},
            {"none": tr("&No filter"), "bass": tr("Bass &only (below 250 Hz)"),
             "no_bass": tr("Without the b&ass (above 250 Hz)")})


def quality_names() -> dict[str, str]:
    """The choices of Settings > Playback quality."""
    return {"high": tr("&Highest (R3 engine)"),
            "light": tr("&Lighter (R3, half the processor, a little less detail in the low notes)"),
            "r2": tr("&Older engine (R2, crisp attacks, for drums and percussion)")}


def hearing_short(channels: str, filter_: str) -> str:
    """A few words for the button Hear: what is heard, if not everything."""
    words = {"left": tr("left"), "right": tr("right"), "mono": tr("mono"), "no_centre": tr("no centre"),
             "bass": tr("bass only"), "no_bass": tr("no bass")}
    parts = [words[x] for x in (channels, filter_) if x in words]
    return tr("Hear: {what}", what=", ".join(parts)) if parts else tr("Hear")
ICON = Path(__file__).resolve().parent / "icons" / "py-slowdown.svg"


def shortcut_rows() -> list[tuple[str, str]]:
    """(what, keys) of each keyboard shortcut: for Help > Keyboard shortcuts and the manual page."""
    return [
        (tr("Play, or pause and go back to where it started"), tr("Space")),
        (tr("Continue from the last pause"), tr("Shift+Space")),
        (tr("Stop and go back to the start"), "S"),
        (tr("Go to the start / to the end"), tr("Home / End")),
        (tr("Back / forward (skip length)"), "← / →"),
        (tr("Back / forward one second"), tr("Shift+← / Shift+→")),
        (tr("Slower / faster"), "↓ / ↑   − / +"),
        (tr("Normal speed"), "N"),
        (tr("A semitone higher / lower"), tr("Ctrl+↑ / Ctrl+↓")),
        (tr("Original pitch"), tr("Shift+N")),
        (tr("Reset the sound"), tr("Ctrl+Shift+N")),
        (tr("Add a bookmark"), "B"),
        (tr("Previous / next bookmark"), tr("Ctrl+← / Ctrl+→   PgUp / PgDn")),
        (tr("Zoom in / out / whole file"), "Ctrl++ / Ctrl+− / Ctrl+0"),
        (tr("Zoom to the selection"), "Z"),
        (tr("Zoom around the pointer"), tr("Ctrl+wheel")),
        (tr("Repeat the selection"), "L"),
        (tr("Select with the mouse"), tr("Drag")),
        (tr("Start / end of the selection at the position"), "I / O"),
        (tr("Clear the selection"), tr("Esc")),
        (tr("Select the whole file"), "Ctrl+A"),
        (tr("Save the selection as a loop"), tr("Shift+L")),
        (tr("Count in before playing"), "C"),
        (tr("Tap the tempo (with the beat)"), "T"),
        (tr("The first beat is here (count-in)"), tr("Shift+C")),
        (tr("Find the note of the selection"), "K"),
        (tr("Track the pitch of the selection"), "P"),
        (tr("Reference tone on / off"), "R"),
        (tr("Reference tone a semitone lower / higher"), "[ / ]"),
        (tr("Open a file"), "Ctrl+O"),
        (tr("Open from YouTube"), "Ctrl+Shift+O"),
        (tr("Open the YouTube link copied"), "Ctrl+V"),
        (tr("Close the file (the program stays open)"), "Ctrl+W"),
        (tr("Quit"), "Alt+F4   Ctrl+Q"),
        (tr("Save the .slx"), "Ctrl+S"),
        (tr("Export the audio"), "Ctrl+E"),
        (tr("Change the shortcuts"), tr("Settings > Keyboard shortcuts")),
    ]


class Knob(QDial):
    """A knob drawn as on an amplifier: a short pointer at the edge of its face, its value written in the middle
    (FORMAT gives the text), ticks around it (at TICKS, the one at TOP longer). TOP is the value straight up: the
    values below it share the left half of the dial and those above it the right half, so a range need not be
    even around it (the speed: 25% to 100% on the left, 100% to 300% on the right). Dragged around (the pointer
    follows the mouse), or STEP for each notch of the mouse wheel (not three, as Qt's); a double click goes back to
    HOME. Values above WARN (if any) are drawn in red."""

    SIZE = 52
    LOWEST, HIGHEST = 240.0, -60.0  # grados de la marca más baja (abajo a la izquierda) y la más alta

    def __init__(self, format_, ticks=(), top: int | None = None, home: int = 0, step: int = 1,
                 warn: int | None = None, parent=None):
        super().__init__(parent)
        self.format = format_
        self.ticks = tuple(ticks)
        self.top = top
        self.home = home
        self.step = step
        self.warn = warn
        self.detents: tuple[int, ...] = ()  # valores donde la perilla, arrastrada, se detiene (las velocidades)
        self.choices = ()  # los valores de su menú del clic derecho (o una función que los da)
        self.setWrapping(False)
        self.setFixedSize(self.SIZE, self.SIZE)
        # Se llega con Tab (un clic no le quita el foco a la forma de onda); el puntero, una mano: se arrastra.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def text(self) -> str:
        """The value as it is written in the knob."""
        return self.format(self.value())

    def _top(self) -> float:
        # (sin TOP, el valor del medio: la escala pareja de siempre)
        return self.top if self.top is not None else (self.minimum() + self.maximum()) / 2

    def degrees(self, value: float) -> float:
        """The angle of VALUE, in degrees counterclockwise from the right: LOWEST at the minimum, 90 (straight
        up) at TOP, HIGHEST at the maximum."""
        low, high, top = self.minimum(), self.maximum(), self._top()
        if value <= top:
            share = (value - low) / (top - low) if top > low else 1.0
            return self.LOWEST - share * (self.LOWEST - 90.0)
        share = (value - top) / (high - top) if high > top else 0.0
        return 90.0 - share * (90.0 - self.HIGHEST)

    def angle(self, value: int) -> float:
        """The angle of VALUE in radians (see degrees)."""
        return math.radians(self.degrees(value))

    def value_at(self, x: float, y: float) -> int:
        """The value whose pointer is towards the point (X, Y) of the knob; below the knob, the nearest end."""
        degrees = math.degrees(math.atan2(self.height() / 2 - y, x - self.width() / 2))
        if degrees < -90.0:
            degrees += 360.0  # (abajo a la izquierda: de 180 a 270)
        degrees = min(self.LOWEST, max(self.HIGHEST, degrees))
        low, high, top = self.minimum(), self.maximum(), self._top()
        if degrees >= 90.0:
            value = low + (self.LOWEST - degrees) / (self.LOWEST - 90.0) * (top - low)
        else:
            value = top + (90.0 - degrees) / (90.0 - self.HIGHEST) * (high - top)
        return int(round(value))

    DETENT = 4.0  # grados: a esa distancia de un valor de DETENTS, la perilla arrastrada se queda en él

    def dragged_to(self, x: float, y: float) -> int:
        """The value of dragging to (X, Y): the one there, or a detent within DETENT degrees of it."""
        value = self.value_at(x, y)
        here = self.degrees(value)
        near = [d for d in self.detents if abs(self.degrees(d) - here) <= self.DETENT]
        return min(near, key=lambda d: abs(self.degrees(d) - here)) if near else value

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setValue(self.dragged_to(event.position().x(), event.position().y()))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.setValue(self.dragged_to(event.position().x(), event.position().y()))
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def wheelEvent(self, event) -> None:
        # (un panel táctil manda trozos de muesca: se juntan hasta una entera, 120)
        self._turned = getattr(self, "_turned", 0) + event.angleDelta().y()
        notches = int(self._turned / 120)
        if notches:
            self._turned -= notches * 120
            self.setValue(self.value() + notches * self.step)
        event.accept()

    KEYS = {Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_PageUp,
            Qt.Key.Key_PageDown, Qt.Key.Key_Home}

    def event(self, event) -> bool:
        # Con el foco, las flechas (sin otras teclas) son de la perilla, no de los atajos de la ventana.
        if (event.type() == QEvent.Type.ShortcutOverride and event.key() in self.KEYS
                and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier):
            event.accept()
            return True
        if event.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverLeave):
            self.update()
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Right):
            self.setValue(self.value() + self.step)
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Left):
            self.setValue(self.value() - self.step)
        elif key == Qt.Key.Key_PageUp:
            self.setValue(self.value() + self.pageStep())
        elif key == Qt.Key.Key_PageDown:
            self.setValue(self.value() - self.pageStep())
        elif key == Qt.Key.Key_Home:
            self.setValue(self.home)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def focusInEvent(self, event) -> None:
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self.update()
        super().focusOutEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        self.setValue(self.home)
        event.accept()

    def menu_values(self) -> list[int]:
        """The values of the knob's menu (its usual ones), within its range."""
        values = self.choices() if callable(self.choices) else self.choices
        return [v for v in values if self.minimum() <= v <= self.maximum()]

    def contextMenuEvent(self, event) -> None:
        # Un clic derecho: volver a lo de siempre, o uno de los valores de costumbre (el de ahora, marcado).
        self.knob_menu().exec(event.globalPos())

    def knob_menu(self) -> QMenu:
        """The menu of a right click: back to HOME, then the usual values, the one now ticked."""
        menu = QMenu(self)
        menu.addAction(tr("Back to {value}", value=self.format(self.home)), lambda: self.setValue(self.home))
        menu.addSeparator()
        for value in self.menu_values():
            action = menu.addAction(self.format(value), lambda v=value: self.setValue(v))
            action.setCheckable(True)
            action.setChecked(value == self.value())
        return menu

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        group = QPalette.ColorGroup.Active if self.isEnabled() else QPalette.ColorGroup.Disabled
        palette = self.palette()
        center = QPointF(self.width() / 2, self.height() / 2)
        outer = min(self.width(), self.height()) / 2 - 1
        face = outer - 6

        def point(angle: float, radius: float) -> QPointF:
            return QPointF(center.x() + radius * math.cos(angle), center.y() - radius * math.sin(angle))

        # Las marcas alrededor, más larga la de arriba: del color del texto, algo transparente (el “Mid” del tema
        # es, en muchos temas oscuros, casi el del fondo, y no se veían).
        ink = QColor(palette.color(group, QPalette.ColorRole.WindowText))
        ink.setAlpha(150)
        painter.setPen(QPen(ink, 1))
        top = self._top()
        for value in self.ticks:
            if self.minimum() <= value <= self.maximum():
                inner = face + (1 if value == top else 3)
                painter.drawLine(point(self.angle(value), inner), point(self.angle(value), outer))
        # La cara de la perilla.
        rim = QColor(ink)
        rim.setAlpha(90)
        lit = self.isEnabled() and (self.underMouse() or self.hasFocus())
        # (con el puntero encima, o con el foco, el borde se enciende del color de la selección)
        painter.setPen(QPen(palette.color(group, QPalette.ColorRole.Highlight), 2) if lit else QPen(rim, 1))
        painter.setBrush(palette.color(group, QPalette.ColorRole.Button))
        painter.drawEllipse(center, face, face)
        # El indicador: una raya corta en el borde de la cara, lejos del texto del centro; en rojo, más allá de WARN.
        loud = self.warn is not None and self.value() > self.warn and self.isEnabled()
        pointer = WARNING if loud else palette.color(group, QPalette.ColorRole.Highlight)
        angle = self.angle(self.value())
        painter.setPen(QPen(pointer, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(point(angle, face * 0.84), point(angle, face - 1))
        # El valor, en el centro.
        font = painter.font()
        # (la letra crece con la perilla, si los mandos se agrandaron)
        font.setPixelSize(max(10, round(10 * min(self.width(), self.height()) / self.SIZE)))
        font.setBold(loud)
        painter.setFont(font)
        painter.setPen(WARNING if loud else palette.color(group, QPalette.ColorRole.ButtonText))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())
        painter.end()


def signed(unit: str):
    """The text of a knob around 0: +2 st, −15 ¢, 0 st."""
    def text(value: int) -> str:
        sign = "+" if value > 0 else ("−" if value < 0 else "")
        return f"{sign}{abs(value)}{unit}"
    return text


class PitchDial(Knob):
    """A knob for the pitch, from -N to +N, 0 at the top, a tick every TICK steps; a double click takes it back
    to 0."""

    def __init__(self, unit: str, tick: int = 1, parent=None):
        super().__init__(signed(unit), top=0, home=0, step=1, parent=parent)
        self.unit = unit
        self.tick = tick

    def setRange(self, low: int, high: int) -> None:
        super().setRange(low, high)
        self.ticks = tuple(v for v in range(low, high + 1) if v % self.tick == 0 or v in (low, high))
        # Los valores de su menú: los intervalos de costumbre en semitonos, unos pasos en cents o en dB.
        if high <= 12 and self.unit.strip() == "st":
            steps = (1, 2, 3, 5, 7, 12)
        elif high >= 50:
            steps = (5, 10, 25, 50)
        else:
            steps = (3, 6, 9, 12)
        self.choices = tuple(sorted({0, *steps, *(-s for s in steps)}))


class SoundPanel(QWidget):
    """The panel Sound, at the side of the window: how the recording is heard (its channels and a filter, as the
    menu Hear) and the equalizer."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        channel_names, filter_names = hearing_names()
        self.channels = QComboBox(self)
        for key in CHANNELS:
            self.channels.addItem(channel_names[key].replace("&", ""), key)
        self.filter = QComboBox(self)
        for key in FILTERS:
            self.filter.addItem(filter_names[key].replace("&", ""), key)
        self.channels.currentIndexChanged.connect(self._chosen)
        self.filter.currentIndexChanged.connect(self._chosen)
        form = QFormLayout()
        form.addRow(tr("Channels:"), self.channels)
        form.addRow(tr("Filter:"), self.filter)
        heading = QLabel(tr("Equalizer"), self)
        font = heading.font()
        font.setBold(True)
        heading.setFont(font)
        self.eq = EqualizerPanel(window, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(form)
        layout.addSpacing(8)
        layout.addWidget(heading)
        layout.addWidget(self.eq)
        layout.addStretch()

    def show_hearing(self, channels: str, filter_: str, stereo: bool = True) -> None:
        """Put the lists where CHANNELS and FILTER say (without changing the sound again); a mono file has no
        channels to choose."""
        for box, key in ((self.channels, channels), (self.filter, filter_)):
            box.blockSignals(True)
            box.setCurrentIndex(max(0, box.findData(key)))
            box.blockSignals(False)
        self.channels.setEnabled(stereo)

    def _chosen(self, _index=None) -> None:
        self.window.set_hearing(self.channels.currentData(), self.filter.currentData())


class NotesPanel(QWidget):
    """The panel Notes, at the side of the window: the note found in the selection (Notes > Find the note), and
    the reference tone, with knobs for its note, its cents and its volume, and lists for a chord on it, its sound
    and the tuning. It shows and changes what the window keeps (Window.tone, Window.found)."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        bold = QLabel(self).font()
        bold.setBold(True)
        found_heading = QLabel(tr("Note of the selection"), self)
        found_heading.setFont(bold)
        self.found = QLabel("—", self)
        big = QLabel(self).font()
        big.setPixelSize(26)
        big.setBold(True)
        self.found.setFont(big)
        self.found.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail = QLabel(tr("Select a part and find its note (K)"), self)
        self.detail.setWordWrap(True)
        self.spectrum = Spectrum(self)
        self.spectrum.setToolTip(tr("The spectrum of the selection, with its clearest peaks named; the dashed "
                                    "lines are the harmonics of the note found"))
        self.find_button = QPushButton(tr("Find"), self)
        self.find_button.setToolTip(tr("Find the main note of the selection, or of the two seconds from the "
                                       "position if there is none (K)"))
        self.hear_button = QPushButton(tr("Hear it"), self)
        self.hear_button.setToolTip(tr("The reference tone on that note, as it is heard (with its cents)"))
        for button in (self.find_button, self.hear_button):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.find_button.clicked.connect(window.find_note)
        self.hear_button.clicked.connect(window.tone_to_found)

        tone_heading = QLabel(tr("Reference tone"), self)
        tone_heading.setFont(bold)
        # (encendido, lleno del color de selección del tema, como los botones de la barra de mandos)
        self.on = QToolButton(self)
        self.on.setText(tr("On"))
        self.on.setCheckable(True)
        self.on.setMinimumWidth(80)
        self.setStyleSheet(
            "QToolButton:checked { background-color: palette(highlight); color: palette(highlighted-text);"
            " border: 1px solid palette(highlight); border-radius: 3px; }")
        self.on.setToolTip(tr("Sound the reference tone, with the recording or alone (R)"))
        self.on.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.on.toggled.connect(lambda on: window.set_tone(on=on))
        self.note = Knob(notes.name, range(24, 97, 12), home=notes.ToneSettings().midi, step=1, parent=self)
        self.note.setRange(24, 96)
        self.note.setPageStep(12)
        self.note.choices = tuple(range(24, 97, 12)) + tuple(range(33, 97, 12))
        self.note.choices = tuple(sorted(self.note.choices))
        self.note.setToolTip(tr("The note of the tone: the mouse wheel or the arrows move it a semitone, Page Up "
                                "and Page Down an octave ([ and ] also a semitone)"))
        self.cents = PitchDial(" ¢", 10, self)
        self.cents.setRange(-50, 50)
        self.cents.setPageStep(10)
        self.cents.setToolTip(tr("Cents above or below the note; a double click goes back to 0"))
        self.volume = Knob(lambda value: f"{value}%", range(0, 101, 25), home=50, step=5, parent=self)
        self.volume.setRange(0, 100)
        self.volume.choices = (10, 25, 50, 75, 100)
        self.volume.setToolTip(tr("The volume of the tone (that of the recording is apart)"))
        self.note.valueChanged.connect(lambda v: window.set_tone(midi=v))
        self.cents.valueChanged.connect(lambda v: window.set_tone(cents=v))
        self.volume.valueChanged.connect(lambda v: window.set_tone(volume=v))
        knobs = QHBoxLayout()
        knobs.setSpacing(10)
        for knob, label in ((self.note, tr("Note")), (self.cents, tr("Cents")), (self.volume, tr("Volume"))):
            column = QVBoxLayout()
            column.addWidget(knob, 0, Qt.AlignmentFlag.AlignHCenter)
            name = QLabel(label, self)
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(name)
            knobs.addLayout(column)
        knobs.addStretch()
        self.chord = QComboBox(self)
        for key, text in chord_names().items():
            self.chord.addItem(text, key)
        self.timbre = QComboBox(self)
        for key, text in timbre_names().items():
            self.timbre.addItem(text, key)
        self.tuning = QComboBox(self)
        for hz in notes.TUNINGS:
            self.tuning.addItem(tuning_name(hz), hz)
        self.tuning.setToolTip(tr("The frequency of A4, for the names of the notes found and for the tone"))
        self.chord.currentIndexChanged.connect(lambda _i: window.set_tone(chord=self.chord.currentData()))
        self.timbre.currentIndexChanged.connect(lambda _i: window.set_tone(timbre=self.timbre.currentData()))
        self.tuning.currentIndexChanged.connect(lambda _i: window.set_tuning(self.tuning.currentData()))
        form = QFormLayout()
        form.addRow(tr("Chord:"), self.chord)
        form.addRow(tr("Sound:"), self.timbre)
        form.addRow(tr("Tuning:"), self.tuning)

        buttons = QHBoxLayout()
        buttons.addWidget(self.find_button)
        buttons.addWidget(self.hear_button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(found_heading)
        layout.addWidget(self.found)
        layout.addWidget(self.detail)
        layout.addWidget(self.spectrum)
        layout.addLayout(buttons)
        layout.addSpacing(8)
        tone_row = QHBoxLayout()
        tone_row.addWidget(tone_heading)
        tone_row.addStretch()
        tone_row.addWidget(self.on)
        layout.addLayout(tone_row)
        layout.addLayout(knobs)
        layout.addLayout(form)
        layout.addStretch()

    def show_tone(self, tone: notes.ToneSettings) -> None:
        """Put the knobs and lists where TONE says (without changing it again)."""
        for widget, value in ((self.on, tone.on), (self.note, tone.midi), (self.cents, tone.cents),
                              (self.volume, tone.volume)):
            widget.blockSignals(True)
            widget.setChecked(value) if widget is self.on else widget.setValue(value)
            widget.blockSignals(False)
            widget.update()
        for box, key in ((self.chord, tone.chord), (self.timbre, tone.timbre), (self.tuning, tone.a4)):
            box.blockSignals(True)
            box.setCurrentIndex(max(0, box.findData(key)))
            box.blockSignals(False)

    def show_found(self, found: notes.Found | None, where: str, pitch: float, a4: float) -> None:
        """What was found at WHERE (a time or two), with the PITCH shift of playback (semitones), or that
        nothing was."""
        if found is None:
            self.found.setText("—")
            self.detail.setText(tr("No clear note at {where}", where=where))
            self.spectrum.target = 0.0
            self.spectrum.update()
            return
        self.found.setText(found.text())
        lines = [f"{found.hz:.1f} Hz · {where}"]
        if found.others:
            lines.append(tr("Also: {notes}", notes=", ".join(notes.name(m) for m in found.others)))
        if abs(pitch) >= 0.005:
            midi, cents = notes.nearest(found.hz * 2 ** (pitch / 12), a4)
            heard = f"{notes.name(midi)} {notes.cents_text(cents)}".rstrip()
            lines.append(tr("Heard as {note}, with the pitch moved", note=heard))
        self.detail.setText("\n".join(lines))


class Spectrum(QWidget):
    """The spectrum of the selection in the panel Notes, on a logarithmic axis, with its clearest peaks named and
    the harmonics of the note found marked (as py-tuner's spectrum, which follows that of Strobie, by Davorin
    Šego)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.freqs = np.zeros(0)
        self.levels = np.zeros(0)
        self.peaks: list[tuple[float, str]] = []
        self.target = 0.0  # the note found (Hz): its harmonics are marked
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(120)
        self.setMinimumWidth(200)

    def set_data(self, freqs, levels, peaks: list[tuple[float, str]], target: float) -> None:
        self.freqs, self.levels, self.peaks, self.target = freqs, levels, peaks, target
        self.update()

    def clear(self) -> None:
        self.set_data(np.zeros(0), np.zeros(0), [], 0.0)

    def x_of(self, f: float) -> float:
        lo, hi = math.log(pitch.SPECTRUM_LOW), math.log(pitch.SPECTRUM_HIGH)
        return (math.log(max(f, 1e-9)) - lo) / (hi - lo) * self.width()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        w, h = self.width(), self.height()
        painter.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        text = palette.color(QPalette.ColorRole.Text)
        dim = QColor(text)
        dim.setAlphaF(0.25)
        font = QFont(self.font())
        font.setPixelSize(10)
        painter.setFont(font)
        # las octavas, en los La (55, 110, 220... Hz)
        f = 55.0
        while f < pitch.SPECTRUM_HIGH:
            x = self.x_of(f)
            painter.setPen(QPen(dim, 1))
            painter.drawLine(QPointF(x, 14), QPointF(x, h))
            if x + 2 + painter.fontMetrics().horizontalAdvance(f"{f:g}") < w:
                painter.drawText(QPointF(x + 2, h - 3), f"{f:g}")
            f *= 2
        if not len(self.levels):
            painter.end()
            return

        def y_of(db: float) -> float:
            return 14 + (1 - max(0.0, min(1.0, (db + 70) / 70))) * (h - 30)

        if self.target > 0:
            mark = QColor(palette.color(QPalette.ColorRole.Highlight))
            mark.setAlphaF(0.6)
            painter.setPen(QPen(mark, 1, Qt.PenStyle.DashLine))
            n = 1
            while n * self.target < pitch.SPECTRUM_HIGH and n <= 16:
                x = self.x_of(n * self.target)
                painter.drawLine(QPointF(x, 14), QPointF(x, h - 14))
                n += 1
        path = QPainterPath()
        for i, (f, db) in enumerate(zip(self.freqs, self.levels)):
            point = QPointF(self.x_of(float(f)), y_of(float(db)))
            path.moveTo(point) if i == 0 else path.lineTo(point)
        painter.setPen(QPen(text, 1.3))
        painter.drawPath(path)
        # los picos más claros, con su nota; uno que taparía a otro más fuerte (ya puesto) se queda sin nombre
        metrics = painter.fontMetrics()
        placed: list[tuple[float, float]] = []
        for f, label in self.peaks:
            x = self.x_of(f)
            half = metrics.horizontalAdvance(label) / 2 + 3
            if any(abs(x - other) < half + other_half for other, other_half in placed):
                continue
            placed.append((x, half))
            painter.setPen(text)
            painter.drawText(QRectF(x - half, 0, 2 * half, 14), Qt.AlignmentFlag.AlignCenter, label)
        painter.end()


class PitchJob(QObject):
    """Tracks the pitch of a part (pitch.track) in a thread of its own; progressed(fraction) now and then, and
    finished((job, track)) at the end (track None: stopped). Connected to methods of the window, they arrive in
    its thread."""

    progressed = Signal(float)
    finished = Signal(object)

    def __init__(self, audio: Audio, start: float, end: float, parent=None):
        super().__init__(parent)
        self.audio = audio
        self.start, self.end = start, end
        self._stop = threading.Event()
        rate = audio.rate
        # (con lo de antes del trozo que piden los primeros cuadros, y algo después, para los últimos)
        margin = pitch.detector(rate).history / rate
        self.offset = max(0.0, start - margin)
        self.frames = audio.frames(int(self.offset * rate), int((end + 0.5) * rate))
        self._thread = threading.Thread(target=self._run, name="pitch", daemon=True)

    def run(self) -> None:
        self._thread.start()

    def cancel(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        try:
            track = pitch.track(self.frames, self.audio.rate, self.offset, self.start, self.end,
                                progress=self.progressed.emit, cancelled=self._stop.is_set)
        except Exception:  # noqa: BLE001 (lo que falle aquí no debe tumbar la ventana)
            track = None
        self.finished.emit((self, track))


def chord_names() -> dict[str, str]:
    """What the reference tone plays on its note, by key of notes.CHORDS."""
    return {"note": tr("The note alone"), "fifth": tr("With its fifth"), "octave": tr("With its octave"),
            "major": tr("Major chord"), "minor": tr("Minor chord")}


def timbre_names() -> dict[str, str]:
    """The sounds of the reference tone, by key of notes.TIMBRES."""
    return {"pure": tr("Pure (a sine wave)"), "soft": tr("Soft"), "bright": tr("Bright, like an organ")}


def tuning_name(hz: float) -> str:
    """A4 = 440 Hz."""
    return tr("A4 = {hz} Hz", hz=number(hz))


class Clock(QLabel):
    """The time, which a click switches: elapsed, remaining, or bars and beats."""

    clicked = Signal()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


def bar_and_beat(position: float, first_beat: float, bpm: float, per_bar: int) -> tuple[int, int] | None:
    """(bar, beat), from 1, of POSITION (seconds) in a piece whose first beat is at FIRST_BEAT, at BPM, with
    PER_BAR beats in a bar; None before the first beat."""
    if position < first_beat - 0.02 or bpm <= 0 or per_bar < 1:
        return None
    beats = int(max(0.0, position - first_beat) * bpm / 60.0 + 1e-6)
    return beats // per_bar + 1, beats % per_bar + 1


class SaveDialog(QDialog):
    """Whether to save the changes of a recording before closing it: Save (with an arrow: always for this
    recording, always for all, never for this one), Discard, or Cancel. ANSWER says which: "save", "discard",
    "cancel", "always_file", "always_all" or "never_file"."""

    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(APP)
        self.answer = "cancel"
        text = QLabel(tr("{name} has changes (bookmarks, loops or how it is played). Save them?", name=name), self)
        text.setWordWrap(True)
        icon = QLabel(self)
        icon.setPixmap(self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxQuestion).pixmap(32, 32))
        # Guardar es un botón partido: el botón guarda; la flecha de al lado, lo que se hará en adelante.
        self.save = QToolButton(self)
        self.save.setText(tr("&Save"))
        self.save.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.save.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.save.setMinimumHeight(QPushButton().sizeHint().height())
        self.save.clicked.connect(lambda: self._done("save"))
        menu = QMenu(self.save)
        self.a_always_file = menu.addAction(tr("Always save, for this &recording"), lambda: self._done("always_file"))
        self.a_always_all = menu.addAction(tr("Always save, for &all recordings"), lambda: self._done("always_all"))
        self.a_never_file = menu.addAction(tr("&Never save this recording's changes"),
                                           lambda: self._done("never_file"))
        self.save.setMenu(menu)
        discard = QPushButton(tr("&Discard"), self)
        discard.clicked.connect(lambda: self._done("discard"))
        cancel = QPushButton(tr("Cancel"), self)
        cancel.clicked.connect(self.reject)
        for button in (discard, cancel):
            button.setAutoDefault(False)
        top = QHBoxLayout()
        top.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        top.addWidget(text, 1)
        buttons = QHBoxLayout()
        buttons.addStretch()
        for button in (self.save, discard, cancel):
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addLayout(buttons)
        self.save.setFocus()

    def _done(self, answer: str) -> None:
        self.answer = answer
        self.accept()

    def keyPressEvent(self, event) -> None:
        # Intro guarda, como el botón por omisión de cualquier diálogo; Esc cancela (el de QDialog).
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._done("save")
            return
        super().keyPressEvent(event)


def eq_presets() -> list[tuple[str, tuple[int, ...]]]:
    """The equalizer's own presets: (name, the five gains), for music."""
    return [(tr("Flat"), (0, 0, 0, 0, 0)),
            (tr("Bass up"), (6, 3, 0, 0, 0)),
            (tr("Hear the bass line"), (6, 3, -3, -6, -9)),
            (tr("Voice and solos forward"), (-3, -1, 3, 3, 0)),
            (tr("Bright"), (0, 0, 0, 3, 6)),
            (tr("Warm"), (3, 2, 0, -2, -4)),
            (tr("Cut the hiss"), (0, 0, 0, -2, -8))]


class EqualizerCurve(QWidget):
    """What the equalizer does, as a curve: the gain from 20 Hz to 20 kHz (on a logarithmic scale), from −12 dB
    to +12 dB, a line at 0 and one at each band; greyed when the equalizer is off."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.gains = equalizer.FLAT
        self.on = True
        self.setMinimumSize(300, 90)

    def show_values(self, gains, on: bool) -> None:
        self.gains, self.on = tuple(gains), on
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.palette()
        w, h = self.width(), self.height()
        painter.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        low, high = math.log10(20), math.log10(20000)

        def x_of(freq: float) -> float:
            return (math.log10(freq) - low) / (high - low) * (w - 1)

        def y_of(db: float) -> float:
            return h / 2 - db / equalizer.MAX_GAIN * (h / 2 - 6)

        faint = QColor(palette.color(QPalette.ColorRole.Text))
        faint.setAlpha(60)
        painter.setPen(QPen(faint, 1))
        painter.drawLine(QPointF(0, y_of(0)), QPointF(w, y_of(0)))
        for band in equalizer.BANDS:
            painter.drawLine(QPointF(x_of(band), 0), QPointF(x_of(band), h))
        # La curva, de 200 puntos
        import numpy as np

        freqs = np.logspace(low, high, 200)
        gains = equalizer.response(self.gains, freqs) if self.on else np.zeros(len(freqs))
        line = palette.color(QPalette.ColorRole.Highlight) if self.on else faint
        painter.setPen(QPen(line, 2))
        points = [QPointF(x_of(f), y_of(g)) for f, g in zip(freqs, gains)]
        for a, b in zip(points, points[1:]):
            painter.drawLine(a, b)
        painter.end()


class EqualizerPanel(QWidget):
    """The equalizer: its curve, a knob for each of its five bands (−12 to +12 dB, 0 at the top, a double click
    back to 0), On (to hear it with and without), Presets and Flat (all to 0). It changes the sound as the knobs
    turn. It is the lower part of the panel Sound."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.knobs: list[PitchDial] = []
        self.curve = EqualizerCurve(self)
        grid = QHBoxLayout()
        grid.setSpacing(10)
        for band in equalizer.BANDS:
            knob = PitchDial(" dB", 3, self)
            knob.setRange(-equalizer.MAX_GAIN, equalizer.MAX_GAIN)
            knob.setPageStep(3)
            name = f"{band // 1000} kHz" if band >= 1000 else f"{band} Hz"
            knob.setToolTip(tr("{band}: up or down, in decibels; a double click goes back to 0", band=name))
            knob.valueChanged.connect(self._turned)
            label = QLabel(name, self)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column = QVBoxLayout()
            column.addWidget(knob, 0, Qt.AlignmentFlag.AlignHCenter)
            column.addWidget(label)
            grid.addLayout(column)
            self.knobs.append(knob)
        self.on = QCheckBox(tr("&On"), self)
        self.on.setToolTip(tr("Hear the recording with the equalizer, or without it (the knobs stay)"))
        self.on.toggled.connect(self._turned)
        flat = QPushButton(tr("&Flat"), self)
        flat.setToolTip(tr("All the bands back to 0 dB"))
        flat.clicked.connect(self.flatten)
        self.presets = QToolButton(self)
        self.presets.setText(tr("&Presets"))
        self.presets.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.presets.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.presets.setMenu(QMenu(self.presets))
        self.presets.menu().aboutToShow.connect(self._fill_presets)
        buttons = QHBoxLayout()
        buttons.addWidget(self.on)
        buttons.addStretch()
        buttons.addWidget(self.presets)
        buttons.addWidget(flat)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.curve)
        layout.addLayout(grid)
        layout.addLayout(buttons)
        self.show_values(window.eq_gains, window.eq_on)

    def show_values(self, gains, on: bool) -> None:
        """Put the knobs and On where GAINS and ON say, without changing the sound again."""
        for knob, gain in zip(self.knobs, gains):
            knob.blockSignals(True)
            knob.setValue(int(gain))
            knob.blockSignals(False)
        self.on.blockSignals(True)
        self.on.setChecked(on)
        self.on.blockSignals(False)
        self.curve.show_values(gains, on)

    def gains(self) -> tuple[int, ...]:
        return tuple(knob.value() for knob in self.knobs)

    def own_presets(self) -> dict[str, list[int]]:
        """The presets the user saved: {name: the five gains}."""
        try:
            value = json.loads(str(self.window.settings.value("eq/presets", "{}")))
        except ValueError:
            return {}
        return {str(k): list(equalizer.clamp(v)) for k, v in value.items()} if isinstance(value, dict) else {}

    def _fill_presets(self) -> None:
        menu = self.presets.menu()
        menu.clear()
        for name, gains in eq_presets():
            menu.addAction(name, lambda g=gains: self.choose(g))
        own = self.own_presets()
        if own:
            menu.addSeparator()
            for name, gains in sorted(own.items()):
                menu.addAction(name, lambda g=gains: self.choose(g))
        menu.addSeparator()
        menu.addAction(tr("&Save as preset…"), self.save_preset)
        if own:
            # (solo los propios: los del programa son traducciones, y no cambian)
            rename = menu.addMenu(tr("Re&name a preset"))
            for name in sorted(own):
                rename.addAction(name, lambda n=name: self.rename_preset(n))
            remove = menu.addMenu(tr("&Remove a preset"))
            for name in sorted(own):
                remove.addAction(name, lambda n=name: self.remove_preset(n))

    def choose(self, gains) -> None:
        self.show_values(equalizer.clamp(gains), True)
        self._turned()

    def save_preset(self) -> None:
        name, ok = QInputDialog.getText(self, tr("Save as preset"), tr("Name of the preset:"))
        name = name.strip()
        if ok and name:
            own = self.own_presets()
            own[name] = list(self.gains())
            self.window.settings.setValue("eq/presets", json.dumps(own, ensure_ascii=False))

    def rename_preset(self, old: str) -> None:
        """The user's preset OLD under a new name, asked for; another preset of that name is replaced only if the
        user says so."""
        own = self.own_presets()
        if old not in own:
            return
        name, ok = QInputDialog.getText(self, tr("Rename the preset"), tr("New name of the preset:"), text=old)
        name = name.strip()
        if not ok or not name or name == old:
            return
        # Otro ajuste propio con ese nombre se perdería: se pregunta antes
        if name in own:
            answer = QMessageBox.question(self, tr("Rename the preset"),
                                          tr("A preset named “{name}” exists already. Replace it?", name=name))
            if answer != QMessageBox.StandardButton.Yes:
                return
        own[name] = own.pop(old)
        self.window.settings.setValue("eq/presets", json.dumps(own, ensure_ascii=False))

    def remove_preset(self, name: str) -> None:
        own = self.own_presets()
        own.pop(name, None)
        self.window.settings.setValue("eq/presets", json.dumps(own, ensure_ascii=False))

    def flatten(self) -> None:
        self.show_values(equalizer.FLAT, self.on.isChecked())
        self._turned()

    def _turned(self, _value=None) -> None:
        self.window.set_eq(self.gains(), self.on.isChecked())


class Window(QMainWindow):
    def __init__(self, player: Player | None = None, store: Store | None = None,
                 settings: QSettings | None = None):
        super().__init__()
        self.settings = settings or QSettings(APP, APP)
        self.player = player or Player()
        self.store = store or Store()
        self.audio: Audio | None = None
        # El .slx de donde salió el archivo abierto, si tiene otro nombre que el suyo: allí se guarda, sin copias
        self._slx: Path | None = None
        self._saved = ""  # what was saved of the file open (_snapshot), to tell its changes
        self.bookmarks: list[Bookmark] = []
        self.loops: list[Loop] = []
        self.pitch_track: pitch.Track | None = None  # la altura seguida (Notes > Track the pitch)
        self._pitch_job: PitchJob | None = None
        self._resume = 0.0  # where to go once the file is decoded that far
        # Al pausar, la posición vuelve adonde empezó a tocar (para oír el pasaje otra vez); Continuar sigue
        # desde donde se pausó.
        self._return_to: float | None = None  # where playing started
        self._paused_at: float | None = None  # where the last pause was
        self._pending_selection: tuple[tuple[float, float], bool] | None = None  # (selección, repetir), al leerla
        self._announced: Audio | None = None  # the file whose end of reading was told
        self.skip = float(self.settings.value("skip", 5, type=float))
        self.count = CountIn.load(self.settings)
        self.tapper = TapTempo()
        self.selection: tuple[float, float] | None = None  # seconds
        self.setWindowTitle(APP)
        if ICON.is_file():
            self.setWindowIcon(QIcon(str(ICON)))
        self.setAcceptDrops(True)

        self.view = WaveformView(self)
        self.wave = self.view.wave
        self.panel = BookmarkPanel(self)
        self.loop_panel = LoopPanel(self)
        try:
            factor = float(self.settings.value("volume_boost_factor", BOOST))
        except (TypeError, ValueError):
            factor = BOOST
        self.boost_factor = factor if factor in BOOSTS else BOOST  # (por cuánto multiplica el refuerzo)
        self._normal: tuple | None = None  # en el modo compacto: la ventana de antes (geometría, estado)
        self.eq_gains = equalizer.FLAT  # las cinco bandas, en dB, aunque esté apagado
        self.eq_on = True

        self._build_transport()
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.transport)
        self.setCentralWidget(central)

        self.tabs = QTabWidget(self)
        self.tabs.addTab(self.panel, tr("Bookmarks"))
        self.tabs.addTab(self.loop_panel, tr("Loops"))
        self.dock = QDockWidget(tr("Bookmarks and loops"), self)
        self.dock.setObjectName("bookmarks")
        self.dock.setWidget(self.tabs)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        # El panel Sonido: cómo se oye y el ecualizador, debajo de los marcadores; al principio, escondido.
        self.sound_panel = SoundPanel(self, self)
        self.eq_panel = self.sound_panel.eq
        self.sound_dock = QDockWidget(tr("Sound"), self)
        self.sound_dock.setObjectName("sound")
        self.sound_dock.setWidget(self.sound_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.sound_dock)
        self.splitDockWidget(self.dock, self.sound_dock, Qt.Orientation.Vertical)
        self.sound_dock.hide()
        # El panel Notas: la nota hallada en la selección y el tono de referencia; al principio, escondido.
        self.tone = self._load_tone()
        self.found: notes.Found | None = None
        self.notes_panel = NotesPanel(self, self)
        self.notes_dock = QDockWidget(tr("Notes"), self)
        self.notes_dock.setObjectName("notes")
        self.notes_dock.setWidget(self.notes_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.notes_dock)
        self.splitDockWidget(self.dock, self.notes_dock, Qt.Orientation.Vertical)
        self.notes_dock.hide()

        self._build_actions()
        self._build_menus()
        self._connect()
        self.player.set_tone(self.tone)
        self.notes_panel.show_tone(self.tone)

        self.timer = QTimer(self)
        self.timer.setInterval(33)  # unas 30 veces por segundo
        self.timer.timeout.connect(self._tick)
        self.timer.start()

        geometry = self.settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        else:
            self.resize(1100, 520)
        state = self.settings.value("state")
        if state is not None:
            self.restoreState(state)
        self.a_boosts[self.boost_factor].setChecked(True)
        self.speed_knob.detents = tuple(self.speed_presets())  # (las velocidades elegidas: topes de la perilla)
        self.boost.setChecked(self.settings.value("volume_boost", False, type=bool))
        self._show_eq()
        self.set_control_size(str(self.settings.value("controls/size", "normal")), save=False)  # (y los íconos)
        self.show_start()
        self.volume.setValue(int(self.settings.value("volume", NORMAL_VOLUME, type=int)))
        self._update_enabled()
        self._check_rubberband()
        self._update_formants()
        self.wave.setFocus()

    def _check_rubberband(self) -> None:
        """Without the Rubber Band Library, the files play only at 1× (and the window says why)."""
        try:
            rubberband.library()
        except rubberband.RubberBandError:
            self.stretching = False
            why = tr("The Rubber Band Library is not installed, so the speed stays at 1×.")
            for widget in (self.speed_knob, self.b_normal, self.b_speeds, self.semitone_dial,
                           self.cent_dial, self.b_pitch):
                widget.setEnabled(False)
                widget.setToolTip(why)
            for action in (self.a_slower, self.a_faster, self.a_normal, self.a_higher, self.a_lower,
                           self.a_original_pitch, self.a_formants):
                action.setEnabled(False)
            self.quality_menu.setEnabled(False)
            self.statusBar().showMessage(why)
        else:
            self.stretching = True

    # --- construcción

    def _tool(self, glyph: str, tip: str, repeat: bool = False) -> QToolButton:
        # Un botón de la reproducción, con el ícono GLYPH (glyphs.py; _draw_icons lo dibuja en los colores del tema).
        button = QToolButton(self)
        button.setProperty("glyph", glyph)
        button.setIconSize(QSize(PLAY_ICON, PLAY_ICON))
        button.setToolTip(tip)
        button.setAutoRaise(True)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if repeat:
            # Held down, it keeps jumping: a way to run through the file.
            button.setAutoRepeat(True)
            button.setAutoRepeatDelay(400)
            button.setAutoRepeatInterval(120)
        return button

    def _build_transport(self) -> None:
        self.transport = QWidget(self)
        # Dos filas: los mandos y el tiempo; debajo, la velocidad, la altura y el volumen (en una sola, la ventana
        # no cabía en una pantalla de 1366 píxeles).
        # Un botón encendido (repetir, formantes) se ve lleno del color de selección del tema, no apenas hundido.
        self.transport.setStyleSheet(
            "QToolButton:checked { background-color: palette(highlight); color: palette(highlighted-text);"
            " border: 1px solid palette(highlight); border-radius: 3px; }"
            "QToolButton:checked:disabled { background-color: palette(mid); color: palette(window);"
            " border: 1px solid palette(mid); }")
        rows = QVBoxLayout(self.transport)
        rows.setContentsMargins(0, 4, 0, 0)
        rows.setSpacing(2)
        row = QHBoxLayout()
        rows.addLayout(row)
        row.addStretch()  # (y otro al final: la fila, centrada bajo la forma de onda)
        self.b_start = self._tool("start", tr("Go to the start (Home)"))
        self.b_back = self._tool("back", "", repeat=True)
        self.b_play = self._tool("play", tr("Play (Space)"))
        self.b_play.setIconSize(QSize(PLAY_BIG, PLAY_BIG))
        self.b_stop = self._tool("stop", tr("Stop and go back to the start (S)"))
        self.b_forward = self._tool("forward", "", repeat=True)
        self.b_end = self._tool("end", tr("Go to the end (End)"))
        self.b_mark = QToolButton(self)
        self.b_mark.setText(tr("Bookmark"))  # (solo el ícono se ve: el texto es para los lectores de pantalla)
        self.b_mark.setToolTip(tr("Add a bookmark at the current position (B)"))
        self.b_mark.setIconSize(QSize(24, 24))
        self.b_mark.setAutoRaise(True)
        self.b_mark.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.b_mark.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for b in (self.b_start, self.b_back, self.b_play, self.b_stop, self.b_forward, self.b_end):
            row.addWidget(b)
        row.addSpacing(6)
        row.addWidget(self.b_mark)
        self.b_repeat = QToolButton(self)
        self.b_repeat.setIconSize(QSize(24, 24))
        self.b_repeat.setCheckable(True)
        self.b_repeat.setAutoRaise(True)
        self.b_repeat.setToolTip(tr("Repeat the selection, or the whole file if there is none, without a pause (L); "
                                    "dragging on the waveform selects"))
        self.b_repeat.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b_tap = QToolButton(self)
        self.b_tap.setText(tr("Tap"))
        self.b_tap.setToolTip(tr("Tap with the beat of the music (T), a few times: the tempo of the count-in is "
                                 "measured"))
        self.b_tap.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # El botón muestra el tempo oído, desde el segundo golpe hasta que se abre otro archivo o se cierra este;
        # un ancho fijo, el del texto más largo, para que la fila no salte con cada golpe.
        width = 0
        for text in (tr("Tap"), "…", tr("{bpm} BPM", bpm=300)):
            self.b_tap.setText(text)
            width = max(width, self.b_tap.sizeHint().width())
        self.b_tap.setText(tr("Tap"))
        self.b_tap.setFixedWidth(width)
        row.addWidget(self.b_repeat)
        row.addWidget(self.b_tap)
        row.addSpacing(12)

        self.time_label = Clock("0:00.0 / 0:00.0", self)
        self.time_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.time_label.clicked.connect(self.switch_clock)
        font = self.time_label.font()
        font.setFamily("monospace")
        font.setStyleHint(font.StyleHint.Monospace)
        font.setPointSizeF(font.pointSizeF() * 1.15)
        self.time_label.setFont(font)
        self.time_label.setToolTip(tr("Position / length; a click shows the time left, then bars and beats"))
        row.addWidget(self.time_label)
        row.addStretch()
        row = QHBoxLayout()
        rows.addLayout(row)
        row.addStretch()  # (y otro al final: la fila, centrada)

        row.addWidget(QLabel(tr("Speed"), self))
        # La velocidad, en por ciento, con 100 % arriba: de 25 a 100 a la izquierda, de 100 a 300 a la derecha.
        self.speed_knob = Knob(lambda value: f"{value}%", SPEED_TICKS, top=100, home=100,
                               step=round(SPEED_STEP * 100), parent=self)
        self.speed_knob.setRange(round(MIN_SPEED * 100), round(MAX_SPEED * 100))
        self.speed_knob.setPageStep(25)
        self.speed_knob.setValue(100)
        self.speed_knob.choices = self.speed_presets  # (el menú del clic derecho: las velocidades elegidas)
        self.speed_knob.setToolTip(tr("The speed: slower or faster (Down, Up; the mouse wheel by 5%), the pitch "
                                      "stays the same; a double click goes back to 100%"))
        self.b_normal = QToolButton(self)
        self.b_normal.setText("1×")
        self.b_normal.setToolTip(tr("Normal speed (N)"))
        self.b_normal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b_speeds = QToolButton(self)
        self.b_speeds.setText(tr("Speeds"))
        self.b_speeds.setIconSize(QSize(24, 24))
        self.b_speeds.setAutoRaise(True)
        self.b_speeds.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.b_speeds.setToolTip(tr("Speeds chosen beforehand (50%, 75%, 100%…), which can be changed"))
        self.b_speeds.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.b_speeds.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.speed_menu = QMenu(tr("Spee&d presets"), self)
        self.speed_menu.aboutToShow.connect(self._fill_speed_menu)
        self.b_speeds.setMenu(self.speed_menu)
        row.addWidget(self.speed_knob)
        row.addWidget(self.b_normal)
        row.addWidget(self.b_speeds)
        row.addSpacing(8)

        # La altura: semitonos y cents (centésimas de semitono), cada uno con su rueda y su valor.
        row.addWidget(QLabel(tr("Pitch"), self))
        semitones_tip = tr("The pitch, in semitones, up or down (Ctrl+↑, Ctrl+↓); the speed does not change")
        cents_tip = tr("Cents, hundredths of a semitone, up or down: to tune the recording to an instrument")
        self.semitone_dial = self._pitch_dial(int(MAX_PITCH), tr(" st"), semitones_tip)
        self.cent_dial = self._pitch_dial(MAX_CENTS, " ¢", cents_tip)
        self.b_pitch = QToolButton(self)
        self.b_pitch.setText("ø")  # (la altura original)
        self.b_pitch.setToolTip(tr("Original pitch (Shift+N)"))
        self.b_pitch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.b_pitch.setEnabled(False)
        # Las perillas, cada una con su valor dentro, y el 0, a la misma distancia unas de otras.
        knobs = QHBoxLayout()
        knobs.setSpacing(KNOB_GAP)
        for widget in (self.semitone_dial, self.cent_dial, self.b_pitch):
            knobs.addWidget(widget)
        row.addLayout(knobs)
        self._show_pitch(0.0)
        row.addSpacing(12)

        # El volumen: hasta 100 % (el sonido de la grabación), o hasta 150 % con el refuerzo, en rojo.
        self.speaker = speaker = QLabel(self)
        speaker.setToolTip(tr("Volume"))
        row.addWidget(speaker)
        self.volume = Knob(lambda value: f"{value}%", VOLUME_TICKS, top=None, home=NORMAL_VOLUME, step=5,
                           parent=self)
        self.volume.setRange(0, NORMAL_VOLUME)
        self.volume.choices = (0, 25, 50, 75, 100)
        self.volume.setPageStep(10)
        self.volume.setValue(NORMAL_VOLUME)
        row.addWidget(self.volume)
        self.boost = QCheckBox(tr("Boost"), self)
        self.boost.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row.addWidget(self.boost)
        self._show_volume(NORMAL_VOLUME)
        row.addSpacing(12)

        # El ecualizador: el botón abre su diálogo, y se ve encendido mientras cambia el sonido.
        self.b_eq = QToolButton(self)
        self.b_eq.setText(tr("EQ"))
        self.b_eq.setIconSize(QSize(24, 24))
        self.b_eq.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.b_eq.setCheckable(True)
        self.b_eq.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row.addWidget(self.b_eq)

        row.addStretch()
        self._update_skip_tips()

    def _pitch_dial(self, limit: int, unit: str, tip: str) -> PitchDial:
        # Una perilla, de -LIMIT a LIMIT (el 0 arriba), para los semitonos o los cents de la altura, con su valor
        # escrito dentro.
        dial = PitchDial(unit, SEMITONE_TICK if limit <= 12 else CENT_TICK, self)
        dial.setRange(-limit, limit)
        dial.setPageStep(max(1, limit // 4))
        dial.setToolTip(tip)
        return dial

    def _action(self, text: str, slot, keys=(), checkable: bool = False) -> QAction:
        action = QAction(text, self)
        if keys:
            action.setShortcuts([QKeySequence(k) for k in keys])
        action.setCheckable(checkable)
        # (los que se marcan, por toggled: así responden también cuando un botón o el programa los cambia)
        (action.toggled if checkable else action.triggered).connect(slot)
        self.addAction(action)  # (los atajos valen aunque la barra de menús esté oculta)
        return action

    def _build_actions(self) -> None:
        a = self._action
        self.a_open = a(tr("&Open…"), self.open_dialog, [QKeySequence.StandardKey.Open])
        self.a_open_youtube = a(tr("Open from &YouTube…"), self.open_youtube_dialog, ["Ctrl+Shift+O"])
        # (Ctrl+V en la ventana: un enlace de YouTube copiado; en un campo de texto, este pega como siempre)
        self.a_paste_link = a(tr("&Paste a YouTube link"), self.paste_link, ["Ctrl+V"])
        self.a_youtube_settings = a(tr("&YouTube…"), self.youtube_settings)
        # (teclas fijas, no las “estándar” de Qt, que cambian con el escritorio: Ctrl+W cierra el archivo y el
        # programa sigue; Alt+F4, o Ctrl+Q, cierra el programa)
        self.a_close = a(tr("&Close"), self.close_file, ["Ctrl+W", "Ctrl+F4"])
        self.a_save_slx = a(tr("&Save the .slx"), self.save_sidecar, [QKeySequence.StandardKey.Save])
        self.a_export_audio = a(tr("E&xport the audio…"), self.export_audio, ["Ctrl+E"])
        self.a_quit = a(tr("&Quit"), self.close, ["Ctrl+Q", "Alt+F4"])
        self.a_play = a(tr("&Play/Pause"), self.toggle, ["Space"])
        self.a_continue = a(tr("&Continue from the pause"), self.continue_playing, ["Shift+Space"])
        # Una preferencia, no del archivo: desde qué línea sigue Tocar/Pausa, la de puntos o la entera.
        self.a_from_pause = a(tr("Pla&y from the last pause"), self._set_from_pause, checkable=True)
        self.a_from_pause.setChecked(self.settings.value("play_from_pause", False, type=bool))
        self.a_from_pause.setStatusTip(tr("Play from the last pause: Play/Pause goes on from the last pause (the "
                                          "dotted line), not from where playing started (the solid line)"))
        self.a_stop = a(tr("&Stop"), self.stop, ["S"])
        self.a_start = a(tr("Go to the s&tart"), self.go_start, ["Home"])
        self.a_end = a(tr("Go to the &end"), self.go_end, ["End"])
        self.a_back = a(tr("&Back"), lambda: self.jump(-self.skip), ["Left"])
        self.a_forward = a(tr("&Forward"), lambda: self.jump(self.skip), ["Right"])
        self.a_back_1 = a(tr("Back one second"), lambda: self.jump(-1.0), ["Shift+Left"])
        self.a_forward_1 = a(tr("Forward one second"), lambda: self.jump(1.0), ["Shift+Right"])
        self.a_slower = a(tr("S&lower"), lambda: self.change_speed(-SPEED_STEP), ["Down", "-"])
        self.a_faster = a(tr("F&aster"), lambda: self.change_speed(SPEED_STEP), ["Up", "+"])
        self.a_normal = a(tr("&Normal speed"), lambda: self.set_speed(1.0, shown=True), ["N"])
        self.a_higher = a(tr("A se&mitone higher"), lambda: self.change_pitch(1.0), ["Ctrl+Up"])
        self.a_lower = a(tr("A semitone lo&wer"), lambda: self.change_pitch(-1.0), ["Ctrl+Down"])
        self.a_original_pitch = a(tr("Ori&ginal pitch"), lambda: self.set_pitch(0.0, shown=True), ["Shift+N"])
        self.a_reset_sound = a(tr("Reset the so&und"), self.reset_sound, ["Ctrl+Shift+N"])
        self.a_formants = a(tr("&Keep the formants"), self.set_formants, checkable=True)
        self.a_formants.setStatusTip(tr("Keep the formants: when the pitch moves, voices and instruments keep their "
                                        "natural timbre"))
        self.a_repeat = a(tr("&Repeat (the selection, or the whole file)"), self._set_repeat, ["L"], checkable=True)
        self.a_sel_start = a(tr("Select&ion starts here"), lambda: self.mark_selection(start=True), ["I"])
        self.a_sel_end = a(tr("Selection ends &here"), lambda: self.mark_selection(start=False), ["O"])
        self.a_sel_clear = a(tr("Clear the selecti&on"), lambda: self.set_selection(None), ["Esc"])
        self.a_sel_all = a(tr("Select the whole file"), self.select_all, ["Ctrl+A"])
        self.a_equalizer = a(tr("&Equalizer…"), self.show_equalizer)
        self.a_save_loop = a(tr("Sa&ve the selection as a loop"), self.save_loop, ["Shift+L"])
        self.a_count = a(tr("&Count in before playing"), self._set_count_on, ["C"], checkable=True)
        self.a_count.setChecked(self.count.on)
        self.a_count_settings = a(tr("Co&unt-in settings…"), self.count_settings)
        self.a_tap = a(tr("Tap the tempo"), self.tap_tempo, ["T"])
        self.a_first_beat = a(tr("The &first beat is here"), lambda: self.set_first_beat(None), ["Shift+C"])
        self.a_no_first_beat = a(tr("&Remove the first beat"), self.remove_first_beat)
        self.a_find_note = a(tr("&Find the note"), self.find_note, ["K"])
        self.a_find_note.setStatusTip(tr("Find the note: the main note of the selection (or of the two seconds "
                                         "from the position), written on it and in the panel Notes"))
        self.a_track_pitch = a(tr("Track the &pitch"), self.track_pitch, ["P"])
        self.a_track_pitch.setStatusTip(tr("Track the pitch of the selection (or of the part in view): its curve "
                                           "and its notes, drawn over the waveform; P again stops it"))
        self.a_clear_pitch = a(tr("Clear the pitch &curve"), self.clear_pitch)
        self.a_tone = a(tr("&Reference tone"), lambda on: self.set_tone(on=on), ["R"], checkable=True)
        self.a_tone.setStatusTip(tr("Reference tone: a note that sounds with the recording, or alone; its note, "
                                    "chord and sound are in the panel Notes"))
        self.a_tone_found = a(tr("Tone on the note f&ound"), self.tone_to_found)
        self.a_tone_up = a(tr("Tone a semitone &higher"), lambda: self.set_tone(midi=self.tone.midi + 1), ["]"])
        self.a_tone_down = a(tr("Tone a semitone &lower"), lambda: self.set_tone(midi=self.tone.midi - 1), ["["])
        self.a_ask_save = a(tr("As&k to save before closing a file"), self._set_ask_save, checkable=True)
        self.a_ask_save.setChecked(self.settings.value("ask_save", True, type=bool))
        self.a_reopen = a(tr("&Reopen the last file when starting"), self._set_reopen, checkable=True)
        self.a_reopen.setChecked(self.settings.value("reopen", False, type=bool))
        self.a_mark = a(tr("&Add a bookmark"), self.add_bookmark, ["B", "Ctrl+B"])
        self.a_prev_mark = a(tr("&Previous bookmark"), lambda: self.goto_bookmark(-1), ["Ctrl+Left", "PgUp"])
        self.a_next_mark = a(tr("&Next bookmark"), lambda: self.goto_bookmark(1), ["Ctrl+Right", "PgDown"])
        self.a_export = a(tr("&Export the bookmarks…"), self.export_bookmarks)
        self.a_zoom_in = a(tr("Zoom &in"), lambda: self.wave.zoom(2.0), [QKeySequence.StandardKey.ZoomIn, "Ctrl+="])
        self.a_zoom_out = a(tr("Zoom &out"), lambda: self.wave.zoom(0.5), [QKeySequence.StandardKey.ZoomOut])
        self.a_fit = a(tr("&Whole file"), self.wave.fit, ["Ctrl+0"])
        self.a_zoom_selection = a(tr("Zoom to the &selection"), self.zoom_to_selection, ["Z"])
        self.a_follow = a(tr("&Follow the position"), self._set_follow, checkable=True)
        self.a_compact = a(tr("Co&mpact mode"), self.set_compact, ["Ctrl+Shift+M"], checkable=True)
        self.a_follow.setChecked(self.settings.value("follow", True, type=bool))
        self.wave.follow = self.a_follow.isChecked()
        self.a_shortcuts = a(tr("&Keyboard shortcuts"), self.show_shortcuts, ["F1"])
        self.a_about = a(tr("&About py-slowdown"), self.about)
        self.a_edit_shortcuts = a(tr("Keyboard s&hortcuts…"), self.edit_shortcuts)
        # Las acciones con nombre (el del atributo), sus teclas de siempre, y las que el usuario eligió.
        self.shortcut_actions = {name: action for name, action in vars(self).items()
                                 if name.startswith("a_") and isinstance(action, QAction)}
        for name, action in self.shortcut_actions.items():
            action.setObjectName(name)
        self.default_shortcuts = {name: shortcuts.keys_of(action) for name, action in self.shortcut_actions.items()}
        shortcuts.load(self.shortcut_actions, self.settings)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        file = bar.addMenu(tr("&File"))
        file.addAction(self.a_open)
        file.addAction(self.a_open_youtube)
        file.addAction(self.a_paste_link)
        self.recent_menu = file.addMenu(tr("Open &recent"))
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        file.addAction(self.a_save_slx)
        file.addAction(self.a_export_audio)
        file.addAction(self.a_close)
        file.addSeparator()
        file.addAction(self.a_quit)

        play = bar.addMenu(tr("&Playback"))
        for action in (self.a_play, self.a_continue, self.a_from_pause, self.a_stop, None, self.a_start, self.a_back, self.a_back_1,
                       self.a_forward_1, self.a_forward, self.a_end, None,
                       self.a_slower, self.a_faster, self.a_normal, self.speed_menu, None,
                       self.a_higher, self.a_lower, self.a_original_pitch, self.a_formants, self.a_reset_sound, None,
                       self.a_repeat, self.a_sel_start, self.a_sel_end, self.a_sel_clear, self.a_sel_all, self.a_save_loop):
            if action is None:
                play.addSeparator()
            elif isinstance(action, QMenu):
                play.addMenu(action)
            else:
                play.addAction(action)

        # Oír y la cuenta previa, cada uno con su menú.
        self.hear_menu = bar.addMenu(tr("H&ear"))
        self.a_channels: dict[str, QAction] = {}
        self.a_filters: dict[str, QAction] = {}
        channel_names, filter_names = hearing_names()
        for names, actions, key in ((channel_names, self.a_channels, CHANNELS), (filter_names, self.a_filters, FILTERS)):
            group = QActionGroup(self)
            for value in key:
                action = self.hear_menu.addAction(names[value])
                action.setCheckable(True)
                action.triggered.connect(self._hearing_chosen)
                group.addAction(action)
                actions[value] = action
            if key is CHANNELS:
                self.hear_menu.addSeparator()
        self.hear_menu.addSeparator()
        self.hear_menu.addAction(self.a_equalizer)
        channels = self.settings.value("hearing/channels", "both")
        filter_ = self.settings.value("hearing/filter", "none")
        self.set_hearing(channels if channels in CHANNELS else "both", filter_ if filter_ in FILTERS else "none")

        count = bar.addMenu(tr("&Count-in"))
        self.clicks_menu = QMenu(tr("C&licks"), self)
        self.clicks_menu.aboutToShow.connect(self._fill_clicks_menu)
        for action in (self.a_count, self.a_tap, self.clicks_menu, None, self.a_first_beat, self.a_no_first_beat,
                       None, self.a_count_settings):
            if action is None:
                count.addSeparator()
            elif isinstance(action, QMenu):
                count.addMenu(action)
            else:
                count.addAction(action)

        marks = bar.addMenu(tr("&Bookmarks"))
        for action in (self.a_mark, self.a_prev_mark, self.a_next_mark, None, self.a_export):
            marks.addSeparator() if action is None else marks.addAction(action)

        notes_menu = bar.addMenu(tr("&Notes"))
        for action in (self.a_find_note, self.a_track_pitch, self.a_clear_pitch, None, self.a_tone,
                       self.a_tone_found, self.a_tone_up, self.a_tone_down):
            notes_menu.addSeparator() if action is None else notes_menu.addAction(action)
        notes_menu.addSeparator()
        tunings = notes_menu.addMenu(tr("&Tuning"))
        group = QActionGroup(self)
        self.a_tunings: dict[float, QAction] = {}
        for hz in notes.TUNINGS:
            action = tunings.addAction(tuning_name(hz))
            action.setCheckable(True)
            action.setChecked(hz == self.tone.a4)
            action.triggered.connect(lambda _=False, h=hz: self.set_tuning(h))
            group.addAction(action)
            self.a_tunings[hz] = action
        notes_menu.addSeparator()
        notes_menu.addAction(self.notes_dock.toggleViewAction())

        view = bar.addMenu(tr("&View"))
        for action in (self.a_zoom_in, self.a_zoom_out, self.a_fit, self.a_zoom_selection, None, self.a_follow):
            view.addSeparator() if action is None else view.addAction(action)
        view.addSeparator()
        view.addAction(self.dock.toggleViewAction())
        view.addAction(self.sound_dock.toggleViewAction())
        view.addAction(self.notes_dock.toggleViewAction())
        view.addSeparator()
        view.addAction(self.a_compact)

        settings = bar.addMenu(tr("&Settings"))
        settings.addAction(self.a_edit_shortcuts)
        settings.addAction(self.a_reopen)
        settings.addAction(self.a_ask_save)
        # Lo que la grabación abierta tiene por su cuenta (desde la flecha de Guardar, o aquí).
        self.file_saving_menu = settings.addMenu(tr("Changes of &this recording"))
        group = QActionGroup(self)
        self.a_file_saving: dict[str, QAction] = {}
        for value, name in (("", tr("&As for all recordings")), ("always", tr("A&lways saved")),
                            ("never", tr("&Never saved"))):
            action = self.file_saving_menu.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, v=value: self._set_file_saving(v))
            group.addAction(action)
            self.a_file_saving[value] = action
        settings.addSeparator()
        files = settings.addMenu(tr("Settings &files of each recording"))
        group = QActionGroup(self)
        self.a_sidecar: dict[str, QAction] = {}
        for mode, name in (("beside", tr("&Beside the audio file")), ("folder", tr("In a &folder…")),
                           ("off", tr("&Not saved"))):
            action = files.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, m=mode: self._sidecar_chosen(m))
            group.addAction(action)
            self.a_sidecar[mode] = action
        self._show_sidecar_choice()
        qualities = settings.addMenu(tr("Playback &quality"))
        group = QActionGroup(self)
        self.a_qualities: dict[str, QAction] = {}
        for key, name in quality_names().items():
            action = qualities.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, k=key: self.set_quality(k))
            group.addAction(action)
            self.a_qualities[key] = action
        self.quality_menu = qualities
        quality = self.settings.value("quality", "high")
        self.set_quality(quality if quality in self.a_qualities else "high")
        boosts = settings.addMenu(tr("Volume &boost"))
        group = QActionGroup(self)
        self.a_boosts: dict[float, QAction] = {}
        for factor in BOOSTS:
            action = boosts.addAction(f"×{number(factor)}")
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, f=factor: self.set_boost_factor(f))
            group.addAction(action)
            self.a_boosts[factor] = action
        skips = settings.addMenu(tr("&Skip length"))
        group = QActionGroup(self)
        for seconds in SKIPS:
            action = skips.addAction(tr("{n} s", n=seconds))
            action.setCheckable(True)
            action.setChecked(seconds == self.skip)
            action.triggered.connect(lambda _=False, s=seconds: self._set_skip(s))
            group.addAction(action)
        sizes = settings.addMenu(tr("Size of the &controls"))
        group = QActionGroup(self)
        self.a_control_sizes: dict[str, QAction] = {}
        for key, name in (("normal", tr("Normal")), ("large", tr("Large")), ("larger", tr("Larger"))):
            action = sizes.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, k=key: self.set_control_size(k))
            group.addAction(action)
            self.a_control_sizes[key] = action
        settings.addAction(self.a_youtube_settings)
        languages = settings.addMenu(tr("&Language"))
        group = QActionGroup(self)
        chosen = self.settings.value("interface", "")
        for code, name in interface.names().items():
            action = languages.addAction(name)
            action.setCheckable(True)
            action.setChecked(code == (chosen or interface.current()))
            action.triggered.connect(lambda _=False, c=code: self._set_language(c))
            group.addAction(action)

        help_ = bar.addMenu(tr("&Help"))
        help_.addAction(self.a_shortcuts)
        help_.addAction(self.a_about)

    def _connect(self) -> None:
        self.b_play.clicked.connect(self.toggle)
        self.b_stop.clicked.connect(self.stop)
        self.b_start.clicked.connect(self.go_start)
        self.b_end.clicked.connect(self.go_end)
        self.b_back.clicked.connect(lambda: self.jump(-self.skip))
        self.b_forward.clicked.connect(lambda: self.jump(self.skip))
        self.b_mark.clicked.connect(self.add_bookmark)
        self.b_normal.clicked.connect(lambda: self.set_speed(1.0))
        self.b_pitch.clicked.connect(lambda: self.set_pitch(0.0))
        for dial in (self.semitone_dial, self.cent_dial):
            dial.valueChanged.connect(self._pitch_moved)
        self.speed_knob.valueChanged.connect(lambda v: self.set_speed(v / 100))
        self.volume.valueChanged.connect(self._set_volume)
        self.boost.toggled.connect(self._set_boost)
        self.b_eq.clicked.connect(self.show_equalizer)
        self.wave.seekRequested.connect(self.seek)
        self.wave.addBookmarkRequested.connect(self.add_bookmark_at)
        self.wave.removeBookmarkRequested.connect(self.remove_bookmark)
        self.wave.renameBookmarkRequested.connect(self.rename_bookmark)
        self.wave.selectionChanged.connect(self.set_selection)
        self.wave.firstBeatRequested.connect(self.set_first_beat)
        self.wave.loopClicked.connect(self.repeat_loop)
        self.wave.recentRequested.connect(self.open_file)
        self.b_repeat.toggled.connect(self.a_repeat.setChecked)
        self.a_repeat.toggled.connect(self.b_repeat.setChecked)
        self.b_tap.clicked.connect(self.tap_tempo)
        self.a_formants.setChecked(self.settings.value("formants", False, type=bool))
        self._update_count_tip()
        self.panel.activated.connect(lambda row: self.seek(self.bookmarks[row].time))
        self.panel.addRequested.connect(self.add_bookmark)
        self.panel.removeRequested.connect(self.remove_bookmark)
        self.panel.renamed.connect(self._renamed)
        self.panel.exportRequested.connect(self.export_bookmarks)
        self.loop_panel.activated.connect(self.repeat_loop)
        self.loop_panel.saveRequested.connect(self.save_loop)
        self.loop_panel.removeRequested.connect(self.remove_loop)
        self.loop_panel.renamed.connect(self._loop_renamed)

    # --- archivos

    def open_dialog(self) -> None:
        patterns = " ".join(f"*.{e}" for e in EXTENSIONS)
        own = f"*{sidecar.EXTENSION}"
        start = self.settings.value("folder", str(Path.home()))
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Open an audio file"), start,
            f"{tr('Audio and video files')} ({patterns} {own} *{transcribe.EXTENSION});;"
            f"{tr('Settings of a recording')} ({own});;{tr('Files of Transcribe!')} (*{transcribe.EXTENSION});;"
            f"{tr('All files')} (*)")
        if path:
            self.open_file(path)

    def open_youtube_dialog(self) -> None:
        """File > Open from YouTube: the link of a video (from the clipboard, if it holds one), with where and how
        it is downloaded (Settings… changes that); then it is downloaded and opened."""
        if youtube.command() is None:
            youtubedialog.missing_downloader(self)
            return

        def settings() -> str:
            self.youtube_settings()
            return self._youtube_summary()

        dialog = youtubedialog.YouTubeDialog(self, self._youtube_summary(), settings)
        if not dialog.exec() or dialog.video() is None:
            return
        self.open_youtube(dialog.video())

    def youtube_settings(self) -> bool:
        """Settings > YouTube: the folder of the downloads, the browser whose account is used (or none) and the
        folder of its cookies. True if they were kept (OK)."""
        cookies = {name: self._cookie_folder(name) for name, _ in youtube.browsers()}
        dialog = youtubedialog.YouTubeSettings(self, self._youtube_folder(), self._youtube_browser(), cookies)
        if not dialog.exec():
            return False
        self.settings.setValue("youtube/folder", str(dialog.folder))
        self.settings.setValue("youtube/browser", dialog.browser())
        for name, folder in dialog.cookies.items():
            self.settings.setValue(f"youtube/cookies/{name}", folder)
        return True

    def _youtube_summary(self) -> str:
        # Una línea: dónde se guarda el audio y con qué cuenta
        browser = self._youtube_browser()
        folder = str(self._youtube_folder())
        if not browser:
            return tr("Into {folder}, not signed in.", folder=folder)
        return tr("Into {folder}, signed in as in {browser}.", folder=folder,
                  browser=dict(youtube.browsers())[browser])

    def paste_link(self) -> None:
        """Ctrl+V: open the YouTube video whose link is in the clipboard (into the folder of downloads)."""
        link = youtubedialog.clipboard_link()
        if not link:
            self.statusBar().showMessage(tr("The clipboard holds no YouTube link"), 4000)
            return
        self.open_youtube(youtube.video_id(link))

    def _youtube_folder(self) -> Path:
        return Path(self.settings.value("youtube/folder", str(youtubedialog.default_folder())))

    def _cookie_folder(self, browser: str) -> str:
        # La carpeta de las cookies de BROWSER elegida, o '' (donde él las guarda, y yt-dlp las busca)
        return self.settings.value(f"youtube/cookies/{browser}", "") or ""

    def _youtube_browser(self) -> str:
        # El navegador cuya cuenta se usa: el elegido la última vez, si sigue instalado
        chosen = self.settings.value("youtube/browser", "")
        return chosen if chosen in [name for name, _ in youtube.browsers()] else ""

    def take_youtube(self, video: str) -> None:
        """A video sent from outside (Firefox's extension, through the bridge): the window comes to the front and
        downloads it, once no dialog is open (a download running, a question)."""
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        # (con un diálogo abierto, el enlace espera a que se cierre)
        if QApplication.activeModalWidget() is not None:
            QTimer.singleShot(500, lambda: self.take_youtube(video))
            return
        QTimer.singleShot(0, lambda: self.open_youtube(video))

    def open_youtube(self, video: str) -> bool:
        """Open the audio of the YouTube video VIDEO (its id): the one already downloaded into the folder of
        downloads, if it is there; else it is downloaded first, with yt-dlp."""
        folder = self._youtube_folder()
        path = youtube.downloaded(folder, video)
        if path is None:
            if youtube.command() is None:
                youtubedialog.missing_downloader(self)
                return False
            browser = self._youtube_browser()
            source = youtube.cookie_source(browser, self._cookie_folder(browser)) if browser else ""
            done = youtubedialog.run_download(self, video, folder, source)
            if done is None:
                return False  # (cancelado, o falló: ya se dijo)
            path, audio = done
            if not self.open_file(path):
                return False
            if audio:
                self.statusBar().showMessage(tr("Downloaded from YouTube ({audio}); reading {name}…", audio=audio,
                                                name=path.name))
            return True
        return self.open_file(path)

    def open_file(self, path: str | Path) -> bool:
        """Open the audio or video file at PATH; or, if PATH is a .slx, the recording it is of, as it says; or, if
        it is a file of Transcribe! (.xsc), its recording with its markers, loops, selection, speed and tuning,
        which are then saved as any change is (its .slx)."""
        path = Path(path)
        given = None
        slx = None  # (el .slx de donde sale, si sale de uno)
        imported = path.suffix.lower() == transcribe.EXTENSION
        if imported:
            try:
                path, given = transcribe.read(path)
            except transcribe.TranscribeError as error:
                QMessageBox.warning(self, APP, tr("Cannot import {name}: {error}", name=path.name, error=error))
                return False
        elif path.suffix.lower() == sidecar.EXTENSION:
            slx = path
            choices = sidecar.owners(path)
            if not choices and sidecar.named(path) is not None:
                # Su grabación no está donde dice ni junto a él: se avisa, y se puede buscar a mano
                found = self._find_recording(path)
                if found is None:
                    return False  # (cancelado)
                choices = [found]
            # Una grabación con su nombre junto al .slx y otra en la ruta que dice: que elija el usuario.
            audio_path = self._choose_recording(path, choices) if len(choices) > 1 else next(iter(choices), None)
            if len(choices) > 1 and audio_path is None:
                return False  # (cancelado)
            given = sidecar.read(path) if audio_path is not None else None
            if given is None:
                # (no es un .slx de py-slowdown, o no se puede leer)
                QMessageBox.warning(self, APP, tr("{name} is not a settings file of py-slowdown.", name=path.name))
                return False
            path = audio_path
        else:
            # Abierta directamente, la grabación puede tener un .slx elegido antes con otro nombre: ese es el suyo
            slx = self._opened_sidecar(path)
            given = sidecar.read(slx) if slx is not None else None
        if not self.close_file():
            return False  # (cancelado: queda el archivo de antes)
        try:
            audio = Audio(path)
            if not Output.supports(audio.rate):
                # The sound card does not play that sample rate: decode again, at its own.
                rate = Output.default_rate()
                audio.close()
                audio = Audio(path, rate=rate)
            self.player.load(audio)
        except AudioError as error:
            QMessageBox.warning(self, APP, tr("Cannot read {name} as audio:\n{error}", name=path.name, error=error))
            return False
        except Exception as error:  # noqa: BLE001 (la tarjeta de sonido, sobre todo: PortAudio)
            self.player.unload()
            QMessageBox.warning(self, APP, tr("Cannot play {name}:\n{error}", name=path.name, error=error))
            return False
        self.audio = audio
        self._slx = self._keep_opened_sidecar(audio.path, slx) if slx is not None and given is not None else None
        self.wave.set_audio(audio)
        self.selection = None
        self.wave.set_selection(None)
        # Lo que se guardó de este archivo: su XML, si lo hay (va con el archivo, aunque se mueva); si no, lo de
        # bookmarks.json.
        kept = given or self._read_sidecar(path)
        self.bookmarks = kept.bookmarks if kept else self.store.bookmarks(path)
        self._show_bookmarks()
        self.loops = kept.loops if kept else self.store.loops(path)
        self._show_loops()
        self.pitch_track = kept.pitch if kept else None  # (la altura seguida va solo en el .slx)
        self.wave.set_pitch_track(self.pitch_track, self.tone.a4)
        # Cada archivo empieza con lo de siempre, y luego con lo que se guardó de él (no con lo del anterior).
        self._reset_file_settings()
        self._apply_file_settings(kept.settings if kept else self.store.settings(path))
        # Sigue donde se dejó, cuando el archivo esté decodificado hasta allí (_tick).
        self._resume = kept.position if kept else self.store.position(path)
        self._saved = self._snapshot()  # (lo de ahora es lo guardado: los cambios se cuentan desde aquí)
        self.setWindowTitle(f"{path.name} — {APP}")
        if imported:
            # Lo de Transcribe! es un cambio: se guarda ya, o se pregunta al cerrar, como los demás.
            self._saved = ""
            if self._saving() == "always":
                self._save_all()
            self._show_title()
        self.settings.setValue("folder", str(path.parent))
        self._remember(path)
        self._update_enabled()
        if imported:
            self.statusBar().showMessage(tr("Imported from Transcribe!: {marks} bookmarks, {loops} loops; reading "
                                            "{name}…", marks=len(self.bookmarks), loops=len(self.loops),
                                            name=path.name))
        else:
            self.statusBar().showMessage(tr("Reading {name}…", name=path.name))
        return True

    def open_at_start(self, path: str | None = None) -> None:
        """The file to open when the program starts: PATH, or else the last one opened, if Settings > Reopen the
        last file when starting is on and it is still there (it goes on where it was left)."""
        if path:
            self.open_file(path)
            return
        if not self.a_reopen.isChecked():
            return
        recent = self.settings.value("recent", [], type=list)
        if recent and Path(recent[0]).is_file():
            self.open_file(recent[0])

    def _set_ask_save(self, on: bool) -> None:
        self.settings.setValue("ask_save", on)
        if not on and self.audio is not None and self._changed():
            self._save_all()  # (sin preguntar, todo se guarda como se hace: también lo pendiente)
        self._show_title()

    def _snapshot(self) -> str:
        # Lo que se guarda de un archivo, salvo la posición (moverla no es un cambio que haya que preguntar).
        marks = [(round(b.time, 3), b.label, b.first_beat) for b in self.bookmarks]
        loops = [(round(x.start, 3), round(x.end, 3), x.label) for x in self.loops]
        track = self.pitch_track
        heights = ([round(track.start, 3), round(track.end, 3), [(round(n.start, 3), round(n.hz, 3))
                                                                  for n in track.notes]] if track else None)
        return json.dumps([self._file_settings(), marks, loops, heights], sort_keys=True, default=str)

    def _changed(self) -> bool:
        """Whether the file open has changes not saved yet (only while Ask to save is on: else all is saved as
        it is done)."""
        return self.audio is not None and self._saving() == "ask" and self._snapshot() != self._saved

    def _saving(self) -> str:
        """How the changes of the file open are saved: "ask" (on closing it), "always" (as they are made) or
        "never"; the file's own choice first, else Settings > Ask to save before closing a file."""
        own = self.store.saving(self.audio.path) if self.audio is not None else ""
        return own or ("ask" if self.a_ask_save.isChecked() else "always")

    def _show_title(self) -> None:
        if self.audio is None:
            self.setWindowTitle(APP)
            return
        mark = "• " if self._changed() else ""  # (cambios sin guardar)
        never = " " + tr("(changes not saved)") if self._saving() == "never" else ""
        title = f"{mark}{self.audio.path.name}{never} — {APP}"
        if self.windowTitle() != title:
            self.setWindowTitle(title)

    def _save_all(self, asked: bool = False) -> None:
        """Save what there is of the file open: in bookmarks.json and in its .slx (ASKED: also with Not
        saved, beside the recording)."""
        if self.audio is None:
            return
        path = self.audio.path
        self.store.set_bookmarks(path, self.bookmarks)
        self.store.set_loops(path, self.loops)
        self.store.set_settings(path, self._file_settings())
        self.store.set_position(path, self._position_to_keep())
        self._write_sidecar(asked)
        self._saved = self._snapshot()
        self._show_title()

    def _choose_recording(self, slx: Path, choices: list[Path]) -> Path | None:
        """Ask which of CHOICES (beside SLX, and where SLX says) to open; None if cancelled."""
        box = QMessageBox(QMessageBox.Icon.Question, APP,
                          tr("There are two recordings for {name}. Which one should be opened?", name=slx.name),
                          parent=self)
        box.setInformativeText(tr("Beside the .slx: {path}", path=choices[0]) + "\n"
                               + tr("Where the .slx says: {path}", path=choices[1]))
        buttons = [box.addButton(tr("Beside the .slx"), QMessageBox.ButtonRole.AcceptRole),
                   box.addButton(tr("Where the .slx says"), QMessageBox.ButtonRole.AcceptRole)]
        buttons[0].setToolTip(str(choices[0]))
        buttons[1].setToolTip(str(choices[1]))
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(buttons[0])
        box.exec()
        clicked = box.clickedButton()
        return choices[buttons.index(clicked)] if clicked in buttons else None

    def _ask_save(self, name: str) -> str:
        """Ask whether to save the changes of NAME: "save", "discard", "cancel", or, from the arrow of Save,
        "always_file" (always save this recording's), "always_all" (all recordings') or "never_file"."""
        dialog = SaveDialog(name, self)
        dialog.exec()
        return dialog.answer

    def _set_file_saving(self, saving: str) -> None:
        """How the changes of the recording open are saved, its own choice: "always", "never", or "" (as for all
        recordings, Settings > Ask to save before closing a file)."""
        if self.audio is None:
            return
        self.store.set_saving(self.audio.path, saving)
        if self._saving() == "always" and self._snapshot() != self._saved:
            self._save_all()  # (lo pendiente, ahora: en adelante se guarda al hacerlo)
        self._show_file_saving()
        self._show_title()

    def _show_file_saving(self) -> None:
        own = self.store.saving(self.audio.path) if self.audio is not None else ""
        self.a_file_saving[own].setChecked(True)
        self.file_saving_menu.setEnabled(self.audio is not None)

    def _set_reopen(self, on: bool) -> None:
        self.settings.setValue("reopen", on)

    def close_file(self) -> bool:
        """Close the file open, saving what there is of it; with Ask to save on and changes, after asking.
        False if the user cancelled (the file stays open)."""
        if self.audio is None:
            return True
        path = self.audio.path
        if self._changed():
            answer = self._ask_save(path.name)
            if answer == "cancel":
                return False
            if answer == "always_file":
                self.store.set_saving(path, "always")  # (esta grabación: en adelante, sin preguntar)
            elif answer == "always_all":
                self.a_ask_save.setChecked(False)  # (todas: Configuración > Preguntar antes de cerrar, apagado)
            elif answer == "never_file":
                self.store.set_saving(path, "never")
            if answer in ("save", "always_file", "always_all"):
                self._save_all()
            else:
                self.store.set_position(path, self._position_to_keep())  # (lo demás, como estaba)
        elif self._saving() == "never":
            self.store.set_position(path, self._position_to_keep())  # (sus cambios no se guardan)
        else:
            self._save_all()
        audio = self.audio
        self.set_tone(on=False)
        self.found = None
        self._stop_tracking()
        self.pitch_track = None
        self.notes_panel.spectrum.clear()
        self.player.unload()
        audio.close()
        self.b_tap.setText(tr("Tap"))
        self.audio = None
        self._slx = None
        self.bookmarks = []
        self.loops = []
        self._show_loops()
        self._resume = 0.0
        self._return_to = self._paused_at = None
        self._pending_selection = None
        self.wave.set_audio(None)
        self.show_start()  # (sin archivo: las grabaciones recientes)
        self.time_label.setText("0:00.0 / 0:00.0")
        self.selection = None
        self.wave.set_selection(None)
        self._show_bookmarks()
        self.setWindowTitle(APP)
        self.statusBar().clearMessage()
        self._update_enabled()
        return True

    def _file_settings(self) -> dict:
        """How the file is played, to have it so again the next time: only what is not the usual."""
        player = self.player
        kept: dict = {}
        if player.speed != 1.0:
            kept["speed"] = player.speed
        if player.pitch:
            kept["pitch"] = player.pitch
        if player.formants:
            kept["formants"] = True
        if player.hearing != ("both", "none"):
            kept["hearing"] = list(player.hearing)
        if not equalizer.is_flat(self.eq_gains):
            kept["eq"] = list(self.eq_gains)
            if not self.eq_on:
                kept["eq_on"] = False
        selection = self.selection or (self._pending_selection[0] if self._pending_selection else None)
        if selection:
            kept["selection"] = [round(selection[0], 3), round(selection[1], 3)]
            repeat = self.a_repeat.isChecked() if self.selection else self._pending_selection[1]
            if repeat:
                kept["repeat"] = True
        elif self.a_repeat.isChecked():
            kept["repeat"] = True  # (sin selección: el archivo entero)
        if self.volume.value() != 100:
            kept["volume"] = self.volume.value()
        if self.count.on or self.first_beat() is not None:
            # (el tempo y el desfase de la cuenta son de cada pieza; con un primer pulso, aunque esté apagada)
            kept["countin"] = {"bpm": self.count.bpm, "offset": self.count.offset, "on": self.count.on}
        return kept

    def _reset_file_settings(self) -> None:
        """What belongs to each piece back to the usual: speed 1×, the recording's pitch, the formants off, both
        channels without a filter, the count-in off, at 100 BPM, without offset, and the volume at 100%; the
        count-in's clicks, the user's, stay."""
        if self.stretching:
            self.set_speed(1.0)
            self.set_pitch(0.0)
            self.a_formants.setChecked(False)
        else:
            self.set_speed(self.player.speed)
        self.set_hearing("both", "none")
        self.b_tap.setText(tr("Tap"))  # (el tempo marcado era del archivo anterior)
        self.set_eq(equalizer.FLAT, True)
        self.a_repeat.setChecked(False)
        default = CountIn()
        self.count.bpm, self.count.offset = default.bpm, default.offset
        self.a_count.setChecked(False)  # (un archivo con la cuenta guardada encendida la recibe luego)
        self.volume.setValue(100)
        self.count.save(self.settings)
        self._update_count_tip()

    def _apply_file_settings(self, kept: dict) -> None:
        """Play the file as it was played the last time (KEPT, from _file_settings); nothing kept, nothing
        changes."""
        if not kept:
            return
        try:
            if self.stretching:
                self.set_speed(float(kept.get("speed", 1.0)))
                self.set_pitch(float(kept.get("pitch", 0.0)))
                self.a_formants.setChecked(bool(kept.get("formants", False)))
            self.set_eq(kept.get("eq", equalizer.FLAT), bool(kept.get("eq_on", True)))
            channels, filter_ = kept.get("hearing", ("both", "none"))
            self.set_hearing(channels if channels in CHANNELS else "both", filter_ if filter_ in FILTERS else "none")
            selection = kept.get("selection")
            if selection:
                start, end = sorted(float(x) for x in selection)
                # (se elige cuando el archivo esté leído hasta su final: _tick)
                self._pending_selection = ((start, end), bool(kept.get("repeat", False)))
            elif kept.get("repeat"):
                self.a_repeat.setChecked(True)  # (el archivo entero)
            if "volume" in kept:
                volume = int(min(OLD_MAX_VOLUME, max(0, int(kept["volume"]))))
                if volume > NORMAL_VOLUME:
                    # (de una versión 1.3, más fuerte que la grabación: con el refuerzo, lo que suena casi igual)
                    self.boost.setChecked(True)
                    volume = min(NORMAL_VOLUME, round(volume / math.sqrt(self.boost_factor)))
                self.volume.setValue(volume)
            countin = kept.get("countin")
            if isinstance(countin, dict):
                self.count.bpm = int(min(MAX_BPM, max(MIN_BPM, int(countin.get("bpm", self.count.bpm)))))
                self.count.offset = min(MAX_OFFSET, max(-MAX_OFFSET, float(countin.get("offset", 0.0))))
                self.a_count.setChecked(bool(countin.get("on", True)))
                self.count.save(self.settings)
                self._update_count_tip()
        except (TypeError, ValueError):
            pass  # (lo guardado no se entiende: queda lo que había)

    # --- el XML de cada archivo (sidecar.py)

    def _sidecar_place(self) -> tuple[bool, Path | None]:
        """(whether the XML files are written, the folder where: None beside each audio file)."""
        mode = self.settings.value("sidecar/mode", "beside")
        if mode == "off":
            return False, None
        folder = self.settings.value("sidecar/folder", "")
        if mode == "folder" and folder:
            return True, Path(folder)
        return True, None

    def _read_sidecar(self, path: Path) -> sidecar.FileState | None:
        on, folder = self._sidecar_place()
        return sidecar.load(path, folder) if on else None

    def _write_sidecar(self, asked: bool = False) -> Path | None:
        """Write the .slx of the file open, where the settings say; ASKED (File > Save the .slx), also when they
        say Not saved, then beside the recording. Its path, or None."""
        on, folder = self._sidecar_place()
        if (not on and not asked) or self.audio is None:
            return None
        state = sidecar.FileState(self._position_to_keep(), self._file_settings(), list(self.bookmarks),
                                  list(self.loops), self.pitch_track)
        try:
            return sidecar.save(self.audio.path, state, folder, self._slx)
        except OSError as error:
            # (una carpeta de solo lectura, un disco lleno: bookmarks.json lo guarda de todos modos)
            self.statusBar().showMessage(tr("Cannot write the settings file of {name}: {error}",
                                            name=self.audio.path.name, error=error.strerror or error), 8000)
            return None

    def save_sidecar(self) -> None:
        """File > Save the .slx: save all now (bookmarks.json and the .slx), without closing the file."""
        if self.audio is None:
            return
        self._save_all(asked=True)
        path = self._slx or sidecar.find(self.audio.path, self._sidecar_place()[1])
        if path is not None:
            self.statusBar().showMessage(tr("Saved {path}", path=str(path)), 5000)

    def _find_recording(self, slx: Path) -> Path | None:
        """The .slx at SLX names a recording that is neither where it says nor beside it: say so, and let the
        user look for it. The file chosen, or None (cancelled)."""
        where, name = sidecar.named(slx) or ("", "")
        box = QMessageBox(QMessageBox.Icon.Warning, APP, tr("Cannot find the recording of {name}.", name=slx.name),
                          parent=self)
        if where:
            box.setInformativeText(tr("It was at {path}. Find it?", path=where))
        find = box.addButton(tr("&Find the recording…"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(find)
        box.exec()
        if box.clickedButton() is not find:
            return None
        patterns = " ".join(f"*.{e}" for e in EXTENSIONS)
        # (empieza junto al .slx, con el nombre que tenía la grabación)
        start = str(slx.parent / name) if name else str(slx.parent)
        chosen, _ = QFileDialog.getOpenFileName(self, tr("Find the recording of {name}", name=slx.name), start,
                                                f"{tr('Audio and video files')} ({patterns});;{tr('All files')} (*)")
        return Path(chosen) if chosen else None

    def _opened_sidecar(self, audio: Path) -> Path | None:
        """The .slx with another name that was opened for AUDIO before, if it is still there and still of it."""
        opened = json.loads(self.settings.value("sidecar/opened", "{}") or "{}")
        slx = opened.get(str(audio.resolve()))
        if not slx or not Path(slx).is_file():
            return None
        named = sidecar.named(Path(slx))
        return Path(slx) if named is not None and named[0] == str(audio.resolve()) else None

    def _keep_opened_sidecar(self, audio: Path, slx: Path) -> Path | None:
        """Remember SLX as the .slx of AUDIO, if it is not the one it would have by its name; that one, or None."""
        audio = audio.resolve()
        opened = json.loads(self.settings.value("sidecar/opened", "{}") or "{}")
        own = sidecar.find(audio, self._sidecar_place()[1])
        if own is not None and own.resolve() == slx.resolve():
            opened.pop(str(audio), None)  # (es el suyo: no hace falta recordarlo)
            kept = None
        else:
            opened[str(audio)] = str(slx.resolve())
            kept = slx.resolve()
        self.settings.setValue("sidecar/opened", json.dumps(opened, ensure_ascii=False))
        return kept

    def _sidecar_chosen(self, mode: str) -> None:
        if mode == "folder":
            start = self.settings.value("sidecar/folder", "") or str(Path.home())
            folder = QFileDialog.getExistingDirectory(self, tr("The folder of the settings files"), start)
            if not folder:
                self._show_sidecar_choice()  # (cancelado: queda lo de antes)
                return
            self.settings.setValue("sidecar/folder", folder)
        self.settings.setValue("sidecar/mode", mode)
        self._show_sidecar_choice()

    def _show_sidecar_choice(self) -> None:
        on, folder = self._sidecar_place()
        mode = "off" if not on else ("folder" if folder else "beside")
        self.a_sidecar[mode].setChecked(True)
        if folder:
            self.a_sidecar["folder"].setText(tr("In a &folder ({folder})…", folder=str(folder)))
        else:
            self.a_sidecar["folder"].setText(tr("In a &folder…"))

    def _position_to_keep(self) -> float:
        # At the end, or nearly, the next time starts from the beginning.
        position = self.player.position
        if self.audio and self.audio.done and position >= self.audio.duration - 1.0:
            return 0.0
        return position

    def _remember(self, path: Path) -> None:
        recent = [p for p in self.settings.value("recent", [], type=list) if p != str(path)]
        self.settings.setValue("recent", [str(path)] + recent[: RECENT - 1])

    def show_start(self) -> None:
        """Without a file: the recordings opened last, on the waveform, each with its small waveform."""
        recent = self.settings.value("recent", [], type=list)
        self.wave.set_recent([(p, thumbnail(p)) for p in recent])

    def _fill_recent(self) -> None:
        self.recent_menu.clear()
        recent = self.settings.value("recent", [], type=list)
        for p in recent:
            action = self.recent_menu.addAction(Path(p).name)
            action.setToolTip(p)
            action.setEnabled(Path(p).is_file())
            action.triggered.connect(lambda _=False, p=p: self.open_file(p))
        if not recent:
            self.recent_menu.addAction(tr("(none)")).setEnabled(False)

    # --- reproducción

    def toggle(self) -> None:
        """Play from the position; or pause, and go back to where playing started, to hear the passage again
        (Continue from the pause goes on from where it was paused); with Play from the last pause, play goes on
        from the pause, and pausing again goes back to where playing first started."""
        if not self.audio:
            return
        if self.player.playing:
            self._pause()
        elif self.a_from_pause.isChecked() and self._paused_at is not None:
            self.continue_playing()
            return
        else:
            self._play()
            self._return_to = self.player.position  # (después de play: al final, vuelve a empezar desde 0)
        self._update_play_button()

    def continue_playing(self) -> None:
        """Play from where the last pause was, as a pause without going back would have left it; pausing
        then goes back to where playing first started, as before."""
        if not self.audio or self.player.playing:
            return
        if self._paused_at is None:
            self.toggle()
            return
        start = self._return_to
        self.player.seek(min(self._paused_at, self.audio.duration))
        self._play()
        self._return_to = start if start is not None else self.player.position
        self._update_play_button()

    def _play(self) -> None:
        if self.count.on:
            self.player.play(self.count.beats, self.count.tempo(self.player.speed), self.count_offset())
        else:
            self.player.play()

    def _pause(self) -> None:
        self.player.pause()
        self._paused_at = self.player.position
        back = self._return_point()
        if back is not None:
            self.player.seek(back)
            when = {"time": clock(self._paused_at, tenths=True), "start": clock(back, tenths=True)}
            if self.a_from_pause.isChecked():
                text = tr("Paused at {time}; back to {start} (Space continues from the pause)", **when)
            else:
                text = tr("Paused at {time}; back to {start} (Shift+Space continues from the pause)", **when)
            self.statusBar().showMessage(text, 4000)
        self._tick()

    def _return_point(self) -> float | None:
        # Adonde vuelve la posición: donde empezó a tocar; con una selección que se repite, dentro de ella.
        back = self._return_to
        loop = self.player.loop
        if back is not None and loop and not loop[0] <= back < loop[1]:
            back = loop[0]
        return back

    # --- la cuenta previa y la selección repetida

    def _set_count_on(self, on: bool) -> None:
        self.count.on = on
        self.count.save(self.settings)
        if "a_count_settings" in vars(self):
            # (al armar las acciones, la cuenta guardada encendida llega aquí antes que las demás; _connect lo dice)
            self._update_count_tip()

    def count_settings(self) -> None:
        beat = self.first_beat()
        dialog = CountInDialog(self.count, self.player.speed, self, beat.time if beat else None)
        if dialog.exec():
            self.count = dialog.value()
            self.count.save(self.settings)
            self.a_count.setChecked(self.count.on)
            self._update_count_tip()

    def _fill_clicks_menu(self) -> None:
        # Cuántos golpes da la cuenta previa; el de ahora, marcado (también si se eligió otro en el diálogo).
        menu = self.clicks_menu
        menu.clear()
        group = QActionGroup(menu)
        for beats in sorted(set(COUNT_CHOICES) | {self.count.beats}):
            action = menu.addAction(str(beats))
            action.setCheckable(True)
            action.setChecked(beats == self.count.beats)
            action.triggered.connect(lambda _=False, n=beats: self.set_count_beats(n))
            group.addAction(action)

    def set_count_beats(self, beats: int) -> None:
        """How many clicks the count-in gives (1 to 16; 4 at first)."""
        self.count.beats = min(MAX_BEATS, max(1, int(beats)))
        self.count.save(self.settings)
        self._update_count_tip()

    def tap_tempo(self) -> None:
        """A tap with the beat of the music: after a few, the tempo of the count-in. What is tapped is the tempo
        heard; with the count-in following the speed, the recording's own is kept (tapped / speed)."""
        heard = self.tapper.tap()
        if heard is None:
            self.b_tap.setText("…")
            self.statusBar().showMessage(tr("Tap again, with the beat…"), 3000)
            return
        self.b_tap.setText(tr("{bpm} BPM", bpm=round(heard)))
        speed = self.player.speed
        self.count.bpm = recording_tempo(heard, speed, self.count.follow)
        self.count.save(self.settings)
        self._update_count_tip()
        taps = self.tapper.taps
        if self.count.follow and speed != 1.0:
            message = tr("Tempo: {heard} BPM heard at {speed}×, {bpm} BPM in the recording ({taps} taps)",
                         heard=round(heard), speed=number(speed), bpm=self.count.bpm, taps=taps)
        else:
            message = tr("Tempo: {bpm} BPM ({taps} taps)", bpm=self.count.bpm, taps=taps)
        self.statusBar().showMessage(message, 4000)

    def first_beat(self) -> Bookmark | None:
        """The bookmark of the recording's first beat, if the file has one."""
        return next((mark for mark in self.bookmarks if mark.first_beat), None)

    def count_offset(self) -> float:
        """How far (seconds of the recording) the recording comes in after the beat that follows the count,
        playing from the position: with a first beat, on the nearest beat of its grid (grid_offset); without
        one, the offset of the count-in's settings."""
        beat = self.first_beat()
        if beat is None or self.audio is None:
            return self.count.offset
        earliest = max_earlier(self.audio.rate, self.count.tempo(self.player.speed))
        return grid_offset(self.player.position, beat.time, self.count.bpm, self.player.speed, earliest)

    def set_first_beat(self, seconds: float | None) -> None:
        """The recording's first beat at SECONDS (None: at the position), a bookmark of its own that is kept
        with the others: the count-in then brings the recording in on the beats from there, at its tempo,
        wherever it is played from. There is one: the one there was moves. The count-in is turned on."""
        if not self.audio:
            return
        here = self.player.position if seconds is None else seconds
        here = round(min(max(0.0, here), self.audio.duration), 3)
        old = self.first_beat()
        near = next((m for m in self.bookmarks if not m.first_beat and abs(m.time - here) < 0.05), None)
        if near is not None:
            # (un marcador que ya está allí se vuelve el primer pulso, con su nombre)
            if old is not None:
                self.bookmarks.remove(old)
            near.first_beat = True
            near.label = near.label or (old.label if old else tr("First beat"))
            mark = near
        elif old is not None:
            old.time = here
            mark = old
        else:
            mark = Bookmark(here, tr("First beat"), first_beat=True)
            self.bookmarks.append(mark)
        self.bookmarks.sort(key=lambda b: b.time)
        self._save_bookmarks()
        self._show_bookmarks(self.bookmarks.index(mark))
        self.a_count.setChecked(True)
        self.count.save(self.settings)
        self._update_count_tip()
        self.statusBar().showMessage(tr("Count-in: the first beat at {time}; the recording comes in on its beats, "
                                        "at {bpm} BPM.", time=clock(here, tenths=True), bpm=self.count.bpm), 8000)

    def remove_first_beat(self) -> None:
        """Remove the bookmark of the first beat: the count-in goes back to the offset of its settings."""
        mark = self.first_beat()
        if mark is not None:
            self.remove_bookmark(self.bookmarks.index(mark))

    def _update_count_tip(self) -> None:
        # Lo que la cuenta hace ahora: la barra de estado lo dice al pasar sobre sus acciones, en el menú.
        count = self.count
        if count.follow:
            what = tr("{beats} clicks at {bpm} BPM, following the speed", beats=count.beats, bpm=count.bpm)
        else:
            what = tr("{beats} clicks at {bpm} BPM", beats=count.beats, bpm=count.bpm)
        beat = self.first_beat()
        if beat is not None:
            what += tr("; on the beats of the first beat ({time})", time=clock(beat.time, tenths=True))
        elif count.offset:
            signed = ("+" if count.offset > 0 else "−") + number(abs(count.offset))
            what += tr("; the recording {offset} s off the beat", offset=signed)
        # Ir al principio va al primer pulso con la cuenta encendida: el botón y el menú lo dicen.
        if self.count.on and beat is not None:
            start = tr("Go to the first beat, {time} (Home): the count-in is on",
                       time=clock(beat.time, tenths=True))
        else:
            start = tr("Go to the start (Home)")
        self.b_start.setToolTip(start)
        self.a_start.setStatusTip(start)
        tip = tr("Count in before playing (C): {what}.", what=what)
        for action in (self.a_count, self.a_count_settings):
            action.setStatusTip(tip)

    def set_selection(self, selection: tuple[float, float] | None) -> None:
        """The selection (start and end, in seconds), or none; it is repeated if Repeat is on."""
        if selection is not None:
            start, end = sorted(selection)
            limit = self.audio.duration if self.audio else 0.0
            start, end = max(0.0, start), min(end, limit)
            selection = (start, end) if end - start >= MIN_LOOP else None
        if selection != self.selection:
            self.found = None
            self._update_notes_enabled()
        self.selection = selection
        self.wave.set_selection(selection, self.a_repeat.isChecked())
        self._apply_loop()
        self._update_loop_saving()
        if selection:
            self.statusBar().showMessage(tr("Selection: {start} – {end}", start=clock(selection[0], tenths=True),
                                            end=clock(selection[1], tenths=True)), 4000)

    def mark_selection(self, start: bool) -> None:
        """The start (or the end) of the selection at the position; the other end stays, or is the file's."""
        if not self.audio:
            return
        here = self.player.position
        old = self.selection or (0.0, self.audio.duration)
        self.set_selection((here, old[1]) if start else (old[0], here))

    def select_all(self) -> None:
        """The whole file as the selection."""
        if self.audio:
            self.set_selection((0.0, self.audio.duration))

    def _set_repeat(self, on: bool) -> None:
        self.wave.set_selection(self.selection, on)
        self._apply_loop()
        if on and not self.selection:
            self.statusBar().showMessage(tr("Repeating the whole file (to repeat only a part, select it: drag "
                                            "on the waveform, or I and O)"), 6000)

    def _apply_loop(self) -> None:
        if self.audio:
            loop = None
            if self.a_repeat.isChecked():
                # Sin selección, el archivo entero, una vez leído (antes, su final no se sabe: _tick lo pone luego).
                whole = (0.0, self.audio.duration) if self.audio.done else None
                loop = self.selection or whole
            if loop != self.player.loop:
                self.player.set_loop(loop)

    def stop(self) -> None:
        self.player.stop()
        self._return_to = self._paused_at = None
        self._update_play_button()

    def seek(self, seconds: float) -> None:
        if self.audio:
            self.player.seek(seconds)
            self._resume = 0.0
            if self.player.playing:
                self._return_to = self.player.position  # (llevada a otro lugar mientras suena: desde allí)
            elif self.a_from_pause.isChecked() and self._paused_at is not None:
                # Moved by hand while paused: Play/Pause plays from there, not from the old pause.
                self._paused_at = None
                self._update_play_button()
            self._tick()

    def jump(self, seconds: float) -> None:
        if self.audio:
            self.seek(max(0.0, self.player.position + seconds))

    def start_point(self) -> float:
        """Where Go to the start goes: with the count-in on, the first beat, if the file has one (so that the
        count-in brings the recording in on it); else the beginning of the file."""
        beat = self.first_beat()
        return beat.time if self.count.on and beat is not None else 0.0

    def go_start(self) -> None:
        if self.audio:
            self.seek(self.start_point())

    def go_end(self) -> None:
        if self.audio:
            self.seek(self.audio.duration)

    def set_speed(self, speed: float, shown: bool = False) -> None:
        # (SHOWN: cambiada desde el teclado o el menú, se muestra grande un momento sobre la forma de onda)
        speed = min(MAX_SPEED, max(MIN_SPEED, round(float(speed), 2)))
        self.player.speed = speed
        # The knob is brought in line without calling this again.
        self.speed_knob.blockSignals(True)
        self.speed_knob.setValue(round(speed * 100))
        self.speed_knob.blockSignals(False)
        self.b_normal.setEnabled(speed != 1.0)
        if shown and self.audio is not None:
            self.wave.show_value(f"{round(speed * 100)}%")

    def speed_presets(self) -> list[int]:
        """The speeds of the button Speeds, in percent."""
        return parse_speeds(str(self.settings.value("speed/presets", ""))) or list(SPEED_PRESETS)

    def _fill_speed_menu(self) -> None:
        # Las velocidades, con la de ahora marcada si está entre ellas; y cómo cambiarlas.
        menu = self.speed_menu
        menu.clear()
        now = round(self.player.speed * 100)
        for percent in self.speed_presets():
            action = menu.addAction(f"{percent}%")
            action.setCheckable(True)
            action.setChecked(percent == now)
            action.setEnabled(self.stretching or percent == 100)
            action.triggered.connect(lambda _=False, p=percent: self.set_speed(p / 100, shown=True))
        menu.addSeparator()
        menu.addAction(tr("&Edit the speeds…"), self.edit_speed_presets)
        menu.addAction(tr("&Restore the usual speeds"), self.restore_speed_presets)

    def edit_speed_presets(self) -> None:
        current = ", ".join(str(p) for p in self.speed_presets())
        text, ok = QInputDialog.getText(self, tr("Speeds"), tr("The speeds, in percent, separated by commas "
                                                               "(from 25 to 300):"), text=current)
        if not ok:
            return
        speeds = parse_speeds(text)
        if speeds is None:
            QMessageBox.warning(self, tr("Speeds"), tr("Write whole numbers from 25 to 300, separated by commas: "
                                                       "50, 75, 100, 125."))
            return
        self.settings.setValue("speed/presets", ", ".join(str(p) for p in speeds))
        self.speed_knob.detents = tuple(self.speed_presets())

    def restore_speed_presets(self) -> None:
        self.settings.remove("speed/presets")
        self.speed_knob.detents = tuple(self.speed_presets())

    def change_speed(self, delta: float) -> None:
        if self.stretching:
            self.set_speed(self.player.speed + delta, shown=True)

    def set_pitch(self, semitones: float, shown: bool = False) -> None:
        """Move the pitch SEMITONES up (or down, below 0) from that of the recording; SHOWN (from the keyboard),
        also large on the waveform for a moment."""
        if not self.stretching:
            return
        self.player.pitch = semitones
        self._show_pitch(self.player.pitch)
        self.b_pitch.setEnabled(self.player.pitch != 0.0)
        self._update_formants()
        if shown and self.audio is not None:
            self.wave.show_value(f"{self.semitone_dial.text()}  {self.cent_dial.text()}")

    def _pitch_moved(self, _value: int = 0) -> None:
        # Una barra o una casilla de la altura: los semitonos más los cents.
        self.set_pitch(self.semitone_dial.value() + self.cent_dial.value() / 100)

    def _show_pitch(self, pitch: float) -> None:
        """The pitch in the bars and boxes, as semitones and cents: as they are, if they already say it (so that
        the semitones do not jump while the cents move); else with the cents they have, if they fit; else with
        the nearest semitone."""
        semitones, cents = split_pitch(pitch, self.cent_dial.value())
        if abs(self.semitone_dial.value() + self.cent_dial.value() / 100 - pitch) < 0.005:
            semitones, cents = self.semitone_dial.value(), self.cent_dial.value()
        for dial, value in ((self.semitone_dial, semitones), (self.cent_dial, cents)):
            dial.blockSignals(True)
            dial.setValue(value)
            dial.blockSignals(False)
            dial.update()  # (su valor, escrito dentro: valueChanged estaba bloqueada)

    def set_quality(self, quality: str) -> None:
        """Stretch the sound with QUALITY: "high" (R3), "light" (R3 with a short window, half the processor) or
        "r2" (the older engine, with crisp attacks). It changes while it plays; exports always use "high"."""
        self.player.quality = quality
        self.a_qualities[quality].setChecked(True)
        self.settings.setValue("quality", quality)

    def _update_formants(self) -> None:
        # Los formantes solo cuentan cuando la altura se movió: si no, la acción está en gris (y guarda su estado).
        moved = self.stretching and self.player.pitch != 0.0
        self.a_formants.setEnabled(moved)

    def set_formants(self, on: bool) -> None:
        """Keep the formants when the pitch moves: a voice or an instrument keeps its timbre, instead of
        sounding smaller (higher) or bigger (lower)."""
        self.player.formants = on
        self.settings.setValue("formants", on)

    def set_hearing(self, channels: str, filter_: str) -> None:
        """Hear CHANNELS (both, left, right, mono, no_centre) through FILTER (none, bass, no_bass)."""
        if self.audio is not None and self.audio.channels == 1:
            channels = "both"  # (un archivo mono no tiene lados)
        self.player.hearing = (channels, filter_)
        self.a_channels[channels].setChecked(True)
        self.a_filters[filter_].setChecked(True)
        self.settings.setValue("hearing/channels", channels)
        self.settings.setValue("hearing/filter", filter_)
        self.sound_panel.show_hearing(channels, filter_, self.audio is None or self.audio.channels == 2)

    def _hearing_chosen(self) -> None:
        channels = next(k for k, a in self.a_channels.items() if a.isChecked())
        filter_ = next(k for k, a in self.a_filters.items() if a.isChecked())
        self.set_hearing(channels, filter_)

    def _update_hearing_choices(self) -> None:
        # Con un archivo mono, los canales no se eligen.
        stereo = self.audio is None or self.audio.channels == 2
        for value, action in self.a_channels.items():
            action.setEnabled(stereo or value == "both")
        self.sound_panel.channels.setEnabled(stereo)

    def change_pitch(self, delta: float) -> None:
        self.set_pitch(self.player.pitch + delta, shown=True)

    def _gain(self, value: int) -> float:
        # A square curve (the steps of the knob sound more even to the ear), times 1.5 with Boost.
        return (value / 100) ** 2 * (self.boost_factor if self.boost.isChecked() else 1.0)

    def _set_volume(self, value: int) -> None:
        self.player.volume = self._gain(value)
        self.settings.setValue("volume", value)
        self._show_volume(value)

    def _show_volume(self, value: int) -> None:
        """The volume knob's tooltip, and Boost's; where Boost makes the sound louder than the recording's, the
        knob draws its value (the same number) and pointer in red."""
        self.boost.setToolTip(tr("Volume boost: the sound times {factor}, louder than the recording (it may "
                                 "distort); the knob keeps its number. Settings > Volume boost changes how much",
                                 factor=number(self.boost_factor)))
        tip = tr("Volume: {percent}%", percent=value)
        if self.boost.isChecked():
            tip += " " + tr("(boosted: the sound times {factor})", factor=number(self.boost_factor))
        if self._gain(value) > 1.0:
            tip += " " + tr("(louder than the recording: it may distort)")
        # (en rojo desde el primer valor que, con el refuerzo, pasa del sonido de la grabación: 82 %)
        self.volume.warn = math.ceil(100 / math.sqrt(self.boost_factor)) - 1 if self.boost.isChecked() else None
        self.volume.setToolTip(tip + "; " + tr("a double click goes back to 100%"))
        self.volume.update()

    def _draw_icons(self) -> None:
        """The program's own icons (glyphs.py), in the colours of the theme now."""
        if not hasattr(self, "b_eq"):
            return  # (un cambio de tema mientras se arma la ventana: luego se dibujan)
        # (los colores de cada botón, que son los que él dibuja: los del tema, salvo que tenga los suyos)
        for button, name in ((self.b_eq, "equalizer"), (self.b_mark, "bookmark"), (self.b_speeds, "speed"),
                             (self.b_repeat, "repeat"), (self.b_start, "start"), (self.b_back, "back"),
                             (self.b_stop, "stop"), (self.b_forward, "forward"), (self.b_end, "end")):
            button.setIcon(glyphs.icon(name, button.palette()))
        # Tocar o pausar, según suene; y el parlante junto al volumen.
        self._play_icons = {False: glyphs.icon("play", self.b_play.palette()),
                            True: glyphs.icon("pause", self.b_play.palette())}
        self.b_play.setIcon(self._play_icons[self.player.playing])
        side = round(20 * getattr(self, "control_scale", 1.0))
        self.speaker.setPixmap(glyphs.icon("volume", self.speaker.palette()).pixmap(QSize(side, side)))

    def changeEvent(self, event) -> None:
        # Otro tema (claro u oscuro): los íconos propios, otra vez en sus colores.
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange,
                            QEvent.Type.StyleChange):
            self._draw_icons()
        super().changeEvent(event)

    CLOCKS = ("elapsed", "remaining", "bars")

    def clock_text(self, position: float, length: float) -> str:
        """The time as the clock shows it now: elapsed, remaining, or bars and beats (with a first beat)."""
        mode = self.settings.value("clock", "elapsed")
        first = self.first_beat()
        if mode == "bars" and first is not None:
            bpm = self.count.bpm if self.count.follow else self.count.bpm / max(self.player.speed, 0.01)
            where = bar_and_beat(position, first.time, bpm, self.count.beats)
            return tr("Bar {bar} · beat {beat}", bar=where[0], beat=where[1]) if where else tr("Bar — · before the first beat")
        if mode == "remaining":
            return f"−{clock(max(0.0, length - position), tenths=True)} / {clock(length, tenths=True)}"
        return f"{clock(position, tenths=True)} / {clock(length, tenths=True)}"

    def switch_clock(self) -> None:
        """Elapsed, remaining, bars and beats (only with a first beat), and again."""
        modes = list(self.CLOCKS) if self.first_beat() is not None else ["elapsed", "remaining"]
        now = self.settings.value("clock", "elapsed")
        following = modes[(modes.index(now) + 1) % len(modes)] if now in modes else modes[0]
        self.settings.setValue("clock", following)
        if self.audio is not None:
            self.time_label.setText(self.clock_text(self.player.position, self.audio.duration))

    def set_compact(self, on: bool) -> None:
        """Compact mode: only the controls and a short waveform, without the side panels and the status bar,
        always on top (beside the score, say); off, the window as it was."""
        on = bool(on)
        if on == (self._normal is not None):
            return
        if on:
            self._normal = (self.saveGeometry(), self.saveState())
            self.dock.hide()
            self.sound_dock.hide()
            self.notes_dock.hide()
            self.statusBar().hide()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            self.show()  # (cambiar las banderas esconde la ventana)
            self.resize(max(640, self.transport.sizeHint().width() + 40),
                        self.menuBar().sizeHint().height() + self.transport.sizeHint().height() + 170)
        else:
            geometry, state = self._normal
            self._normal = None
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
            self.show()
            self.restoreGeometry(geometry)
            self.restoreState(state)
            self.statusBar().show()
        if self.a_compact.isChecked() != on:
            self.a_compact.setChecked(on)

    # --- las notas: la nota de la selección y el tono de referencia

    def _load_tone(self) -> notes.ToneSettings:
        """The reference tone as it was left (always off at first)."""
        default = notes.ToneSettings()
        value = self.settings.value

        def whole(key: str, fallback: int, low: int, high: int) -> int:
            try:
                return min(high, max(low, int(value(f"tone/{key}", fallback))))
            except (TypeError, ValueError):
                return fallback

        chord, timbre = value("tone/chord", default.chord), value("tone/timbre", default.timbre)
        try:
            a4 = float(value("tone/a4", default.a4))
        except (TypeError, ValueError):
            a4 = default.a4
        return notes.ToneSettings(midi=whole("midi", default.midi, 24, 96), cents=whole("cents", 0, -50, 50),
                                  chord=chord if chord in notes.CHORDS else default.chord,
                                  timbre=timbre if timbre in notes.TIMBRES else default.timbre,
                                  volume=whole("volume", default.volume, 0, 100),
                                  a4=a4 if a4 in notes.TUNINGS else default.a4, on=False)

    def set_tone(self, **changes) -> None:
        """Change the reference tone (any field of notes.ToneSettings): it sounds at once, if on, and the panel
        Notes and the menu show it. It sounds only with a file open."""
        from dataclasses import replace

        if "midi" in changes:
            changes["midi"] = min(96, max(24, int(changes["midi"])))
        if changes.get("on") and self.audio is None:
            changes["on"] = False
        tone = replace(self.tone, **changes)
        if tone == self.tone and "on" not in changes:
            return
        self.tone = tone
        self.player.set_tone(tone)
        for key in ("midi", "cents", "chord", "timbre", "volume", "a4"):
            self.settings.setValue(f"tone/{key}", getattr(tone, key))
        if "notes_panel" in vars(self):
            self.notes_panel.show_tone(tone)
        if "a_tone" in vars(self) and self.a_tone.isChecked() != tone.on:
            self.a_tone.blockSignals(True)
            self.a_tone.setChecked(tone.on)
            self.a_tone.blockSignals(False)
        if tone.on and any(k in changes for k in ("midi", "cents", "chord")) and self.audio is not None:
            self.wave.show_value(f"{notes.name(tone.midi)} {notes.cents_text(tone.cents)}".rstrip())

    def set_tuning(self, a4: float) -> None:
        """The frequency of A4 (Hz): for the tone and the names of the notes found."""
        self.set_tone(a4=float(a4))
        if a4 in self.a_tunings:
            self.a_tunings[a4].setChecked(True)
        self.wave.set_pitch_track(self.pitch_track, float(a4))  # (sus notas, con los nombres de esta afinación)
        if self.found is not None:
            self.find_note()  # (los mismos hertz con otros nombres y otros cents)

    def find_note(self) -> None:
        """Find the main note of the selection (or of the two seconds from the position), write it on the
        selection and show it, with its details, in the panel Notes."""
        if self.audio is None:
            return
        start, end = self.selection or (self.player.position, self.player.position + 2.0)
        rate = self.audio.rate
        frames = self.audio.frames(int(start * rate), int(end * rate))
        found = notes.find(frames, rate, self.tone.a4)
        self.found = found
        self._show_spectrum(frames, rate, found)
        where = (f"{clock(start, tenths=True)} – {clock(end, tenths=True)}" if self.selection
                 else clock(start, tenths=True))
        self.notes_panel.show_found(found, where, self.player.pitch, self.tone.a4)
        self.notes_dock.show()
        if self.selection:
            self.wave.note = found.text() if found else tr("No clear note")
            self.wave.update()
        else:
            self.wave.show_value(found.text() if found else tr("No clear note"))
        self._update_notes_enabled()

    def _show_spectrum(self, frames: np.ndarray, rate: int, found: notes.Found | None) -> None:
        # El espectro de lo buscado, en el panel Notas: el promedio de notes.spectrum, con sus picos nombrados.
        panel = self.notes_panel.spectrum
        if len(frames) < notes.MIN_SECONDS * rate:
            panel.clear()
            return
        mag, bin_hz = notes.spectrum(frames, rate)
        if not np.any(mag > 0):
            panel.clear()
            return
        freqs, levels = pitch.spectrum_points(mag, bin_hz)
        named = []
        for hz, _level in pitch.named_peaks(mag, bin_hz):
            midi, cents = notes.nearest(hz, self.tone.a4)
            named.append((hz, f"{notes.name(midi)} {round(cents):+d}"))
        panel.set_data(freqs, levels, named, found.hz if found else 0.0)

    # --- la altura seguida (pitch.py, que viene de py-tuner)

    def track_pitch(self) -> None:
        """Track the pitch of the selection, or of the part in view if there is none, in the background: its curve
        and its notes are drawn over the waveform when it ends. While it runs, the same stops it."""
        if self.audio is None:
            return
        if self._pitch_job is not None:
            self._stop_tracking()
            self.statusBar().showMessage(tr("Pitch tracking stopped"), 3000)
            return
        rate = self.audio.rate
        if self.selection:
            start, end = self.selection
        else:
            start = self.wave.start / rate
            end = min(self.audio.duration, start + self.wave.visible_frames() / rate)
        if end - start < pitch.MIN_NOTE:
            return
        if not self.audio.done and self.audio.decoded < end * rate:
            self.statusBar().showMessage(tr("The file is not read up to there yet"), 4000)
            return
        job = PitchJob(self.audio, start, end, self)
        job.progressed.connect(self._tracking_progress)
        job.finished.connect(self._tracked)
        self._pitch_job = job
        self.a_track_pitch.setText(tr("Stop tracking the &pitch"))
        self._tracking_progress(0.0)
        job.run()

    def _tracking_progress(self, fraction: float) -> None:
        if self._pitch_job is not None:
            self.statusBar().showMessage(tr("Tracking the pitch… {percent}%", percent=round(100 * fraction)))

    def _stop_tracking(self) -> None:
        if self._pitch_job is not None:
            self._pitch_job.cancel()
            self._pitch_job = None
            self.a_track_pitch.setText(tr("Track the &pitch"))

    def _tracked(self, result: tuple) -> None:
        # Lo que dio el seguimiento: si es aún el de este archivo (y no se detuvo), se dibuja y se guarda.
        job, track = result
        if job is not self._pitch_job:
            return
        self._pitch_job = None
        self.a_track_pitch.setText(tr("Track the &pitch"))
        if track is None or job.audio is not self.audio:
            return
        where = f"{clock(track.start, tenths=True)} – {clock(track.end, tenths=True)}"
        if not track.found:
            self.statusBar().showMessage(tr("No clear pitch at {where}", where=where), 6000)
            return
        self.pitch_track = track
        self.wave.set_pitch_track(track, self.tone.a4)
        self.statusBar().showMessage(tr("{count} notes at {where}", count=len(track.notes), where=where), 6000)
        self._pitch_changed()

    def clear_pitch(self) -> None:
        """Notes > Clear the pitch curve: no curve over the waveform (and none in the .slx)."""
        if self.pitch_track is None:
            return
        self.pitch_track = None
        self.wave.set_pitch_track(None)
        self._pitch_changed()

    def _pitch_changed(self) -> None:
        # Como un bucle: se guarda enseguida si así se guarda todo; si no, cuenta como un cambio.
        if self.audio and self._saving() == "always":
            self._write_sidecar()
        self._update_notes_enabled()
        self._show_title()

    def tone_to_found(self) -> None:
        """The reference tone on the note found, as it is heard (the pitch of playback moved too), on."""
        if self.found is None:
            return
        exact = 69 + 12 * math.log2(self.found.hz / self.tone.a4) + self.player.pitch
        midi = round(exact)
        while midi < 24:
            midi += 12
        while midi > 96:
            midi -= 12
        self.set_tone(midi=midi, cents=round((exact - round(exact)) * 100), on=True)

    def _update_notes_enabled(self) -> None:
        loaded = self.audio is not None
        for action in (self.a_find_note, self.a_track_pitch, self.a_tone, self.a_tone_up, self.a_tone_down):
            action.setEnabled(loaded)
        self.a_clear_pitch.setEnabled(loaded and self.pitch_track is not None)
        self.a_tone_found.setEnabled(loaded and self.found is not None)
        panel = self.notes_panel
        for widget in (panel.find_button, panel.on, panel.note, panel.cents, panel.volume, panel.chord,
                       panel.timbre):
            widget.setEnabled(loaded)
        panel.hear_button.setEnabled(loaded and self.found is not None)

    def reset_sound(self) -> None:
        """The recording as it is: speed 100%, its own pitch (the formants off), both channels without a filter,
        the equalizer flat; the volume, which is how loud one listens, stays."""
        if self.stretching:
            self.set_speed(1.0)
            self.set_pitch(0.0)
            self.a_formants.setChecked(False)
        self.set_hearing("both", "none")
        self.set_eq(equalizer.FLAT, True)
        self.statusBar().showMessage(tr("The sound as it is in the recording"), 3000)
        if self.audio is not None:
            self.wave.show_value("100%  0 st")

    def show_equalizer(self) -> None:
        """Show the panel Sound, with the equalizer; the button stays as the equalizer is, on or off."""
        self.eq_panel.show_values(self.eq_gains, self.eq_on)
        self.sound_dock.show()
        self.sound_dock.raise_()
        self._show_eq()

    def set_eq(self, gains, on: bool = True) -> None:
        """The five bands of the equalizer (GAINS, in dB), heard if ON; kept with the file, as how it is heard."""
        self.eq_gains = equalizer.clamp(gains)
        self.eq_on = bool(on)
        self.player.eq = self.eq_gains if self.eq_on else equalizer.FLAT
        self.eq_panel.show_values(self.eq_gains, self.eq_on)
        self._show_eq()
        self._show_title()

    def _show_eq(self) -> None:
        # El botón, encendido mientras el ecualizador cambia el sonido; su etiqueta dice las bandas.
        active = self.eq_on and not equalizer.is_flat(self.eq_gains)
        self.b_eq.setChecked(active)
        values = "  ".join(f"{(f'{b // 1000} kHz' if b >= 1000 else f'{b} Hz')} {g:+d}"
                           for b, g in zip(equalizer.BANDS, self.eq_gains))
        tip = tr("Equalizer (five bands): opens it") + ("\n" + values if active else "")
        if not self.eq_on and not equalizer.is_flat(self.eq_gains):
            tip += "\n" + tr("(turned off)")
        self.b_eq.setToolTip(tip)

    def set_boost_factor(self, factor: float) -> None:
        """How much Boost multiplies the sound (one of BOOSTS); it applies at once if Boost is on."""
        self.boost_factor = factor if factor in BOOSTS else BOOST
        self.settings.setValue("volume_boost_factor", self.boost_factor)
        self.a_boosts[self.boost_factor].setChecked(True)
        self._set_volume(self.volume.value())

    def _set_boost(self, on: bool) -> None:
        """Volume boost: the sound times the factor of Settings > Volume boost, the knob's number as it is."""
        self.settings.setValue("volume_boost", on)
        self._set_volume(self.volume.value())

    def _tick(self) -> None:
        audio = self.audio
        if audio is None:
            return
        self._show_title()
        if self._pending_selection and (audio.done or audio.decoded / audio.rate > self._pending_selection[0][1]):
            selection, repeat = self._pending_selection
            self._pending_selection = None
            self.set_selection(selection)
            self.a_repeat.setChecked(repeat and self.selection is not None)
        if self._resume and (audio.done or audio.decoded / audio.rate > self._resume + 1):
            self.player.seek(min(self._resume, audio.duration))
            self._resume = 0.0
        if self.player.ended:
            self.player.ended = False
            if self._return_point() is not None:
                # (al acabar el archivo, también vuelve adonde empezó a tocar)
                self.player.seek(self._return_point())
                self._paused_at = None
            self._update_play_button()
        position = self.player.position
        self.wave.follow_reading()
        self.wave.set_position(position, self.player.playing)
        if self.view.overview.isVisible():
            self.view.overview.update()  # (la posición, también en la franja del archivo entero)
        counting = self.player.counting()
        self.wave.set_count(counting[0] if counting and counting[0] else None)
        # Con la cuenta previa, y sin sonar, dónde espera el primer pulso de la grabación.
        offset = self.count_offset() if self.count.on and not self.player.playing else 0.0
        beat = position - offset if offset else None
        self.wave.set_first_beat(beat if beat is None or beat >= 0 else None)
        # La última pausa, mientras no suena: desde allí sigue Mayús+Espacio.
        paused = self._paused_at if not self.player.playing else None
        self.wave.set_pause_mark(paused if paused is not None and abs(paused - position) > 0.01 else None)
        self.time_label.setText(self.clock_text(position, audio.duration))
        if self.b_play.property("playing") != self.player.playing:
            self._update_play_button()
        if audio.done and self._announced is not audio:
            self._announced = audio
            if audio.error:
                self.statusBar().showMessage(tr("{name}: read up to {time} ({error})", name=audio.path.name,
                                                time=clock(audio.duration), error=audio.error))
            else:
                self.statusBar().showMessage(self._describe(audio), 0)
            self.wave.viewChanged.emit()
            self._apply_loop()  # (repetir el archivo entero: ahora se sabe dónde termina)
        elif not audio.done and audio.estimated and audio.length:
            share = min(99, int(100 * audio.decoded / audio.length))
            self.statusBar().showMessage(tr("Reading {name}… {percent}%", name=audio.path.name, percent=share))

    def _describe(self, audio: Audio) -> str:
        channels = tr("mono") if audio.channels == 1 else tr("stereo")
        return f"{audio.path.name} · {audio.codec} · {audio.rate} Hz · {channels} · {clock(audio.duration)}"

    def _update_play_button(self) -> None:
        playing = self.player.playing
        self.b_play.setProperty("playing", playing)
        self.a_continue.setEnabled(self.audio is not None and not playing and self._paused_at is not None)
        if not hasattr(self, "_play_icons"):
            self._draw_icons()
        self.b_play.setIcon(self._play_icons[playing])
        if not playing:
            from_pause = self.a_from_pause.isChecked() and self._paused_at is not None
            tip = tr("Play from the last pause (Space)") if from_pause else tr("Play (Space)")
        else:
            tip = tr("Pause and go back to where it started (Space); Shift+Space continues from the pause")
        self.b_play.setToolTip(tip)

    def _update_enabled(self) -> None:
        loaded = self.audio is not None
        self._show_file_saving()
        for widget in (self.b_start, self.b_back, self.b_play, self.b_stop, self.b_forward, self.b_end,
                       self.b_mark, self.b_repeat, self.panel.add_button):
            widget.setEnabled(loaded)
        for action in (self.a_close, self.a_save_slx, self.a_export_audio, self.a_play, self.a_stop, self.a_start, self.a_end, self.a_back,
                       self.a_forward, self.a_back_1, self.a_forward_1, self.a_mark, self.a_prev_mark,
                       self.a_next_mark, self.a_zoom_in, self.a_zoom_out, self.a_fit, self.a_repeat,
                       self.a_sel_start, self.a_sel_end, self.a_sel_clear, self.a_sel_all):
            action.setEnabled(loaded)
        self.a_export.setEnabled(loaded and bool(self.bookmarks))
        self.a_first_beat.setEnabled(loaded)
        self.a_no_first_beat.setEnabled(loaded and self.first_beat() is not None)
        self._update_notes_enabled()
        self._update_loop_saving()
        self._update_hearing_choices()
        self._update_play_button()

    def set_control_size(self, key: str, save: bool = True) -> None:
        """The knobs, the icons and the texts of the buttons under the waveform, as large as KEY says (Normal, as
        they were; Large, 1.15 times; Larger, 1.3 times)."""
        if key not in CONTROL_SIZES:
            key = "normal"
        if save:
            self.settings.setValue("controls/size", key)
        self.a_control_sizes[key].setChecked(True)
        s = self.control_scale = CONTROL_SIZES[key]
        for knob in (self.speed_knob, self.volume, self.semitone_dial, self.cent_dial):
            knob.setFixedSize(round(Knob.SIZE * s), round(Knob.SIZE * s))
        # los íconos, desde su tamaño de siempre
        for button, base in ((self.b_play, PLAY_BIG), (self.b_start, PLAY_ICON), (self.b_back, PLAY_ICON),
                             (self.b_stop, PLAY_ICON), (self.b_forward, PLAY_ICON), (self.b_end, PLAY_ICON),
                             (self.b_mark, 24), (self.b_repeat, 24), (self.b_speeds, 24), (self.b_eq, 24)):
            button.setIconSize(QSize(round(base * s), round(base * s)))
        # los textos de los botones y del refuerzo, desde la letra de la aplicación
        base = QApplication.font()
        for widget in (self.b_normal, self.b_pitch, self.b_tap, self.boost):
            font = QFont(base)
            if base.pointSizeF() > 0:
                font.setPointSizeF(base.pointSizeF() * s)
            widget.setFont(font)
        # (el ancho fijo de Tap, el de su texto más largo, crece con la letra)
        if not hasattr(self, "_tap_width"):
            self._tap_width = self.b_tap.minimumWidth()
        self.b_tap.setFixedWidth(round(self._tap_width * s))
        self._draw_icons()

    def _set_skip(self, seconds: float) -> None:
        self.skip = float(seconds)
        self.settings.setValue("skip", seconds)
        self._update_skip_tips()

    def _update_skip_tips(self) -> None:
        n = f"{self.skip:g}"
        self.b_back.setToolTip(tr("Back {n} s (Left); hold to keep going", n=n))
        self.b_forward.setToolTip(tr("Forward {n} s (Right); hold to keep going", n=n))

    def _set_from_pause(self, on: bool) -> None:
        self.settings.setValue("play_from_pause", on)
        if hasattr(self, "b_play"):
            self._update_play_button()

    def _set_follow(self, on: bool) -> None:
        self.wave.follow = on
        self.settings.setValue("follow", on)

    # --- marcadores

    def _show_bookmarks(self, select: int | None = None) -> None:
        self.wave.set_bookmarks(self.bookmarks)
        self.panel.show_bookmarks(self.bookmarks, select)
        self.a_export.setEnabled(self.audio is not None and bool(self.bookmarks))
        self.a_no_first_beat.setEnabled(self.audio is not None and self.first_beat() is not None)
        self._update_count_tip()

    def _save_bookmarks(self) -> None:
        # En bookmarks.json y, enseguida, en el .slx de la grabación (no solo al cerrarla); con Preguntar antes
        # de cerrar, solo cuando se guarde.
        if self.audio and self._saving() == "always":
            self.store.set_bookmarks(self.audio.path, self.bookmarks)
            self._write_sidecar()
        self._show_title()

    def add_bookmark(self) -> None:
        if self.audio:
            self.add_bookmark_at(self.player.position)

    def add_bookmark_at(self, seconds: float) -> int:
        """Add a bookmark at SECONDS (or none, if one is already there); its row."""
        if not self.audio:
            return -1
        for i, mark in enumerate(self.bookmarks):
            if abs(mark.time - seconds) < 0.05:
                self._show_bookmarks(i)
                return i
        mark = Bookmark(round(seconds, 3), "")
        self.bookmarks.append(mark)
        self.bookmarks.sort(key=lambda b: b.time)
        row = self.bookmarks.index(mark)
        self._save_bookmarks()
        self._show_bookmarks(row)
        self.statusBar().showMessage(tr("Bookmark at {time}", time=clock(seconds, tenths=True)), 3000)
        return row

    def remove_bookmark(self, row: int) -> None:
        if 0 <= row < len(self.bookmarks):
            del self.bookmarks[row]
            self._save_bookmarks()
            self._show_bookmarks()

    def rename_bookmark(self, row: int) -> None:
        if not 0 <= row < len(self.bookmarks):
            return
        mark = self.bookmarks[row]
        text, ok = QInputDialog.getText(self, tr("Bookmark at {time}", time=clock(mark.time, tenths=True)),
                                        tr("Label:"), text=mark.label)
        if ok:
            self._renamed(row, text.strip())
            self._show_bookmarks(row)

    def _renamed(self, row: int, text: str) -> None:
        if 0 <= row < len(self.bookmarks):
            self.bookmarks[row].label = text
            self._save_bookmarks()
            self.wave.set_bookmarks(self.bookmarks)

    def goto_bookmark(self, direction: int) -> None:
        """Go to the next (1) or previous (-1) bookmark from the position."""
        if not self.audio or not self.bookmarks:
            return
        here = self.player.position
        if direction > 0:
            later = [b for b in self.bookmarks if b.time > here + 0.05]
            target = later[0] if later else None
        else:
            # Mientras suena, el anterior es el de antes del que se acaba de pasar (medio segundo de gracia).
            grace = 0.5 if self.player.playing else 0.05
            earlier = [b for b in self.bookmarks if b.time < here - grace]
            target = earlier[-1] if earlier else None
        if target is not None:
            self.seek(target.time)
            self.panel.table.selectRow(self.bookmarks.index(target))

    # --- bucles: selecciones guardadas con un nombre

    def zoom_to_selection(self) -> None:
        if self.audio is not None and self.selection:
            self.wave.zoom_to(*self.selection)

    def _update_loop_saving(self) -> None:
        can = self.audio is not None and self.selection is not None
        self.a_save_loop.setEnabled(can)
        self.a_zoom_selection.setEnabled(can)
        self.loop_panel.save_button.setEnabled(can)

    def _save_loops(self) -> None:
        if self.audio and self._saving() == "always":
            self.store.set_loops(self.audio.path, self.loops)
            self._write_sidecar()
        self._show_title()

    def save_loop(self) -> None:
        """Keep the selection as a loop; its name is written in the list (Loops), which is shown."""
        if not self.audio or not self.selection:
            return
        start, end = self.selection
        for row, loop in enumerate(self.loops):
            if abs(loop.start - start) < 0.05 and abs(loop.end - end) < 0.05:
                self.tabs.setCurrentWidget(self.loop_panel)
                self._show_loops(row)
                return
        loop = Loop(round(start, 3), round(end, 3), "")
        self.loops.append(loop)
        self.loops.sort(key=lambda x: (x.start, x.end))
        row = self.loops.index(loop)
        self._save_loops()
        self.dock.show()
        self.tabs.setCurrentWidget(self.loop_panel)
        self._show_loops(row)
        self.loop_panel.edit_label(row)
        self.statusBar().showMessage(tr("Loop {start} – {end}: write its name", start=clock(start, tenths=True),
                                        end=clock(end, tenths=True)), 4000)

    def repeat_loop(self, row: int) -> None:
        """Select the loop of ROW, repeat it, and go to its start."""
        if not self.audio or not 0 <= row < len(self.loops):
            return
        loop = self.loops[row]
        self.set_selection((loop.start, loop.end))
        self.a_repeat.setChecked(True)
        self.seek(loop.start)

    def remove_loop(self, row: int) -> None:
        if 0 <= row < len(self.loops):
            del self.loops[row]
            self._save_loops()
            self._show_loops()

    def _loop_renamed(self, row: int, text: str) -> None:
        if 0 <= row < len(self.loops):
            self.loops[row].label = text
            self._save_loops()
            self.wave.set_loops(self.loops)

    def _show_loops(self, select: int | None = None) -> None:
        # En su pestaña, y como bandas al pie de la forma de onda.
        self.loop_panel.show_loops(self.loops, select)
        self.wave.set_loops(self.loops)

    def export_audio(self) -> None:
        """Save the recording (or the selection) as it sounds: at the speed and pitch chosen, and, if asked, as
        it is heard (Hear)."""
        if not self.audio:
            return
        player = self.player
        channels, filter_ = player.hearing
        heard = []
        if (channels, filter_) != ("both", "none"):
            heard.append(hearing_short(channels, filter_))
        if not equalizer.is_flat(player.eq):
            heard.append(tr("the equalizer"))
        dialog = ExportDialog(self, self.selection, player.speed, player.pitch, player.formants,
                              "; ".join(heard) or None, self.settings.value("export/format", "wav"))
        if not dialog.exec():
            return
        format_ = dialog.chosen_format()
        self.settings.setValue("export/format", format_)
        folder = Path(self.settings.value("export/folder", str(self.audio.path.parent)))
        suggestion = folder / suggested_name(self.audio.path, player.speed, player.pitch, format_)
        suffix = export.FORMATS[format_][0]
        path, _ = QFileDialog.getSaveFileName(self, tr("Export the audio"), str(suggestion),
                                              f"{dialog.format.currentText()} (*{suffix})")
        if not path:
            return
        path = Path(path)
        if path.suffix.lower() != suffix:
            path = path.with_name(path.name + suffix)
        self.settings.setValue("export/folder", str(path.parent))
        start, end = self.selection if dialog.part.isChecked() and self.selection else (0.0, None)
        settings = export.Settings(start=start, end=end, speed=player.speed, pitch=player.pitch,
                                   formants=player.formants,
                                   hearing=player.hearing if dialog.hearing.isChecked() else ("both", "none"),
                                   eq=player.eq if dialog.hearing.isChecked() else equalizer.FLAT)
        if run_export(self, self.audio, path, format_, settings):
            self.statusBar().showMessage(tr("Exported {name}", name=path.name), 6000)

    def export_bookmarks(self) -> None:
        if not self.audio or not self.bookmarks:
            return
        suggestion = str(self.audio.path.with_suffix(".bookmarks.txt"))
        path, _ = QFileDialog.getSaveFileName(self, tr("Export the bookmarks"), suggestion,
                                              f"{tr('Text files')} (*.txt);;{tr('All files')} (*)")
        if path:
            try:
                Path(path).write_text(export_text(self.bookmarks, self.audio.path.name), encoding="utf-8")
            except OSError as error:
                QMessageBox.warning(self, APP, str(error))

    # --- ayuda y configuración

    def _set_language(self, code: str) -> None:
        self.settings.setValue("interface", code)
        QMessageBox.information(self, APP, tr("The language changes when py-slowdown starts again."))

    def edit_shortcuts(self) -> None:
        dialog = shortcuts.ShortcutsDialog(self.shortcut_actions, self.default_shortcuts, self)
        if dialog.exec():
            shortcuts.save(self.shortcut_actions, self.default_shortcuts, self.settings)

    def current_shortcut_rows(self) -> list[tuple[str, str]]:
        """(what, keys) of each action with keys, as they are now (they can be changed), and what the mouse
        does."""
        rows = []
        for action in self.shortcut_actions.values():
            keys = [k.toString(shortcuts.NATIVE) for k in action.shortcuts() if not k.isEmpty()]
            if keys:
                rows.append((shortcuts.plain(action.text()), "   ".join(keys)))
        rows += [(tr("Zoom around the pointer"), tr("Ctrl+wheel")), (tr("Select with the mouse"), tr("Drag"))]
        return rows

    def show_shortcuts(self) -> None:
        rows = self.current_shortcut_rows()
        html = "<table cellspacing='4'>" + "".join(
            f"<tr><td>{what}</td><td>&nbsp;&nbsp;<b>{keys}</b></td></tr>" for what, keys in rows) + "</table>"
        QMessageBox.information(self, tr("Keyboard shortcuts"), html)

    def about(self) -> None:
        QMessageBox.about(self, tr("About py-slowdown"), tr(
            "<p><b>py-slowdown {version}</b></p>"
            "<p>Plays audio slower or faster without changing its pitch, with the "
            "Rubber Band Library (R3 engine).</p>"
            "<p>© 2026 Nicolas Vaughan &lt;nicolasvaughan@proton.me&gt;<br>"
            "GNU General Public License, version 3 or later.</p>", version=__version__))

    # --- eventos de la ventana

    def dragEnterEvent(self, event) -> None:
        data = event.mimeData()
        if data.hasUrls() or youtube.video_id(data.text()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        data = event.mimeData()
        for url in data.urls():
            if url.isLocalFile():
                self.open_file(url.toLocalFile())
                return
        # Un enlace soltado desde el navegador: si es de un video de YouTube, se descarga y se abre.
        for text in [u.toString() for u in data.urls()] + [data.text()]:
            video = youtube.video_id(text)
            if video:
                # (después de soltar: el diálogo de progreso no debe abrirse dentro del arrastre)
                QTimer.singleShot(0, lambda: self.open_youtube(video))
                return

    def closeEvent(self, event) -> None:
        if not self.close_file():
            event.ignore()  # (cancelado: el programa sigue)
            return
        # (compacta, se recuerda la ventana de antes: la próxima vez empieza normal)
        geometry, state = self._normal if self._normal else (self.saveGeometry(), self.saveState())
        self.settings.setValue("geometry", geometry)
        self.settings.setValue("state", state)
        super().closeEvent(event)
