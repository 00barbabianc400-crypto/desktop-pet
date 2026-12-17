"""Impostazioni del gatto. Il controller resta proprietario della configurazione."""

from collections.abc import Callable

from PySide6.QtCore import QRectF, QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.personality import DEFAULTS, LIMITS, PROFILES

_SECTIONS = {
    "Aspetto": [
        ("Il tuo gatto", {"name": "Nome", "size": "Dimensione", "speed": "Velocità"}),
    ],
    "Comportamento": [
        ("Personalità", {
            "personality": "Profilo", "energy": "Energia", "curiosity": "Curiosità",
            "affection": "Affetto", "frequency": "Frequenza dei giochi",
            "sleepiness": "Sonnolenza", "mischief": "Dispetti",
        }),
        ("Interazioni", {
            "mouse": "Segui il puntatore", "windows": "Interagisci con le finestre",
            "scratch": "Graffia lo schermo", "climb": "Arrampicati sulle finestre",
            "radius": "Raggio di interesse", "chase_chance": "Probabilità di inseguimento",
            "cooldown": "Pausa tra gli inseguimenti",
        }),
        ("Puntatore fermo", {"watch": "Osserva dopo", "approach": "Avvicinati dopo"}),
        ("Quando sei inattivo", {
            "attention": "Cerca attenzioni dopo", "rest": "Riposati dopo",
            "sleep": "Addormentati dopo",
        }),
    ],
    "Sistema": [
        ("Desktop", {
            "startup": "Avvia con Windows", "topmost": "Sempre in primo piano",
            "passthrough": "Lascia passare i clic attraverso il gatto",
            "multi": "Usa più monitor",
        }),
        ("Modalità", {
            "focus": "Modalità concentrazione", "fullscreen": "Pausa a schermo intero",
            "eco": "Risparmio energetico",
        }),
    ],
    "Audio": [
        ("Riproduzione", {"audio": "Attiva i suoni", "volume": "Volume"}),
        ("Suoni del gatto", {"meow": "Miagolii", "purr": "Fusa"}),
    ],
    "Diagnostica": [],
}

_ACCENT = "#2563eb"
_STYLE = """
QWidget { font-family: "DM Sans", "Manrope", "Segoe UI Variable", "Segoe UI";
          color: #182338; font-size: 14px; selection-background-color: #2563eb;
          selection-color: white; }
QWidget#settings { background: #f4f6fa; }
QFrame#sidebar { background: white; border-right: 1px solid #e6eaf1; }
QFrame#card { background: white; border: 1px solid #e8ecf3; border-radius: 16px; }
QLabel#title { font-size: 24px; font-weight: 600; }
QLabel#heading { font-size: 16px; font-weight: 600; }
QLabel#note { font-size: 13px; color: #5f6d82; }
QLabel#preview { background: #eff5ff; border-radius: 16px; color: #526785; }
QLabel#metric { color: #52637b; }
QScrollArea, QWidget#content { background: transparent; border: none; }
QPushButton { background: transparent; text-align: left; padding: 10px 12px;
              border: 1px solid transparent; border-radius: 12px; color: #435168; }
QPushButton:hover { background: #f4f6fa; }
QPushButton:checked { background: #eaf2ff; color: #184fba; font-weight: 600; }
QLineEdit, QSpinBox, QComboBox { background: #f8f9fc; padding: 5px 9px;
    min-height: 22px; border: 1px solid #dfe5ee; border-radius: 10px; }
QComboBox QAbstractItemView { color: #182338; background: white; padding: 4px; }
QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #2563eb; }
QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: #e2e8f0; }
QSlider::sub-page:horizontal { background: #2563eb; border-radius: 2px; }
QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: #2563eb;
    border: 2px solid white; border-radius: 8px; }
QSlider:focus::handle:horizontal { border-color: #93baff; }
QScrollBar:vertical { width: 9px; background: transparent; }
QScrollBar::handle:vertical { background: #c7d0df; min-height: 32px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def _icon(section: str, color: str) -> QPixmap:
    pix = QPixmap(48, 48)
    pix.fill(Qt.GlobalColor.transparent)
    pix.setDevicePixelRatio(2)
    with QPainter(pix) as p:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color), 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        if section == "Aspetto":
            p.drawEllipse(3, 3, 18, 18)
            for x, y in ((8, 10), (12, 7), (16, 10)):
                p.drawPoint(x, y)
            p.drawArc(8, 12, 8, 5, 0, -180 * 16)
        elif section == "Comportamento":
            p.drawRoundedRect(QRectF(6, 12, 12, 8), 4, 4)
            for x, y in ((2, 8), (7, 4), (13, 4), (18, 8)):
                p.drawEllipse(x, y, 4, 4)
        elif section == "Sistema":
            p.drawRoundedRect(QRectF(2, 4, 20, 13), 3, 3)
            p.drawLine(12, 17, 12, 21)
            p.drawLine(8, 21, 16, 21)
        elif section == "Audio":
            p.drawEllipse(3, 15, 6, 5)
            p.drawEllipse(15, 13, 6, 5)
            p.drawLine(9, 17, 9, 6)
            p.drawLine(9, 6, 21, 4)
            p.drawLine(21, 4, 21, 15)
        else:
            for x, y in ((5, 13), (12, 4), (19, 9)):
                p.drawRoundedRect(QRectF(x - 2, y, 4, 20 - y), 2, 2)
    return pix


class _Switch(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(44, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.hasFocus():
                p.setPen(QColor(_ACCENT))
                p.drawRoundedRect(QRectF(0.5, 0.5, 43, 27), 13, 13)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_ACCENT if self.isChecked() else "#8896ac"))
            p.drawRoundedRect(QRectF(3, 3, 38, 22), 11, 11)
            p.setBrush(Qt.GlobalColor.white)
            p.drawEllipse(22 if self.isChecked() else 6, 6, 16, 16)


def _label(text, role=""):
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText(text)
    label.setObjectName(role)
    return label


def _card(layout, heading):
    card = QFrame(objectName="card")
    shadow = QGraphicsDropShadowEffect(card)
    shadow.setColor(QColor(30, 53, 91, 15))
    shadow.setOffset(0, 2)
    shadow.setBlurRadius(10)
    card.setGraphicsEffect(shadow)
    rows = QVBoxLayout(card)
    rows.setContentsMargins(18, 16, 18, 16)
    rows.setSpacing(10)
    rows.addWidget(_label(heading, "heading"))
    layout.addWidget(card)
    return rows


class SettingsWindow(QWidget):
    def __init__(self, cfg: dict, change: Callable[[dict], None],
                 preview: Callable[[], QImage], diagnostics: Callable[[], dict[str, str]]):
        super().__init__()
        self._cfg, self._change = cfg, change
        self._preview, self._diagnostics = preview, diagnostics
        self._fields = {}
        self._sliders = {}
        self._metrics = {}
        self.setWindowTitle("Impostazioni · Desktop Pet")
        # La chiusura standard nasconde il widget senza terminare l'app nel tray.
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setObjectName("settings")
        self.setStyleSheet(_STYLE)
        self.setMinimumSize(680, 420)
        self.resize(790, 575)

        shell = QHBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        sidebar = QFrame(objectName="sidebar")
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(14, 24, 14, 20)
        nav.setSpacing(5)
        nav.addWidget(_label("  Desktop Pet", "heading"))
        nav.addSpacing(20)
        shell.addWidget(sidebar)
        self._pages = QStackedWidget()
        shell.addWidget(self._pages, 1)
        self._buttons = QButtonGroup(self)
        for index, (section, groups) in enumerate(_SECTIONS.items()):
            icon = QIcon(_icon(section, "#51627a"))
            icon.addPixmap(_icon(section, _ACCENT), QIcon.Mode.Normal, QIcon.State.On)
            button = QPushButton(icon, section)
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.setIconSize(QSize(20, 20))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self._buttons.addButton(button, index)
            nav.addWidget(button)
            self._pages.addWidget(self._page(section, groups))
        nav.addStretch()
        note = _label("Salvataggio automatico", "note")
        note.setWordWrap(True)
        note.setIndent(12)
        nav.addWidget(note)
        self._buttons.idClicked.connect(self._pages.setCurrentIndex)
        self._preview_timer = QTimer(self, objectName="previewTimer", interval=100)
        self._preview_timer.timeout.connect(self._draw_preview)
        self._diagnostics_timer = QTimer(self, objectName="diagnosticsTimer", interval=1000)
        self._diagnostics_timer.timeout.connect(self._refresh_metrics)
        self._pages.currentChanged.connect(self._update_timers)
        self.sync()

    def _page(self, section, groups):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget(objectName="content")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 20, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(_label(section, "title"))
        if section == "Aspetto":
            self._frame = _label("", "preview")
            self._frame.setFixedHeight(212)
            self._frame.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._frame.setAccessibleName("Anteprima del gatto")
            layout.addWidget(self._frame)
        elif section == "Diagnostica":
            self._metrics_layout = _card(layout, "In tempo reale")
        for heading, settings in groups:
            rows = _card(layout, heading)
            for key, title in settings.items():
                row = QHBoxLayout()
                row.setSpacing(12)
                label = _label(title)
                label.setWordWrap(True)
                row.addWidget(label, 1)
                field = self._field(key, row, title)
                field.setObjectName(key)
                field.setAccessibleName(title)
                label.setBuddy(field)
                row.addWidget(field)
                rows.addLayout(row)
                self._fields[key] = field
        layout.addStretch()
        scroll.setWidget(content)
        return scroll

    def _field(self, key, row, title):
        if key == "name":
            field = QLineEdit()
            field.setMinimumWidth(180)
            field.editingFinished.connect(self._rename)
        elif key == "personality":
            field = QComboBox()
            field.addItems(list(PROFILES))
            field.setMinimumWidth(max(180, field.minimumSizeHint().width()))
            field.setPlaceholderText("Personalizzato")
            field.currentTextChanged.connect(self._apply_profile)
            field.textActivated.connect(self._apply_profile)
        elif isinstance(DEFAULTS[key], bool):
            field = _Switch()
            field.toggled.connect(lambda value: self._change({key: value}))
        else:
            field = QSpinBox()
            field.setRange(*LIMITS[key])
            field.setKeyboardTracking(False)
            field.setMinimumWidth(94)
            if key in ("watch", "approach", "attention", "rest", "sleep", "cooldown"):
                field.setSuffix(" s")
            else:
                field.setSuffix(" px" if key == "radius" else " %")
                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setObjectName(key)
                slider.setAccessibleName(title)
                slider.setRange(*LIMITS[key])
                slider.setTracking(False)
                slider.valueChanged.connect(field.setValue)
                field.valueChanged.connect(slider.setValue)
                row.addWidget(slider, 1)
                self._sliders[key] = slider
            field.valueChanged.connect(lambda value: self._change({key: value}))
            if key == "size":
                field.valueChanged.connect(self._draw_preview)
        return field

    def _rename(self):
        field = self._fields["name"]
        name = field.text().strip()
        if name and name != self._cfg["name"]:
            self._change({"name": name})
        field.setText(self._cfg["name"])

    def _apply_profile(self, name):
        if name not in PROFILES:
            return
        patch = {"personality": name, **PROFILES[name]}
        if any(self._cfg.get(key) != value for key, value in patch.items()):
            self._change(patch)
            self.sync()

    def sync(self):
        """Aggiorna i controlli senza notificare il controller."""
        for key, field in self._fields.items():
            value = self._cfg.get(key, DEFAULTS[key])
            with QSignalBlocker(field):
                if key == "name":
                    field.setText(value)
                elif key == "personality":
                    field.setCurrentIndex(field.findText(value))
                elif isinstance(field, QCheckBox):
                    field.setChecked(value)
                else:
                    field.setValue(value)
                    if key in self._sliders:
                        slider = self._sliders[key]
                        with QSignalBlocker(slider):
                            slider.setValue(value)
        if self._preview_timer.isActive():
            self._draw_preview()

    def _draw_preview(self):
        if not self._frame.isVisible():
            return
        image = self._preview()
        if image.isNull():
            self._frame.setText("Anteprima non disponibile")
            return
        low, high = LIMITS["size"]
        side = 110 + round(90 * (self._fields["size"].value() - low) / (high - low))
        scaled = image.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        self._frame.setPixmap(QPixmap.fromImage(scaled))

    def _refresh_metrics(self):
        values = self._diagnostics()
        for key, text in values.items():
            if key not in self._metrics:
                row = QHBoxLayout()
                row.addWidget(_label(key, "metric"))
                value = _label("", key)
                value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                value.setWordWrap(True)
                value.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                row.addWidget(value, 1)
                self._metrics_layout.addLayout(row)
                self._metrics[key] = value
            self._metrics[key].setText(text)
        for key in self._metrics.keys() - values.keys():
            self._metrics[key].setText("—")

    def _update_timers(self):
        self._preview_timer.stop()
        self._diagnostics_timer.stop()
        if self._frame.isVisible():
            self._draw_preview()
            self._preview_timer.start()
        elif self._metrics_layout.parentWidget().isVisible():
            self._refresh_metrics()
            self._diagnostics_timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()
        self._update_timers()

    def hideEvent(self, event):
        self._preview_timer.stop()
        self._diagnostics_timer.stop()
        super().hideEvent(event)
