"""The drawer that chooses which rules a board uses.

PySide6 has no first-class drawer, so this is a ``QToolButton`` with a menu:
the button always shows the current variant, and opening it lists the variants
the app actually supports. Only standard chess and Chess960 are offered on
purpose - the rules core does not implement the other Lichess variants.
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QToolButton,
    QWidgetAction,
)

from checkpause.gui.icons import action_icon
from checkpause.gui.theme import LIGHT, token_color
from checkpause.i18n import t

VARIANTS = ("standard", "chess960")
VARIANT_ICONS = {"standard": "learn_king", "chess960": "learn_backrank"}


class _VariantRow(QFrame):
    """One row inside the drawer.

    A plain menu action cannot show a label, an icon and a trailing tick with
    the same rounded hover surface, so each option is a real widget.
    """

    chosen = Signal(str)

    def __init__(self, variant, parent=None):
        super().__init__(parent)
        self._variant = variant
        self._selected = False
        self.setObjectName("variantOption")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(176)

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 7, 10, 7)
        row.setSpacing(10)
        self._icon = QLabel()
        self._icon.setFixedSize(18, 18)
        self._label = QLabel()
        self._label.setObjectName("variantOptionText")
        self._tick = QLabel()
        self._tick.setFixedSize(14, 14)
        row.addWidget(self._icon)
        row.addWidget(self._label)
        row.addStretch(1)
        row.addWidget(self._tick)

    def is_selected(self):
        return self._selected

    def apply(self, language, theme, selected):
        self._selected = bool(selected)
        self.setProperty("selected", self._selected)
        self._label.setText(t("variant_" + self._variant, language))
        tint = token_color(theme, "text" if self._selected else "text_muted")
        self._icon.setPixmap(
            action_icon(theme, VARIANT_ICONS[self._variant], size=16, color=tint).pixmap(16, 16)
        )
        font = self._label.font()
        font.setBold(self._selected)
        self._label.setFont(font)
        if self._selected:
            check = action_icon(theme, "check", size=12, color=tint).pixmap(12, 12)
            self._tick.setPixmap(check)
        else:
            self._tick.setPixmap(QPixmap())
        self._tick.setVisible(self._selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit(self._variant)
        super().mouseReleaseEvent(event)


class VariantPicker(QToolButton):
    """A compact variant selector that opens a styled drawer."""

    variant_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = "zh-CN"
        self._theme = LIGHT
        self._variant = "standard"
        self._dark_surface = False

        self.setObjectName("variantPicker")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(16, 16))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self._menu = QMenu(self)
        self._menu.setObjectName("variantMenu")
        self._rows = {}
        for variant in VARIANTS:
            row = _VariantRow(variant, self._menu)
            row.chosen.connect(self._choose)
            action = QWidgetAction(self._menu)
            action.setDefaultWidget(row)
            self._menu.addAction(action)
            self._rows[variant] = row
        self.setMenu(self._menu)

        self.retranslate(self._language)
        self._refresh()

    def variant(self):
        return self._variant

    def set_variant(self, variant):
        if variant not in VARIANTS:
            variant = "standard"
        self._variant = variant
        self._refresh()

    def set_theme(self, theme):
        self._theme = theme
        self._refresh()

    def set_dark_surface(self, dark):
        self._dark_surface = bool(dark)
        self._refresh()

    def retranslate(self, language):
        self._language = language
        self._refresh()

    def _choose(self, variant):
        self._menu.close()
        if variant == self._variant:
            self.set_variant(variant)
            return
        self.set_variant(variant)
        self.variant_selected.emit(variant)

    def _refresh(self):
        for name, row in self._rows.items():
            row.apply(self._language, self._theme, name == self._variant)
        tint = "#f0f2f4" if self._dark_surface else None
        self.setIcon(action_icon(self._theme, VARIANT_ICONS[self._variant], size=16, color=tint))
        text = t("variant_" + self._variant, self._language)
        self.setText(text)
        self.setAccessibleName(text)
