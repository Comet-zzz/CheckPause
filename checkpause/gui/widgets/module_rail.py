from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from checkpause.gui.icons import rail_icon
from checkpause.i18n import t

RAIL_WIDTH = 136


class ModuleRail(QWidget):
    module_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("moduleRail")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(RAIL_WIDTH)

        self._theme = "light"
        self._modules = {}

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._module_box = QVBoxLayout()
        self._module_box.setContentsMargins(10, 18, 10, 0)
        self._module_box.setSpacing(8)
        layout.addLayout(self._module_box)
        layout.addStretch(1)

    def add_module(self, module_id, label_key, icon_name):
        button = QToolButton()
        button.setObjectName("railModule")
        button.setCheckable(True)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        button.setIconSize(QSize(22, 22))
        button.setFixedHeight(46)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.clicked.connect(lambda _checked=False, mid=module_id: self.module_selected.emit(mid))
        self._group.addButton(button)
        self._module_box.addWidget(button)
        self._modules[module_id] = {
            "button": button,
            "label_key": label_key,
            "icon_name": icon_name,
        }
        self._apply_icon(module_id)
        return button

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()
        gradient = QLinearGradient(0.0, 0.0, 0.0, float(rect.height()))
        gradient.setColorAt(0.0, QColor("#181a1e"))
        gradient.setColorAt(1.0, QColor("#0f1012"))
        painter.fillRect(rect, gradient)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(255, 255, 255, 12))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        height = rect.height()
        width = rect.width()
        for offset in range(0, width + height + 1, 7):
            painter.drawLine(offset, 0, offset - height, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillRect(width - 1, 0, 1, height, QColor(255, 255, 255, 18))
        painter.end()

    def _apply_icon(self, module_id):
        entry = self._modules[module_id]
        entry["button"].setIcon(rail_icon(self._theme, entry["icon_name"]))

    def set_theme(self, theme):
        self._theme = theme
        for module_id in self._modules:
            self._apply_icon(module_id)

    def set_active(self, module_id):
        self._group.setExclusive(False)
        for mid, entry in self._modules.items():
            entry["button"].setChecked(mid == module_id)
        self._group.setExclusive(True)

    def retranslate(self, language):
        for entry in self._modules.values():
            label = t(entry["label_key"], language)
            entry["button"].setText(label)
