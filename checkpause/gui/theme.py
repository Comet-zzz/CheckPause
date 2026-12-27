"""Application theme: colour tokens, palette and one shared stylesheet.

The light and dark themes are the same template with different token values,
so a widget style is added once and the two themes cannot drift apart.

The look is frosted glass: a soft gradient window, translucent surfaces with
hairline borders, and a neutral ink accent (no saturated blue).
"""

from string import Template

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPalette,
    QPen,
    QRadialGradient,
)

from checkpause.resources import resource_path

LIGHT = "light"
DARK = "dark"

CHAT_COLORS = {
    LIGHT: {
        "user_bg": "#22262b",
        "user_fg": "#ffffff",
        "ai_bg": "rgba(255, 255, 255, 0.66)",
        "ai_fg": "#1b1e23",
        "notice": "#5c636c",
        "error": "#b04a42",
    },
    DARK: {
        "user_bg": "rgba(255, 255, 255, 0.16)",
        "user_fg": "#f2f3f5",
        "ai_bg": "rgba(255, 255, 255, 0.07)",
        "ai_fg": "#e7e9ec",
        "notice": "#9aa1aa",
        "error": "#e0776e",
    },
}

# Row tints for the move list: the current move gets a stronger neutral wash
# than the row under the cursor. RGBA tuples so the tint sits lightly on the
# panel surface; the delegate adds a thin accent bar to the current row.
MOVE_ROW_COLORS = {
    LIGHT: {"current": (16, 20, 26, 30), "hover": (16, 20, 26, 14)},
    DARK: {"current": (255, 255, 255, 38), "hover": (255, 255, 255, 18)},
}

_TOKENS = {
    LIGHT: {
        "window_bg": (
            "qlineargradient(x1:0, y1:0, x2:0.9, y2:1,"
            " stop:0 #f7f8fa, stop:0.45 #eef0f4, stop:1 #e3e7ec)"
        ),
        "bg": "#f2f4f7",
        "overlay_bg": "rgba(252, 253, 254, 0.97)",
        "surface": "rgba(255, 255, 255, 0.72)",
        "surface_alt": "rgba(255, 255, 255, 0.42)",
        "border": "rgba(16, 20, 26, 0.10)",
        "border_strong": "rgba(16, 20, 26, 0.20)",
        "text": "#1b1e23",
        "text_muted": "#5c636c",
        "text_disabled": "#a2a7ad",
        "accent": "#26292f",
        "accent_hover": "#363b42",
        "accent_pressed": "#16181c",
        "accent_text": "#ffffff",
        "accent_soft": "rgba(16, 20, 26, 0.08)",
        "accent_off_bg": "rgba(16, 20, 26, 0.14)",
        "accent_off_text": "#8b9199",
        "history_selected_bg": "rgba(53, 102, 245, 0.12)",
        "history_selected_text": "#2f5bd7",
        "hover": "rgba(16, 20, 26, 0.06)",
        "pressed": "rgba(16, 20, 26, 0.12)",
        "input_bg": "rgba(255, 255, 255, 0.78)",
        "piece_chip_bg": "#ffffff",
        "selection_bg": "rgba(16, 20, 26, 0.12)",
        "selection_text": "#1b1e23",
        "scroll_bg": "rgba(16, 20, 26, 0.04)",
        "scroll_handle": "rgba(16, 20, 26, 0.22)",
        "scroll_handle_hover": "rgba(16, 20, 26, 0.34)",
        "danger": "#b04a42",
        "danger_hover": "#973d36",
        "danger_soft": "rgba(176, 74, 66, 0.12)",
        "success": "#2f7d4f",
        "success_soft": "rgba(47, 125, 79, 0.10)",
        "menu_bg": "rgba(252, 253, 254, 0.97)",
        "menu_sel_bg": "rgba(16, 20, 26, 0.09)",
        "menu_sel_text": "#1b1e23",
        "rail_bg": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #181a1e, stop:1 #0f1012)"),
        "rail_border": "rgba(255, 255, 255, 0.07)",
        "rail_text": "#cfd4da",
        "rail_hover": "rgba(255, 255, 255, 0.08)",
        "rail_checked_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #eef0f2)"
        ),
        "rail_checked_text": "#0c0e11",
        "editbar_btn_bg": "rgba(255, 255, 255, 0.9)",
        "editbar_btn_border": "rgba(16, 20, 26, 0.16)",
        "editbar_btn_hover": "#ffffff",
        "editbar_btn_checked": "rgba(16, 20, 26, 0.18)",
        "bw_panel_bg": "#ffffff",
        "bw_panel_border": "rgba(15, 19, 24, 0.16)",
        "bw_paper": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #fbfbfc)"),
        "bw_border": "rgba(15, 19, 24, 0.14)",
        "bw_border_strong": "rgba(15, 19, 24, 0.24)",
        "bw_border_soft": "rgba(15, 19, 24, 0.10)",
        "bw_text": "#0f1216",
        "bw_muted": "#5c636c",
        "bw_faint": "#87909b",
        "bw_ink": "#12151a",
        "bw_dark": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #1a1c20, stop:1 #0f1012)"),
        "bw_dark_soft": "rgba(255, 255, 255, 0.055)",
        "bw_dark_soft_border": "rgba(255, 255, 255, 0.10)",
        "bw_dark_border": "#050607",
        "bw_dark_text": "#f6f7f9",
        "bw_dark_muted": "#aeb5bf",
        "bw_seg_bg": "#eef0f3",
        "bw_seg_border": "rgba(15, 19, 24, 0.10)",
        "bw_seg_checked_bg": "#ffffff",
        "bw_seg_checked_border": "#12151a",
        "bw_seg_checked_text": "#0f1216",
        "bw_tile_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #eef0f2)"
        ),
        "bw_tile_hover": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #e1e4e8)"
        ),
        "bw_tile_pressed": "#dde1e5",
        "bw_tile_border": "rgba(15, 19, 24, 0.16)",
        "bw_tile_border_strong": "rgba(15, 19, 24, 0.24)",
        "bw_tile_edge": "#c4c8ce",
        "bw_tile_text": "#12151a",
        "bw_primary_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #24282e, stop:1 #0d0f12)"
        ),
        "bw_primary_hover": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #2f343b, stop:1 #171a1e)"
        ),
        "bw_primary_pressed": "#08090b",
        "bw_primary_border": "#050607",
        "bw_primary_edge": "#000000",
        "bw_primary_text": "#ffffff",
        "bw_input_bg": "#f4f5f7",
        "bw_input_border": "rgba(15, 19, 24, 0.12)",
        "bw_input_edge": "#d4d8dd",
        "bw_disabled_bg": "#eef0f3",
        "bw_disabled_border": "rgba(15, 19, 24, 0.08)",
        "bw_disabled_edge": "#d8dbe0",
        "bw_disabled_text": "#9aa1aa",
        "bw_slider_fill": "#ffffff",
        "bw_slider_track": "rgba(255, 255, 255, 0.16)",
        "bw_slider_handle": "#ffffff",
        "bw_slider_handle_border": "#12151a",
        "bw_board_frame": "#101215",
    },
    DARK: {
        "window_bg": (
            "qlineargradient(x1:0, y1:0, x2:0.9, y2:1,"
            " stop:0 #17191d, stop:0.5 #1d2025, stop:1 #131519)"
        ),
        "bg": "#191c20",
        "overlay_bg": "rgba(34, 37, 43, 0.97)",
        "surface": "rgba(255, 255, 255, 0.07)",
        "surface_alt": "rgba(255, 255, 255, 0.045)",
        "border": "rgba(255, 255, 255, 0.12)",
        "border_strong": "rgba(255, 255, 255, 0.22)",
        "text": "#e7e9ec",
        "text_muted": "#9aa1aa",
        "text_disabled": "#6f757d",
        "accent": "#e9ebee",
        "accent_hover": "#f6f7f8",
        "accent_pressed": "#cdd1d6",
        "accent_text": "#17191d",
        "accent_soft": "rgba(255, 255, 255, 0.12)",
        "accent_off_bg": "rgba(255, 255, 255, 0.10)",
        "accent_off_text": "#7c828a",
        "history_selected_bg": "rgba(96, 140, 255, 0.22)",
        "history_selected_text": "#b8ccff",
        "hover": "rgba(255, 255, 255, 0.08)",
        "pressed": "rgba(255, 255, 255, 0.14)",
        "input_bg": "rgba(255, 255, 255, 0.06)",
        "piece_chip_bg": "#e3e6ea",
        "selection_bg": "rgba(255, 255, 255, 0.18)",
        "selection_text": "#f2f3f5",
        "scroll_bg": "rgba(255, 255, 255, 0.03)",
        "scroll_handle": "rgba(255, 255, 255, 0.18)",
        "scroll_handle_hover": "rgba(255, 255, 255, 0.30)",
        "danger": "#e0776e",
        "danger_hover": "#ea8b83",
        "danger_soft": "rgba(224, 119, 110, 0.14)",
        "success": "#7cc79a",
        "success_soft": "rgba(124, 199, 154, 0.12)",
        "menu_bg": "rgba(34, 37, 43, 0.97)",
        "menu_sel_bg": "rgba(255, 255, 255, 0.12)",
        "menu_sel_text": "#f2f3f5",
        "rail_bg": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #17191d, stop:1 #0b0c0e)"),
        "rail_border": "rgba(255, 255, 255, 0.08)",
        "rail_text": "#cfd4da",
        "rail_hover": "rgba(255, 255, 255, 0.08)",
        "rail_checked_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #eef0f2)"
        ),
        "rail_checked_text": "#0c0e11",
        "editbar_btn_bg": "rgba(233, 235, 238, 0.92)",
        "editbar_btn_border": "rgba(255, 255, 255, 0.24)",
        "editbar_btn_hover": "#f4f6f8",
        "editbar_btn_checked": "rgba(16, 20, 26, 0.35)",
        "bw_panel_bg": "#17191d",
        "bw_panel_border": "rgba(255, 255, 255, 0.10)",
        "bw_paper": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #1c1f24, stop:1 #17191d)"),
        "bw_border": "rgba(255, 255, 255, 0.12)",
        "bw_border_strong": "rgba(255, 255, 255, 0.24)",
        "bw_border_soft": "rgba(255, 255, 255, 0.09)",
        "bw_text": "#f0f2f4",
        "bw_muted": "#9aa1aa",
        "bw_faint": "#6f757e",
        "bw_ink": "#f0f2f4",
        "bw_dark": ("qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #0f1114, stop:1 #07080a)"),
        "bw_dark_soft": "rgba(255, 255, 255, 0.06)",
        "bw_dark_soft_border": "rgba(255, 255, 255, 0.12)",
        "bw_dark_border": "#000000",
        "bw_dark_text": "#f6f7f9",
        "bw_dark_muted": "#aeb5bf",
        "bw_seg_bg": "#101215",
        "bw_seg_border": "rgba(255, 255, 255, 0.12)",
        "bw_seg_checked_bg": "#2b3036",
        "bw_seg_checked_border": "rgba(255, 255, 255, 0.38)",
        "bw_seg_checked_text": "#f6f7f9",
        "bw_tile_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #2a2e34, stop:1 #1b1e22)"
        ),
        "bw_tile_hover": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #343941, stop:1 #23272c)"
        ),
        "bw_tile_pressed": "#15171a",
        "bw_tile_border": "rgba(255, 255, 255, 0.14)",
        "bw_tile_border_strong": "rgba(255, 255, 255, 0.24)",
        "bw_tile_edge": "#0b0c0e",
        "bw_tile_text": "#f2f4f6",
        "bw_primary_bg": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #f4f5f7, stop:1 #d9dce0)"
        ),
        "bw_primary_hover": (
            "qlineargradient(x1:0, y1:0, x2:0, y2:1," " stop:0 #ffffff, stop:1 #e7eaed)"
        ),
        "bw_primary_pressed": "#c8ccd1",
        "bw_primary_border": "#ffffff",
        "bw_primary_edge": "#8f949b",
        "bw_primary_text": "#12151a",
        "bw_input_bg": "rgba(255, 255, 255, 0.06)",
        "bw_input_border": "rgba(255, 255, 255, 0.14)",
        "bw_input_edge": "#0b0c0e",
        "bw_disabled_bg": "rgba(255, 255, 255, 0.05)",
        "bw_disabled_border": "rgba(255, 255, 255, 0.08)",
        "bw_disabled_edge": "rgba(255, 255, 255, 0.05)",
        "bw_disabled_text": "#6f757e",
        "bw_slider_fill": "#ffffff",
        "bw_slider_track": "rgba(255, 255, 255, 0.16)",
        "bw_slider_handle": "#ffffff",
        "bw_slider_handle_border": "#12151a",
        "bw_board_frame": "#000000",
    },
}

_TEMPLATE = Template(
    """
QWidget {
    background: transparent;
    color: $text;
}
QMainWindow, QDialog {
    background: $window_bg;
}
QLabel {
    background: transparent;
}
QLabel#mutedLabel {
    color: $text_muted;
    font-size: 12px;
}
QLabel#errorLabel {
    color: $danger;
    font-size: 12px;
}
QLabel[emphasis="true"] {
    font-weight: 600;
}
#clockBody {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 13px;
}
QToolTip {
    background-color: $overlay_bg;
    color: $text;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 4px 8px;
}
QMenuBar {
    background: transparent;
    color: $text;
}
QMenuBar::item {
    background: transparent;
    padding: 5px 12px;
    border-radius: 6px;
    margin: 2px;
}
QMenuBar::item:selected {
    background-color: $hover;
}
QMenu {
    background-color: $menu_bg;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: $menu_sel_bg;
    color: $menu_sel_text;
}
QMenu::item:disabled {
    color: $text_disabled;
}
QMenu::separator {
    height: 1px;
    background-color: $border;
    margin: 5px 8px;
}
QPushButton {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 6px;
    padding: 6px 14px;
    min-height: 18px;
}
QPushButton:hover {
    background-color: $hover;
}
QPushButton:pressed {
    background-color: $pressed;
}
QPushButton:disabled {
    background-color: $surface_alt;
    color: $text_disabled;
    border-color: $border;
}
QPushButton:focus {
    border-color: $accent;
    outline: none;
}
QPushButton#primaryButton {
    background-color: $accent;
    color: $accent_text;
    border-color: $accent;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
QPushButton#primaryButton:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
QPushButton#primaryButton:disabled {
    background-color: $accent_off_bg;
    color: $accent_off_text;
    border-color: transparent;
}
QPushButton#primaryButton:focus {
    border-color: $accent_pressed;
}
QPushButton#dangerButton {
    color: $danger;
    border-color: $border_strong;
}
QPushButton#drawButton {
    font-size: 18px;
    padding: 4px 14px;
}
QPushButton#dangerButton:hover {
    background-color: $danger_soft;
    border-color: $danger;
    color: $danger_hover;
}
QPushButton#dangerButton:disabled {
    background-color: $surface_alt;
    color: $text_disabled;
    border-color: $border;
}
QLineEdit, QPlainTextEdit, QTextBrowser, QTextEdit, QSpinBox, QComboBox {
    background-color: $input_bg;
    color: $text;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: $selection_bg;
    selection-color: $selection_text;
}
QPlainTextEdit, QTextBrowser, QTextEdit {
    padding: 8px;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QComboBox:focus {
    border-color: $accent;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QComboBox:disabled {
    background-color: $surface_alt;
    color: $text_disabled;
}
#composerBar {
    background-color: $input_bg;
    border: 1px solid $border;
    border-radius: 12px;
}
#composerBar QLineEdit#chatInput {
    background: transparent;
    border: none;
    padding: 6px 4px;
    font-size: 13px;
}
QPushButton#sendButton {
    background-color: $accent;
    border: 1px solid $accent;
    border-radius: 13px;
    padding: 0px;
}
QPushButton#sendButton:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
QPushButton#sendButton:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
QPushButton#sendButton:disabled {
    background-color: $accent_off_bg;
    border-color: transparent;
}
QPushButton#iconButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0px;
}
QPushButton#iconButton:hover {
    background-color: $hover;
    border-color: $border;
}
QPushButton#iconButton:pressed {
    background-color: $pressed;
}
QComboBox {
    padding: 5px 10px;
}
#timeCombo {
    padding: 5px 10px 5px 30px;
}
QComboBox::drop-down {
    border: none;
    background: transparent;
    width: 24px;
}
QComboBox::down-arrow {
    image: url("$icon_chevron_down");
    width: 12px;
    height: 12px;
}
QComboBox QAbstractItemView {
    background-color: $menu_bg;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: $menu_sel_bg;
    selection-color: $menu_sel_text;
    outline: none;
}
QComboBox QAbstractItemView::item {
    min-height: 22px;
    padding: 4px 8px;
    border-radius: 4px;
}
QComboBox QAbstractItemView::item:hover {
    background-color: $hover;
}
QComboBox QAbstractItemView::item:selected {
    background-color: $menu_sel_bg;
    color: $menu_sel_text;
}
QCheckBox {
    background: transparent;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid $border_strong;
    border-radius: 4px;
    background-color: $input_bg;
}
QCheckBox::indicator:hover {
    border-color: $accent;
}
QCheckBox::indicator:checked {
    background-color: $accent;
    border-color: $accent;
    image: url("$icon_check");
}
QCheckBox::indicator:disabled {
    background-color: $surface_alt;
    border-color: $border;
}
QTableWidget, QTableView {
    background-color: $surface;
    alternate-background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
    gridline-color: $border;
    selection-background-color: $selection_bg;
    selection-color: $selection_text;
    outline: none;
}
QTableWidget::item {
    padding: 4px 6px;
}
QTableWidget::item:selected {
    background-color: $accent_soft;
    color: $text;
}
QHeaderView::section {
    background-color: $surface_alt;
    color: $text_muted;
    border: none;
    border-bottom: 1px solid $border;
    padding: 6px 8px;
}
QTableCornerButton::section {
    background-color: $surface_alt;
    border: none;
}
QListWidget {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 6px 8px;
    border-radius: 6px;
}
QListWidget::item:hover {
    background-color: $hover;
}
QListWidget::item:selected {
    background-color: $accent_soft;
    color: $text;
}
QTreeWidget {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 10px;
    padding: 4px;
    outline: none;
}
QTreeWidget::item {
    padding: 6px 4px;
    border-radius: 6px;
}
QTreeWidget::item:hover {
    background-color: $hover;
}
QTreeWidget::item:selected {
    background-color: $accent_soft;
    color: $text;
}
QTreeWidget::branch {
    background: transparent;
}
QProgressBar {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 5px;
    min-height: 8px;
    max-height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: $accent;
    border-radius: 4px;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background-color: $scroll_handle;
    border-radius: 5px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background-color: $scroll_handle_hover;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background-color: $scroll_handle;
    border-radius: 5px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background-color: $scroll_handle_hover;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}
QSlider::groove:horizontal {
    height: 4px;
    background-color: $border_strong;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background-color: $accent;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
    background-color: $accent;
}
QSlider::handle:horizontal:hover {
    background-color: $accent_hover;
}
QSlider::handle:horizontal:disabled {
    background-color: $text_disabled;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
#moduleRail {
    background: transparent;
}
#moduleRail QToolButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    color: $rail_text;
    font-size: 13px;
    font-weight: 500;
    padding: 8px 10px;
}
#moduleRail QToolButton:hover {
    background-color: $rail_hover;
    color: #ffffff;
}
#moduleRail QToolButton:checked {
    background: $rail_checked_bg;
    border-color: #ffffff;
    color: $rail_checked_text;
    font-weight: 700;
}
#moduleRail QToolButton::menu-indicator {
    image: none;
}
#homeScroll, #homeContent {
    background: transparent;
    border: none;
}
#homeAccountCard {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
    border-radius: 16px;
}
#homeAccountAvatar {
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 15px;
    padding: 0px;
}
#homeAccountName {
    color: #f5f6f7;
    font-size: 22px;
    font-weight: 700;
}
#homeAccountMeta {
    color: $bw_dark_muted;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#homeAccountButton {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #e7eaee
    );
    color: #101215;
    border: 1px solid #ffffff;
    border-bottom: 3px solid #b6bcc4;
    border-radius: 10px;
    padding: 6px 16px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#homeAccountButton:hover {
    background: #ffffff;
}
QPushButton#homeAccountButton:pressed {
    background: #dfe3e8;
}
QPushButton#homeAccountButton:focus {
    border-color: #ffffff;
}
#homeSettingsCard {
    background: $bw_paper;
    border: 1px solid $bw_border;
    border-radius: 16px;
}
#homeSettingsIcon {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
    border-radius: 10px;
}
#homeVersion {
    color: $bw_muted;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#homePrimaryButton {
    background: $bw_primary_bg;
    color: $bw_primary_text;
    border: 1px solid $bw_primary_border;
    border-bottom: 3px solid $bw_primary_edge;
    border-radius: 9px;
    padding: 6px 10px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#homePrimaryButton:hover {
    background: $bw_primary_hover;
}
QPushButton#homePrimaryButton:pressed {
    background: $bw_primary_pressed;
}
QPushButton#homePrimaryButton:focus {
    border-color: $bw_primary_border;
}
QPushButton#homeSecondaryButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 9px;
    padding: 6px 10px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#homeSecondaryButton:hover {
    background: $bw_tile_hover;
}
QPushButton#homeSecondaryButton:pressed {
    background: $bw_tile_pressed;
}
QPushButton#homeSecondaryButton:focus {
    border-color: $bw_tile_border_strong;
}
#homeMetricCard {
    background: $bw_paper;
    border: 1px solid $bw_border;
    border-radius: 14px;
}
#homeMetricLabel {
    color: $bw_muted;
    font-size: 12px;
    font-weight: 600;
}
#homeMetricValue {
    color: $bw_text;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 30px;
    font-weight: 700;
}
#homeRecentCard {
    background: $bw_paper;
    border: 1px solid $bw_border;
    border-radius: 16px;
}
#homeRecentTitle {
    color: $bw_text;
    font-size: 16px;
    font-weight: 700;
}
#homeRecentCard QPushButton#linkButton {
    color: $bw_muted;
}
#homeRecentCard QPushButton#linkButton:hover {
    color: $bw_text;
}
#homeRecentEmpty {
    color: $bw_muted;
    font-size: 13px;
}
#homeRecentDate {
    color: $bw_muted;
    font-size: 13px;
}
#homeRecentQuestion {
    color: $bw_text;
    font-size: 13px;
    font-weight: 500;
}
#homeRecentBadge {
    background-color: $bw_seg_bg;
    border: 1px solid $bw_seg_border;
    border-radius: 7px;
    color: $bw_muted;
    font-size: 11px;
    font-weight: 600;
    padding: 1px 7px;
}
#homeRecentAccuracy {
    color: $bw_text;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 19px;
    font-weight: 700;
}
#homeRecentRule {
    background-color: $bw_border_soft;
    border: none;
}
#panelCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}
#gameHeader {
    background: transparent;
}
#avatarChip {
    background-color: $accent_soft;
    border: 2px solid $border;
    border-radius: 14px;
}
#avatarChip[side="black"] {
    border-color: #101114;
}
#avatarChip[side="white"] {
    border-color: #ffffff;
}
#opponentName {
    color: $text;
    font-size: 14px;
    font-weight: 600;
}
#eloBadge {
    background-color: $accent;
    color: $accent_text;
    border-radius: 9px;
    padding: 2px 9px;
    font-size: 12px;
    font-weight: 600;
}
#statusBand {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 10px;
}
#resultText {
    color: $text;
    font-size: 16px;
    font-weight: 600;
}
QPushButton#linkButton {
    background: transparent;
    border: none;
    color: $text_muted;
    padding: 2px 6px;
    font-size: 12px;
}
QPushButton#linkButton:hover {
    color: $text;
}
QPushButton#linkButton:pressed {
    color: $text;
}
#statusText {
    color: $text;
    font-weight: 600;
    font-size: 13px;
}
#statusText[error="true"] {
    color: $danger;
}
#fieldLabel {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
}
#segmentedControl {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
}
#segmentedControl QPushButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 5px 10px;
    color: $text_muted;
    min-height: 18px;
}
#segmentedControl QPushButton:hover {
    background-color: $hover;
    color: $text;
}
#segmentedControl QPushButton:checked {
    background-color: $surface;
    border-color: $border;
    color: $text;
    font-weight: 600;
}
#segmentedControl QPushButton:focus {
    border-color: $accent;
}
#positionCard {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 10px;
}
#positionName {
    font-size: 14px;
    font-weight: 600;
}
#positionMeta {
    color: $text_muted;
    font-size: 12px;
}
#previewCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}
#pickerName {
    font-size: 18px;
    font-weight: 600;
}
#pickerMeta {
    color: $text_muted;
    font-size: 12px;
}
#movesCard {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 10px;
}
#movesText {
    color: $text_muted;
    font-size: 12px;
}
#coverCard {
    background-color: $surface;
    border: 1px solid $border_strong;
    border-radius: 12px;
}
#statsBackBar {
    background: transparent;
}
#statsBackTab {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #181b1f, stop: 1 #0d0f12
    );
    border: 1px solid #0a0c0e;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    border-bottom-left-radius: 0px;
    border-bottom-right-radius: 0px;
    padding: 0px;
}
#statsBackTab:hover {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #22262c, stop: 1 #121519
    );
}
#statsBackTab:pressed {
    background: #0a0c0e;
}
#coverAvatar {
    background-color: $accent_soft;
    border: 1px solid $border;
    border-radius: 14px;
}
#coverName {
    color: $text;
    font-size: 15px;
    font-weight: 600;
}
#ringValue {
    color: $text;
    font-size: 13px;
    font-weight: 800;
}
#logCard {
    background: transparent;
    border: none;
    border-radius: 0;
}
#logCard[selecting="true"]:hover {
    background-color: $hover;
}
#logCard[selected="true"] {
    background-color: $history_selected_bg;
}
#logDate {
    color: $text_muted;
    font-size: 11px;
}
#logAccuracy {
    color: $text;
    font-size: 17px;
    font-weight: 800;
}
#statEmptyTitle {
    color: $text;
    font-size: 15px;
    font-weight: 600;
}
#historyScroll {
    background: transparent;
    border: none;
}
QCheckBox#historyCheck::indicator {
    width: 18px;
    height: 18px;
    border-radius: 9px;
}
QCheckBox#historyCheck::indicator:checked {
    background-color: $history_selected_text;
    border-color: $history_selected_text;
}
#analysisPanel {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
QTableWidget#moveTable {
    background: transparent;
    border: none;
}
QTableWidget#moveTable::item {
    border: none;
    padding: 0px;
}
QPushButton#toolButton, QPushButton#dangerTool {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0px;
    min-height: 0px;
}
QPushButton#toolButton:hover, QPushButton#dangerTool:hover {
    background-color: $hover;
    border-color: $border;
}
QPushButton#dangerTool:hover {
    background-color: $danger_soft;
    border-color: $danger;
}
QPushButton#toolButton:pressed, QPushButton#dangerTool:pressed {
    background-color: $pressed;
}
#resultStrip {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 10px;
}
#resultAccuracy {
    color: $text;
    font-size: 18px;
    font-weight: 800;
}
#resultRating {
    color: $text_muted;
    font-size: 11px;
    font-weight: 600;
}
#resultFilter {
    background: transparent;
    border: none;
}
#resultFilter QPushButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 5px;
    color: $text_muted;
    font-size: 10px;
    padding: 0px 4px;
}
#resultFilter QPushButton:hover {
    background-color: $hover;
    color: $text;
}
#resultFilter QPushButton:checked {
    background-color: $surface;
    border-color: $border;
    color: $text;
    font-weight: 600;
}
#resultChat {
    background: transparent;
    border: 1px solid $border;
    border-radius: 6px;
    color: $text_muted;
    font-size: 11px;
    padding: 0px 8px;
}
#resultChat:hover {
    background-color: $hover;
    border-color: $border_strong;
    color: $text;
}
#tallyCount {
    color: $text_muted;
    font-size: 10px;
}
#evalControls {
    background-color: $accent_soft;
    border: 1px solid $border;
    border-radius: 10px;
}
#evalControls QLabel {
    color: $text_muted;
    font-size: 12px;
}
#evalControls QCheckBox {
    font-size: 12px;
}
#evalControls QComboBox {
    padding: 2px 8px;
}
#evalValue {
    color: $text;
    font-size: 13px;
    font-weight: 600;
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 1px 9px;
}
QToolButton#variantPicker {
    background-color: $surface_alt;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 5px 28px 5px 10px;
    font-weight: 600;
}
QToolButton#variantPicker:hover {
    background-color: $hover;
    border-color: $border_strong;
}
QToolButton#variantPicker:pressed {
    background-color: $pressed;
}
QToolButton#variantPicker::menu-indicator {
    image: url("$icon_chevron_down");
    width: 12px;
    height: 12px;
    subcontrol-origin: padding;
    subcontrol-position: center right;
    right: 8px;
}
QPushButton#variantLoadButton {
    background-color: $accent;
    color: $accent_text;
    border: 1px solid $accent;
    border-radius: 6px;
    padding: 5px 10px;
    font-weight: 600;
}
QPushButton#variantLoadButton:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
QPushButton#variantLoadButton:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
QSpinBox#variantSetupSpin {
    padding: 5px 20px 5px 8px;
}
QSpinBox#variantSetupSpin::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 18px;
    background: transparent;
    border-left: 1px solid $border;
    border-top-right-radius: 6px;
}
QSpinBox#variantSetupSpin::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 18px;
    background: transparent;
    border-left: 1px solid $border;
    border-bottom-right-radius: 6px;
}
QSpinBox#variantSetupSpin::up-button:hover,
QSpinBox#variantSetupSpin::down-button:hover {
    background-color: $hover;
}
QSpinBox#variantSetupSpin::up-arrow {
    image: url("$icon_chevron_up");
    width: 9px;
    height: 9px;
}
QSpinBox#variantSetupSpin::down-arrow {
    image: url("$icon_chevron_down");
    width: 9px;
    height: 9px;
}
QMenu#variantMenu {
    background-color: $menu_bg;
    border: 1px solid $border;
    border-radius: 10px;
    padding: 6px;
}
QMenu#variantMenu::item {
    padding: 0px;
    margin: 0px;
}
#variantOption {
    background: transparent;
    border-radius: 6px;
}
#variantOption:hover {
    background-color: $hover;
}
#variantOption[selected="true"] {
    background-color: $accent_soft;
}
#boardEditBar QToolButton {
    background-color: $editbar_btn_bg;
    border: 1px solid $editbar_btn_border;
    border-radius: 6px;
    padding: 1px;
}
#boardEditBar QToolButton:hover {
    background-color: $editbar_btn_hover;
}
#boardEditBar QToolButton:checked {
    background-color: $editbar_btn_checked;
    border-color: $accent;
}
#boardEditBar QLabel {
    color: $text_muted;
}
#accountCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 16px;
}
#accountAvatar {
    background-color: $accent_soft;
    border: 1px solid $border;
    border-radius: 14px;
    padding: 0px;
    min-height: 50px;
}
#accountAvatar[clickable="true"]:hover {
    border-color: $accent;
}
#accountAvatar[clickable="true"]:pressed {
    background-color: $hover;
}
#unlockCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 16px;
}
#unlockAvatar {
    background-color: $accent_soft;
    border: 1px solid $border;
    border-radius: 22px;
}
#unlockTitle {
    color: $text;
    font-size: 17px;
    font-weight: 600;
}
#unlockBody {
    color: $text_muted;
    font-size: 12px;
}
#avatarChoice {
    background-color: $surface;
    border: 2px solid $border;
    border-radius: 16px;
    padding: 0px;
    min-height: 60px;
}
#avatarChoice:hover {
    background-color: $hover;
    border-color: $accent;
}
#avatarChoice:checked {
    background-color: $accent_soft;
    border-color: $accent;
}
#accountName {
    color: $text;
    font-size: 17px;
    font-weight: 600;
}
#accountMuted, #accountStatusLine, #accountSubtitle {
    color: $text_muted;
    font-size: 12px;
}
#accountBalanceValue {
    color: $text;
    font-size: 30px;
    font-weight: 700;
}
#accountBalanceUnit {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
}
#accountSectionTitle {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
}
#accountHint {
    color: $text_muted;
    font-size: 12px;
}
#accountDivider {
    background-color: $border;
    border: none;
}
#accountPill {
    padding: 3px 12px;
    border-radius: 8px;
    font-size: 12px;
}
#settingsNav {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#settingsNavItem {
    background: transparent;
    border: none;
    border-radius: 8px;
    color: $text_muted;
    font-size: 13px;
    min-height: 34px;
    max-height: 34px;
    padding: 0 12px;
    text-align: left;
}
#settingsNavItem:hover {
    background-color: $hover;
    color: $text;
}
#settingsNavItem:checked {
    background-color: $accent_soft;
    color: $text;
    font-weight: 600;
}
#settingsPage {
    background: transparent;
    border: none;
}
#settingsCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#settingsRowLabel {
    color: $text;
    font-size: 13px;
}
#settingsRowHint {
    color: $text_muted;
    font-size: 12px;
}
#settingsChoice {
    padding: 6px 14px;
    border-radius: 8px;
}
#settingsChoice:checked {
    background-color: $accent;
    border-color: $accent;
    color: $accent_text;
    font-weight: 600;
}
#settingsVersion {
    color: $text_muted;
    font-size: 12px;
}
#welcomePage {
    background: transparent;
}
#welcomeCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 16px;
}
#welcomeTitle {
    color: $text;
    font-size: 24px;
    font-weight: 600;
}
#welcomeSubtitle {
    color: $text_muted;
    font-size: 13px;
}
#welcomeFieldLabel {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
}
#welcomeStatus {
    color: $danger;
    font-size: 12px;
}
#welcomePage QLineEdit, #welcomePage QComboBox {
    background-color: $input_bg;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 13px;
}
#welcomePage QLineEdit:focus, #welcomePage QComboBox:focus {
    border: 1px solid $accent;
}
#welcomePrimary {
    background-color: $accent;
    color: $accent_text;
    border: 1px solid $accent;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
}
#welcomePrimary:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
#welcomePrimary:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
#welcomePrimary:disabled {
    background-color: $accent_off_bg;
    border-color: transparent;
    color: $accent_off_text;
}
#welcomeSecondary {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 9px 16px;
}
#welcomeSecondary:hover {
    background-color: $hover;
}
#welcomeSecondary:pressed {
    background-color: $pressed;
}
#welcomeSecondary:disabled {
    color: $text_disabled;
    border-color: $border;
}
#learnPage {
    background: transparent;
}
#learnSectionLabel {
    color: $text_muted;
    font-size: 13px;
    font-weight: 600;
    padding: 8px 2px 2px 2px;
}
#learnCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#learnCard:hover {
    background-color: $surface_alt;
    border-color: $border_strong;
}
#learnCardTitle {
    font-size: 16px;
    font-weight: 600;
}
#learnCardSubtitle {
    color: $text_muted;
    font-size: 12px;
}
#learnBadge {
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
}
#learnBadge[status="done"] {
    background-color: $accent;
    color: $accent_text;
}
#learnBadge[status="active"] {
    background-color: $accent_soft;
    color: $text;
}
#learnBadge[status="new"] {
    background-color: transparent;
    color: $text_muted;
    border: 1px solid $border;
}
#learnBackButton {
    background: transparent;
    border: none;
    border-radius: 16px;
    padding: 0;
}
#learnBackButton:hover {
    background-color: $hover;
}
#learnLessonTitle {
    font-size: 19px;
    font-weight: 700;
}
#learnLessonSubtitle {
    color: $text_muted;
    font-size: 12px;
}
#learnStepLabel {
    color: $text_muted;
    font-size: 11px;
}
#learnProgress {
    background-color: $accent_soft;
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}
#learnProgress::chunk {
    background-color: $accent;
    border-radius: 3px;
}
#learnPanel {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#learnNote {
    color: $text_muted;
    font-size: 13px;
}
#learnInstruction {
    font-size: 15px;
    font-weight: 600;
}
#learnFeedback {
    color: $text_muted;
    font-size: 12px;
}
#learnFeedback[state="error"] {
    color: $danger;
}
#learnFeedback[state="success"] {
    color: $accent;
    font-weight: 600;
}
#learnPrimaryButton {
    background-color: $accent;
    color: $accent_text;
    border: 1px solid $accent;
    border-radius: 8px;
    padding: 8px 22px;
    font-weight: 600;
}
#learnPrimaryButton:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
#learnPrimaryButton:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
#puzzleScroll {
    background: transparent;
    border: none;
}
#puzzleHub, #puzzleProfile, #puzzleLibrary, #puzzleTrain {
    background: transparent;
}
#puzzleHeaderTitle {
    font-size: 22px;
    font-weight: 700;
}
#puzzleHero {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#puzzleHeroTitle {
    font-size: 22px;
    font-weight: 700;
}
#puzzleHeroSub {
    color: $text_muted;
    font-size: 13px;
}
#puzzleHeroRating {
    font-size: 34px;
    font-weight: 700;
}
#puzzleHeroRatingCaption {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
    padding-bottom: 4px;
}
#puzzlePrimaryButton {
    background-color: $accent;
    color: $accent_text;
    border: 1px solid $accent;
    border-radius: 8px;
    padding: 8px 22px;
    font-weight: 600;
}
#puzzlePrimaryButton:hover {
    background-color: $accent_hover;
    border-color: $accent_hover;
}
#puzzlePrimaryButton:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
#puzzlePrimaryButton:disabled {
    background-color: $accent_off_bg;
    color: $accent_off_text;
    border-color: $border;
}
#puzzleSecondaryButton, #puzzleGhostButton {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 7px 14px;
    color: $text_muted;
}
#puzzleGhostButton {
    background: transparent;
    border-color: transparent;
}
#puzzleBackButton {
    background: transparent;
    border: none;
    border-radius: 16px;
    padding: 0;
}
#puzzleSecondaryButton:hover, #puzzleGhostButton:hover {
    background-color: $hover;
    color: $text;
}
#puzzleSecondaryButton:disabled, #puzzleGhostButton:disabled {
    color: $text_disabled;
    border-color: $border;
}
#puzzleIconButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
}
#puzzleIconButton:hover {
    background-color: $hover;
}
#puzzleIconButton:checked {
    background-color: $surface_alt;
    border-color: $border;
}
#puzzleIconButton:disabled {
    background: transparent;
}
#puzzleVoteButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
}
#puzzleVoteButton:hover {
    background-color: $hover;
}
#puzzleVoteButton:checked {
    background-color: $history_selected_bg;
}
#puzzleLinkButton {
    background: transparent;
    border: none;
    color: $text_muted;
    font-size: 13px;
    padding: 4px 2px;
}
#puzzleLinkButton:hover {
    color: $text;
}
#puzzleLinkButton:disabled {
    color: $text_disabled;
}
#puzzleSectionLabel {
    color: $text_muted;
    font-size: 13px;
    font-weight: 600;
    padding: 8px 2px 2px 2px;
}
#puzzleCollectionCard {
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 12px 12px;
    text-align: left;
}
#puzzleCollectionCard:hover {
    background-color: $hover;
}
#puzzleCollectionName {
    font-size: 14px;
    font-weight: 600;
}
#puzzleCollectionMeta {
    color: $text_muted;
    font-size: 12px;
}
#puzzleCollectionBar {
    background-color: $accent_soft;
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
}
#puzzleCollectionBar::chunk {
    background-color: $history_selected_text;
    border-radius: 2px;
}
#puzzleEmptyLabel {
    color: $text_muted;
    font-size: 13px;
    padding: 6px 2px;
}
#puzzleLibraryBox {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}
#puzzleNotice {
    color: $text_muted;
    font-size: 12px;
    padding: 2px 2px;
}
#puzzleCounterLabel {
    color: $text_muted;
    font-size: 12px;
}
#puzzleStatusTitle {
    font-size: 17px;
    font-weight: 600;
}
#puzzleStatusSub {
    color: $text_muted;
    font-size: 13px;
}
#puzzleResultDetail {
    color: $text_muted;
    font-size: 13px;
}
#puzzleLibraryCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}
#puzzleLibraryInfo {
    font-size: 16px;
    font-weight: 600;
}
#puzzleLibraryStatus {
    color: $text_muted;
    font-size: 12px;
}
#puzzleLibraryList {
    background: transparent;
    border: none;
    padding: 2px;
}
#puzzleLibraryList::item {
    border-radius: 8px;
    padding: 10px 12px;
}
#puzzleLibraryList::item:hover {
    background-color: $surface_alt;
}
#puzzleLibraryList::item:selected {
    background-color: $history_selected_bg;
    color: $history_selected_text;
}
#puzzleLibraryBar {
    background-color: $accent_soft;
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
}
#puzzleLibraryBar::chunk {
    background-color: $history_selected_text;
    border-radius: 3px;
}
#puzzleRange {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 5px 10px;
    color: $text;
}
#puzzleRetryCount {
    color: $text_muted;
    font-size: 11px;
    font-weight: 600;
}
#puzzleRangeGroup {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
}
#puzzleRangeButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 4px 9px;
    color: $text_muted;
    font-size: 12px;
}
#puzzleRangeButton:hover {
    color: $text;
}
#puzzleRangeButton:checked {
    background-color: $accent_soft;
    color: $text;
    font-weight: 600;
}
#puzzleSideCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 14px;
}
#puzzleSideDivider {
    background-color: $border;
}
#puzzleMoveBox,
#puzzleStatusCard {
    background: transparent;
    border: none;
    border-radius: 0;
}
#puzzleMoveBox QLabel#puzzleEmptyLabel {
    padding: 12px;
}
QWidget#puzzleMoveList QTableWidget {
    background: transparent;
    border: none;
    font-size: 13px;
}
#puzzleLadderCaption {
    color: $text_muted;
    font-size: 12px;
    font-weight: 600;
}
#puzzleLadderValue {
    color: $text;
    font-size: 16px;
    font-weight: 700;
}
#puzzleLadderDelta {
    font-size: 12px;
    font-weight: 600;
}
#puzzleLadderDelta[sign="up"] {
    color: $success;
}
#puzzleLadderDelta[sign="down"] {
    color: $danger;
}
#puzzleStatusCard[state="correct"] #puzzleStatusTitle,
#puzzleStatusCard[state="solved"] #puzzleStatusTitle {
    color: $success;
}
#puzzleStatusCard[state="wrong"] #puzzleStatusTitle {
    color: $danger;
}
#puzzleModeCard {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 12px;
}
#puzzleModeTitle {
    font-size: 15px;
}
#puzzleModeCard QPushButton#puzzleSecondaryButton {
    padding: 6px 14px;
}
#puzzleSettings {
    background-color: $surface_alt;
    border: 1px solid $border;
    border-radius: 12px;
}
#puzzleProfileMetrics {
    background: $bw_paper;
    border-bottom: 1px solid $bw_panel_border;
}
#puzzleProfileMetric {
    background: transparent;
    border: none;
    border-right: 1px solid $bw_border;
    border-radius: 0;
}
#puzzleProfileMetric[last="true"] {
    border-right: none;
}
#puzzleProfileMetric[action="true"]:hover {
    background-color: $hover;
}
#puzzleProfileMetric[action="true"][pressed="true"] {
    background-color: $pressed;
}
#puzzleProfileMetricIcon {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
    border-bottom: 3px solid rgba(0, 0, 0, 0.65);
    border-radius: 7px;
}
#puzzleProfileMetricTitle {
    color: $bw_text;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.2px;
}
#puzzleProfileMetricValue {
    color: $bw_text;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-weight: 700;
    letter-spacing: -2px;
}
#puzzleProfileMetric[action="true"]:disabled #puzzleProfileMetricTitle,
#puzzleProfileMetric[action="true"]:disabled #puzzleProfileMetricValue {
    color: $bw_muted;
}
#puzzleProfileHero {
    background: transparent;
    border: none;
}
#puzzleProfileHero #puzzleBackButton,
#puzzleHud #puzzleBackButton,
#learnHud #learnBackButton {
    background: $bw_tile_bg;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    min-height: 28px;
    max-height: 28px;
    padding: 0px;
}
#puzzleProfileHero #puzzleBackButton:hover,
#puzzleHud #puzzleBackButton:hover,
#learnHud #learnBackButton:hover {
    background: $bw_tile_hover;
}
#puzzleProfileHero #puzzleBackButton:pressed,
#puzzleHud #puzzleBackButton:pressed,
#learnHud #learnBackButton:pressed {
    background: $bw_tile_pressed;
}
#puzzleProfileHero #puzzleRangeGroup {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.13);
    border-radius: 9px;
}
#puzzleProfileHero #puzzleRangeButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 4px 10px;
    color: #a8afb8;
    font-size: 12.5px;
    font-weight: 600;
}
#puzzleProfileHero #puzzleRangeButton:hover {
    color: #f0f2f5;
}
#puzzleProfileHero #puzzleRangeButton:checked {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #edf0f2
    );
    color: #0c0e11;
    font-weight: 700;
}
#puzzleProfileHero #puzzleRatingCaption {
    color: #8e959f;
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.3px;
}
#puzzleProfileHero #puzzleRatingValue {
    color: #ffffff;
}
#puzzleProfileHero #puzzleEmptyLabel {
    color: #aab1b9;
    font-size: 14px;
}
#puzzleProfileNotice {
    color: #eef1f4;
    background-color: rgba(10, 12, 14, 0.90);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}
/* ===== shared black/white board navigation ===== */
QPushButton#boardNavButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 7px;
    padding: 4px;
    min-height: 24px;
}
QPushButton#boardNavButton:hover {
    background: $bw_tile_hover;
}
QPushButton#boardNavButton:pressed {
    background: $bw_tile_pressed;
}
QPushButton#boardNavButton:disabled {
    background: $bw_disabled_bg;
    border: 1px solid $bw_disabled_border;
    border-bottom: 3px solid $bw_disabled_edge;
}
QPushButton#boardNavButton[emphasized="true"]:enabled {
    background: $bw_tile_bg;
    border: 1px solid $bw_seg_checked_border;
    border-bottom: 3px solid $bw_seg_checked_border;
    color: $bw_tile_text;
}
/* ===== play page (setup + in-game) ===== */
#playPage {
    background: transparent;
}
#playPanel {
    background: transparent;
    border-left: 1px solid $bw_panel_border;
}
#playSetupCard {
    background: $bw_paper;
    border-bottom: 1px solid $bw_border;
}
#playGameCard {
    background: $bw_dark;
    border-bottom: 1px solid $bw_dark_border;
}
#playMovesCard, #playNavHost {
    background: $bw_paper;
}
#playMovesCard {
    border-bottom: 1px solid $bw_border_soft;
}
#playPanel #segmentedControl {
    background-color: $bw_seg_bg;
    border: 1px solid $bw_seg_border;
    border-radius: 8px;
}
#playPanel #segmentButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    color: $bw_muted;
    font-size: 13px;
    font-weight: 500;
    padding: 5px 8px;
    min-height: 20px;
}
#playPanel #segmentButton:hover {
    background-color: $hover;
    color: $bw_text;
}
#playPanel #segmentButton:checked {
    background: $bw_seg_checked_bg;
    border-color: $bw_seg_checked_border;
    color: $bw_seg_checked_text;
    font-weight: 700;
}
#playPanel #fieldLabel {
    color: $bw_muted;
    font-size: 12px;
    font-weight: 600;
}
#playPanel #timeCombo, #playPanel QComboBox {
    background-color: $bw_input_bg;
    border: 1px solid $bw_input_border;
    border-bottom: 3px solid $bw_input_edge;
    border-radius: 8px;
    color: $bw_text;
    padding: 5px 10px;
}
#playPanel #timeCombo {
    padding: 5px 10px 5px 30px;
}
#playPanel #positionCard {
    background-color: $bw_input_bg;
    border: 1px solid $bw_input_border;
    border-radius: 8px;
}
#playPanel QSpinBox#variantSetupSpin {
    padding: 4px 0px 4px 4px;
    font-weight: 600;
}
#playPanel QSpinBox#variantSetupSpin::up-button,
#playPanel QSpinBox#variantSetupSpin::down-button {
    width: 16px;
    border: none;
    background: transparent;
}
#playPanel QSpinBox#variantSetupSpin::up-button:hover,
#playPanel QSpinBox#variantSetupSpin::down-button:hover {
    background-color: $hover;
}
#playPanel QSpinBox#variantSetupSpin::up-arrow,
#playPanel QSpinBox#variantSetupSpin::down-arrow {
    width: 8px;
    height: 8px;
}
#playPanel #positionName {
    color: $bw_text;
    font-weight: 600;
}
#playPanel #positionMeta {
    color: $bw_muted;
}
#playSetupCard QPushButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 13px;
    font-weight: 600;
}
#playSetupCard QPushButton:hover {
    background: $bw_tile_hover;
}
#playSetupCard QPushButton:pressed {
    background: $bw_tile_pressed;
}
#playSetupCard QPushButton:disabled {
    background: $bw_disabled_bg;
    border-color: $bw_disabled_border;
    border-bottom-color: $bw_disabled_edge;
    color: $bw_disabled_text;
}
#playEloCard {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
    border-radius: 8px;
}
#playEloCard QLabel {
    color: $bw_dark_muted;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}
#playEloCard QLabel#playEloValue {
    color: #ffffff;
    font-family: Consolas;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0px;
}
#playEloCard QSlider::groove:horizontal {
    height: 6px;
    background-color: $bw_slider_track;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 3px;
}
#playEloCard QSlider::sub-page:horizontal {
    background-color: $bw_slider_fill;
    border-radius: 3px;
}
#playEloCard QSlider::handle:horizontal {
    width: 18px;
    height: 18px;
    margin: -7px 0;
    border-radius: 9px;
    background-color: $bw_slider_handle;
    border: 3px solid $bw_slider_handle_border;
}
#playSetupCard QPushButton#primaryButton {
    background: $bw_primary_bg;
    color: $bw_primary_text;
    border: 1px solid $bw_primary_border;
    border-bottom: 3px solid $bw_primary_edge;
    border-radius: 8px;
    padding: 11px 16px;
    font-size: 14px;
    font-weight: 700;
}
#playSetupCard QPushButton#primaryButton:hover {
    background: $bw_primary_hover;
}
#playSetupCard QPushButton#primaryButton:pressed {
    background: $bw_primary_pressed;
}
#playSetupCard QPushButton#primaryButton:disabled {
    background: $bw_disabled_bg;
    color: $bw_disabled_text;
    border-color: $bw_disabled_border;
    border-bottom-color: $bw_disabled_edge;
}
#playGameCard #opponentName {
    color: $bw_dark_text;
    font-size: 17px;
    font-weight: 600;
}
#playGameCard #eloBadge {
    background: transparent;
    border: none;
    color: $bw_dark_muted;
    font-family: Consolas;
    font-size: 14px;
    font-weight: 700;
    padding: 0px;
}
#playGameCard #avatarChip {
    background-color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.30);
    border-radius: 10px;
}
#playGameCard #clockBody {
    background-color: $bw_dark_soft;
    border: 1px solid $bw_dark_soft_border;
    border-radius: 9px;
}
#playGameCard #statusBand {
    background-color: $bw_dark_soft;
    border: 1px solid $bw_dark_soft_border;
    border-radius: 8px;
}
#playGameCard #statusText, #playGameCard #resultText {
    color: $bw_dark_text;
}
#playGameCard #actionRow QPushButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    min-height: 32px;
    padding: 6px 10px;
    font-size: 14px;
    font-weight: 600;
}
#playGameCard #actionRow QPushButton:hover {
    background: $bw_tile_hover;
}
#playGameCard #actionRow QPushButton:pressed {
    background: $bw_tile_pressed;
}
#playGameCard #actionRow QPushButton:disabled {
    background: $bw_dark_soft;
    border: 1px solid $bw_dark_soft_border;
    color: $bw_dark_muted;
}
#playGameCard QPushButton#primaryButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border_strong;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}
#playGameCard QPushButton#primaryButton:hover {
    background: $bw_tile_hover;
}
#playGameCard #resultArea QPushButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
}
/* ===== puzzle training ===== */
#puzzleTrainPanel {
    background: transparent;
    border-left: 1px solid $bw_panel_border;
}
#puzzleHud {
    background: $bw_dark;
    border-bottom: 1px solid $bw_dark_border;
}
#puzzleHud #puzzleLadderCaption {
    color: $bw_dark_muted;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}
#puzzleHud #puzzleLadderValue {
    color: #ffffff;
    font-family: Consolas;
    font-size: 22px;
    font-weight: 700;
}
#puzzleHud #puzzleLadderDelta {
    font-size: 12px;
    font-weight: 600;
}
#puzzleHud #puzzleLadderDelta[sign="up"] {
    color: #8ed3a8;
}
#puzzleHud #puzzleLadderDelta[sign="down"] {
    color: #e88b82;
}
#puzzleHud #puzzleCounterLabel, #puzzleHud #puzzleRetryCount {
    color: $bw_dark_muted;
    font-size: 12px;
}
#puzzleHud #puzzleRetryCount {
    font-weight: 600;
}
#puzzleHud #puzzleStatusIcon {
    background-color: #eef1f4;
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 8px;
}
#puzzleHud #puzzleStatusTitle {
    color: $bw_dark_text;
    font-size: 17px;
    font-weight: 600;
}
#puzzleHud #puzzleStatusSub, #puzzleHud #puzzleResultDetail {
    color: $bw_dark_muted;
    font-size: 13px;
}
#puzzleHud #puzzleNotice {
    color: $bw_dark_muted;
    font-size: 12px;
    padding: 2px 0px;
}
#puzzleHud #puzzleStatusCard[state="correct"] #puzzleStatusTitle,
#puzzleHud #puzzleStatusCard[state="solved"] #puzzleStatusTitle {
    color: #8ed3a8;
}
#puzzleHud #puzzleStatusCard[state="wrong"] #puzzleStatusTitle {
    color: #e88b82;
}
#puzzleHud #puzzleSecondaryButton {
    background-color: $bw_dark_soft;
    color: $bw_dark_text;
    border: 1px solid $bw_dark_soft_border;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 600;
}
#puzzleHud #puzzleSecondaryButton:hover {
    background-color: rgba(255, 255, 255, 0.12);
}
#puzzleHud #puzzleSecondaryButton:pressed {
    background-color: rgba(255, 255, 255, 0.16);
}
#puzzleHud #puzzleSecondaryButton:disabled {
    background-color: rgba(255, 255, 255, 0.03);
    border-color: rgba(255, 255, 255, 0.06);
    color: rgba(255, 255, 255, 0.36);
}
#puzzleHud #puzzlePrimaryButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}
#puzzleHud #puzzlePrimaryButton:hover {
    background: $bw_tile_hover;
}
#puzzleHud #puzzlePrimaryButton:pressed {
    background: $bw_tile_pressed;
}
#puzzleHud #puzzlePrimaryButton:disabled {
    background: $bw_dark_soft;
    border-color: $bw_dark_soft_border;
    color: $bw_dark_muted;
}
#puzzleHud #puzzleIconButton, #puzzleHud #puzzleVoteButton {
    background: transparent;
    border: 1px solid $bw_dark_soft_border;
    border-radius: 8px;
    padding: 5px;
}
#puzzleHud #puzzleIconButton:hover, #puzzleHud #puzzleVoteButton:hover {
    background-color: rgba(255, 255, 255, 0.10);
}
#puzzleHud #puzzleVoteButton:checked {
    background-color: rgba(255, 255, 255, 0.16);
    border-color: rgba(255, 255, 255, 0.30);
}
#puzzleHud #puzzleIconButton:disabled {
    background: transparent;
    border-color: rgba(255, 255, 255, 0.06);
}
#puzzleTrain #puzzleMoveBox {
    background: $bw_paper;
    border: none;
    border-bottom: 1px solid $bw_border_soft;
}
#puzzleTrain #puzzleMoveBox QLabel#puzzleEmptyLabel {
    color: $bw_muted;
    font-size: 13px;
    padding: 12px 2px;
}
#puzzleTrain #puzzleMoveList {
    background: transparent;
}
#puzzleTrain #puzzleMoveList QTableWidget {
    background: transparent;
    border: none;
    font-size: 13px;
}
#puzzleTrain #puzzleNavHost {
    background: $bw_paper;
    border: none;
}
/* ===== analysis page ===== */
#analysisPanel {
    background: transparent;
    border: none;
    border-radius: 0;
}
#analysisColumn {
    background: $bw_paper;
}
#analysisHud {
    background: transparent;
    border: none;
}
#analysisHud #evalControls {
    background: transparent;
    border: none;
    border-radius: 0;
}
#analysisRuleTile {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #edf0f3
    );
    border: 1px solid #ffffff;
    border-bottom: 3px solid #aeb6bf;
    border-radius: 10px;
}
#analysisRuleTile QToolButton#variantPicker {
    background: transparent;
    color: #0c0e11;
    border: none;
    border-top-left-radius: 9px;
    border-bottom-left-radius: 9px;
    padding: 0px 18px 0px 8px;
    font-size: 14px;
    font-weight: 700;
}
#analysisRuleTile QToolButton#variantPicker:hover {
    background-color: rgba(12, 14, 17, 0.055);
}
#analysisRuleTile QToolButton#variantPicker:pressed {
    background-color: rgba(12, 14, 17, 0.10);
}
#analysisRuleTile QToolButton#variantPicker::menu-indicator {
    image: url("$icon_chevron_down");
    width: 11px;
    height: 11px;
    subcontrol-origin: padding;
    subcontrol-position: center right;
    right: 6px;
}
#analysisRuleDivider {
    background-color: rgba(12, 14, 17, 0.17);
    border: none;
}
#analysisRuleTile QSpinBox#analysisSetupNumber {
    background: transparent;
    color: #0c0e11;
    border: none;
    padding: 0px;
    margin: 0px;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 18px;
    font-weight: 700;
    selection-background-color: rgba(12, 14, 17, 0.14);
    selection-color: #0c0e11;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::up-button,
#analysisRuleTile QSpinBox#analysisSetupNumber::down-button {
    subcontrol-origin: border;
    width: 12px;
    background: transparent;
    border: none;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::up-button {
    subcontrol-position: top right;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::down-button {
    subcontrol-position: bottom right;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::up-button:hover,
#analysisRuleTile QSpinBox#analysisSetupNumber::down-button:hover {
    background-color: rgba(12, 14, 17, 0.08);
    border-radius: 3px;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::up-arrow {
    image: url("$icon_chevron_up");
    width: 7px;
    height: 7px;
}
#analysisRuleTile QSpinBox#analysisSetupNumber::down-arrow {
    image: url("$icon_chevron_down");
    width: 7px;
    height: 7px;
}
#analysisDepthStep {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
}
#analysisDepthCaption {
    color: #8d959e;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.3px;
}
#analysisDepthValue {
    color: #ffffff;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 17px;
    font-weight: 700;
}
#analysisDepthButton {
    background-color: rgba(255, 255, 255, 0.06);
    border: none;
    border-radius: 5px;
    padding: 0px;
    color: #dde2e7;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 700;
}
#analysisDepthButton:hover {
    background-color: rgba(255, 255, 255, 0.12);
}
#analysisDepthButton:pressed {
    background-color: rgba(255, 255, 255, 0.17);
}
#analysisDepthButton:disabled {
    background-color: rgba(255, 255, 255, 0.025);
    color: rgba(255, 255, 255, 0.24);
}
#analysisHud #evalValue {
    color: #ffffff;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 46px;
    font-weight: 700;
    letter-spacing: -0.6px;
    background: transparent;
    border: none;
    padding: 0px;
}
#analysisPage {
    background: transparent;
}
#analysisToolbar QPushButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 0px;
}
#analysisToolbar QPushButton:hover {
    background: $bw_tile_hover;
}
#analysisToolbar QPushButton:pressed {
    background: $bw_tile_pressed;
}
#analysisToolbar QPushButton:disabled {
    background: $bw_disabled_bg;
    border-color: $bw_disabled_border;
    border-bottom: 3px solid $bw_disabled_edge;
}
#analysisPage #movesCard {
    background-color: $bw_input_bg;
    border: 1px solid $bw_border_soft;
    border-radius: 8px;
}
#analysisActionBar QPushButton#primaryButton,
#learnContent QPushButton#learnPrimaryButton {
    background: $bw_primary_bg;
    color: $bw_primary_text;
    border: 1px solid $bw_primary_border;
    border-bottom: 3px solid $bw_primary_edge;
    border-radius: 8px;
    padding: 10px 16px;
    font-size: 14px;
    font-weight: 700;
}
#analysisActionBar QPushButton#primaryButton:hover,
#learnContent QPushButton#learnPrimaryButton:hover {
    background: $bw_primary_hover;
}
#analysisActionBar QPushButton#primaryButton:pressed,
#learnContent QPushButton#learnPrimaryButton:pressed {
    background: $bw_primary_pressed;
}
#analysisActionBar QPushButton#primaryButton:disabled {
    background: $bw_disabled_bg;
    color: $bw_disabled_text;
    border-color: $bw_disabled_border;
    border-bottom-color: $bw_disabled_edge;
}
#analysisPage QProgressBar {
    background-color: $bw_input_bg;
    border: none;
    border-radius: 2px;
}
#analysisPage QProgressBar::chunk {
    background-color: $bw_ink;
    border-radius: 2px;
}
/* ===== learn page ===== */
#learnScroll {
    background: transparent;
    border: none;
}
#learnPage {
    background: transparent;
}
#learnSectionLabel {
    color: $bw_text;
    font-size: 15px;
    font-weight: 600;
    padding: 0px 2px;
}
#learnSectionRule {
    background-color: $bw_border_soft;
    border: none;
}
#learnCard {
    background: $bw_paper;
    border: 1px solid $bw_border;
    border-radius: 14px;
}
#learnCard:hover {
    background: $bw_tile_hover;
    border-color: $bw_border_strong;
}
#learnCardTitle {
    color: $bw_text;
    font-size: 19px;
    font-weight: 600;
}
#learnCardSubtitle {
    color: $bw_muted;
    font-size: 13px;
}
#learnCardIcon {
    border-radius: 13px;
}
#learnCardIcon[tile="dark"] {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
}
#learnCardIcon[tile="light"] {
    background-color: $bw_input_bg;
    border: 1px solid $bw_input_border;
}
#learnBadge {
    border-radius: 13px;
    padding: 3px 11px;
    font-size: 12px;
    font-weight: 600;
}
#learnBadge[status="done"] {
    background: $bw_primary_bg;
    color: $bw_primary_text;
    border: 1px solid $bw_primary_border;
}
#learnBadge[status="active"] {
    background-color: $bw_seg_bg;
    color: $bw_text;
    border: 1px solid $bw_seg_border;
}
#learnBadge[status="new"] {
    background-color: transparent;
    color: $bw_muted;
    border: 1px solid $bw_border;
}
#learnDetail {
    background: transparent;
}
#learnDetailPanel {
    background: transparent;
    border-left: 1px solid $bw_panel_border;
}
#learnHud {
    background: $bw_dark;
    border-bottom: 1px solid $bw_dark_border;
}
#learnHud #learnLessonTitle {
    color: $bw_dark_text;
    font-size: 18px;
    font-weight: 600;
}
#learnHud #learnLessonSubtitle {
    color: $bw_dark_muted;
    font-size: 12px;
}
#learnHud #learnStepLabel {
    color: $bw_dark_muted;
    font-size: 11px;
    font-weight: 600;
}
#learnHud #learnProgress {
    background-color: rgba(255, 255, 255, 0.16);
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
}
#learnHud #learnProgress::chunk {
    background-color: #ffffff;
    border-radius: 3px;
}
#learnContent {
    background: $bw_paper;
}
#learnContent #learnNote {
    color: $bw_muted;
    font-size: 13px;
}
#learnContent #learnInstruction {
    color: $bw_text;
    font-size: 15px;
    font-weight: 600;
}
#learnContent #learnFeedback {
    color: $bw_muted;
    font-size: 12px;
}
#learnContent #learnFeedback[state="error"] {
    color: $danger;
}
#learnContent #learnFeedback[state="success"] {
    color: $success;
    font-weight: 600;
}
/* ===== puzzle library ===== */
#puzzleLibrary {
    background: transparent;
}
#puzzleLibraryScroll {
    background: transparent;
    border: none;
}
#puzzleLibraryViewport, #puzzleLibraryContent {
    background: $bw_paper;
}
#puzzleLibraryTitle {
    color: #ffffff;
    font-size: 42px;
    font-weight: 700;
    letter-spacing: 3px;
}
#puzzleLibraryBack, #puzzleLibraryNav {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #edf0f3
    );
    border: 1px solid #ffffff;
    border-bottom: 3px solid #aeb6bf;
    border-radius: 8px;
    padding: 0px;
}
#puzzleLibraryBack:hover, #puzzleLibraryNav:hover {
    background: #ffffff;
}
#puzzleLibraryBack:pressed, #puzzleLibraryNav:pressed {
    background: #e4e8eb;
}
#puzzleLibraryNav:disabled {
    background: rgba(255, 255, 255, 0.08);
    border-color: rgba(255, 255, 255, 0.16);
    border-bottom-color: rgba(255, 255, 255, 0.10);
}
#puzzleLibraryImport {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #edf0f3
    );
    color: #0c0e11;
    border: 1px solid #ffffff;
    border-bottom: 3px solid #aeb6bf;
    border-radius: 8px;
    padding: 0px 17px;
    font-size: 13.5px;
    font-weight: 700;
}
#puzzleLibraryImport:hover {
    background: #ffffff;
}
#puzzleLibraryImport:pressed {
    background: #e4e8eb;
}
#puzzleLibraryImport:disabled {
    background: rgba(255, 255, 255, 0.08);
    border-color: rgba(255, 255, 255, 0.14);
    color: rgba(255, 255, 255, 0.38);
}
#puzzleLibraryDelete {
    background-color: rgba(255, 255, 255, 0.055);
    color: #e3e7eb;
    border: 1px solid rgba(255, 255, 255, 0.17);
    border-radius: 8px;
    padding: 0px 17px;
    font-size: 13.5px;
    font-weight: 600;
}
#puzzleLibraryDelete:hover {
    background-color: rgba(255, 255, 255, 0.10);
}
#puzzleLibraryDelete:pressed {
    background-color: rgba(255, 255, 255, 0.14);
}
#puzzleLibraryDelete:disabled {
    color: rgba(255, 255, 255, 0.35);
    border-color: rgba(255, 255, 255, 0.08);
}
#puzzleLibraryIndex {
    color: $bw_muted;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 24px;
    font-weight: 600;
}
#puzzleLibraryName {
    color: $bw_text;
    font-size: 20px;
    font-weight: 700;
}
#puzzleLibraryMeta {
    color: $bw_muted;
    font-size: 12.5px;
}
#puzzleLibraryPercent {
    color: $bw_text;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 13.5px;
    font-weight: 700;
}
#puzzleLibraryItem[selected="true"] #puzzleLibraryIndex {
    color: rgba(255, 255, 255, 0.38);
}
#puzzleLibraryItem[selected="true"] #puzzleLibraryName {
    color: #ffffff;
    font-size: 21px;
}
#puzzleLibraryItem[selected="true"] #puzzleLibraryMeta {
    color: #a1a8b0;
}
#puzzleLibraryItem[selected="true"] #puzzleLibraryPercent {
    color: #ffffff;
}
#puzzleLibraryDetail {
    background: transparent;
    border: none;
}
#puzzleLibraryStepLabel {
    color: #8d959e;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.4px;
}
#puzzleLibraryJumpEdit {
    background-color: rgba(255, 255, 255, 0.055);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 8px;
    padding: 0px;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 27px;
    font-weight: 700;
    selection-background-color: rgba(255, 255, 255, 0.25);
    selection-color: #ffffff;
}
#puzzleLibraryJumpEdit:focus {
    border-color: rgba(255, 255, 255, 0.46);
}
#puzzleLibraryJumpEdit:disabled {
    color: rgba(255, 255, 255, 0.35);
}
#puzzleLibraryJumpTotal {
    color: #8f97a1;
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 18px;
    font-weight: 600;
}
#puzzleLibraryJump {
    background-color: rgba(255, 255, 255, 0.055);
    color: #f1f3f5;
    border: 1px solid rgba(255, 255, 255, 0.23);
    border-radius: 8px;
    padding: 0px 17px;
    font-size: 13px;
    font-weight: 600;
}
#puzzleLibraryJump:hover {
    background-color: rgba(255, 255, 255, 0.10);
}
#puzzleLibraryJump:pressed {
    background-color: rgba(255, 255, 255, 0.14);
}
#puzzleLibraryJump:disabled {
    color: rgba(255, 255, 255, 0.35);
    border-color: rgba(255, 255, 255, 0.10);
}
#puzzleLibraryStart {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffffff, stop: 1 #edf0f3
    );
    color: #0c0e11;
    border: 1px solid #ffffff;
    border-bottom: 3px solid #a6aeb8;
    border-radius: 10px;
    min-height: 54px;
    max-height: 54px;
    padding: 0px;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 0.5px;
}
#puzzleLibraryStart:hover {
    background: #ffffff;
}
#puzzleLibraryStart:pressed {
    background: #e4e8eb;
}
#puzzleLibraryStart:disabled {
    background: rgba(255, 255, 255, 0.08);
    color: rgba(255, 255, 255, 0.35);
    border-color: rgba(255, 255, 255, 0.12);
    border-bottom-color: rgba(255, 255, 255, 0.08);
}
#puzzleLibraryEmptyState {
    background: transparent;
    border: none;
}
#puzzleLibraryInfo {
    color: $bw_text;
    font-size: 20px;
    font-weight: 700;
}
#puzzleLibraryHint {
    color: $bw_muted;
    font-size: 13px;
}
#puzzleLibraryStatusBar {
    background: $bw_paper;
    border-bottom: 1px solid $bw_border;
}
#puzzleLibraryStatus {
    color: $bw_muted;
    font-size: 12px;
}
/* ===== puzzle hub ===== */
#puzzleScroll {
    background: transparent;
    border: none;
}
#puzzleStage {
    background: $bw_dark;
}
#puzzleStage QLabel#puzzleHeroTitle {
    color: #f5f6f8;
    font-size: 18px;
    font-weight: 600;
}
#puzzleStage #puzzleHeroRatingCaption {
    color: $bw_dark_muted;
    font-size: 12px;
    font-weight: 500;
}
#puzzleStage #puzzleHeroRating {
    color: #ffffff;
    font-family: Consolas;
    font-size: 104px;
    font-weight: 700;
    letter-spacing: -2px;
}
#puzzleStage #puzzleHeroSub {
    color: $bw_dark_muted;
    font-size: 12px;
}
#puzzleStageGear {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 9px;
    padding: 0px;
}
#puzzleStageGear:hover {
    background-color: rgba(255, 255, 255, 0.10);
}
#puzzleStageGear:checked {
    background-color: rgba(255, 255, 255, 0.15);
}
#puzzleStage QPushButton#puzzlePrimaryButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid #ffffff;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 9px;
    padding: 0px 12px;
    font-size: 14px;
    font-weight: 700;
}
#puzzleStage QPushButton#puzzlePrimaryButton:hover {
    background: $bw_tile_hover;
}
#puzzleStage QPushButton#puzzlePrimaryButton:pressed {
    background: $bw_tile_pressed;
}
#puzzleStage QPushButton#puzzlePrimaryButton:disabled {
    background: rgba(255, 255, 255, 0.10);
    border-color: rgba(255, 255, 255, 0.10);
    color: rgba(255, 255, 255, 0.45);
}
#puzzleStage QPushButton#puzzleGhostButton {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 9px;
    color: #cfd4da;
    padding: 0px 12px;
    font-size: 14px;
    font-weight: 600;
}
#puzzleStage QPushButton#puzzleGhostButton:hover {
    background-color: rgba(255, 255, 255, 0.10);
}
#puzzleStage QPushButton#puzzleSecondaryButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 9px;
    padding: 0px 18px;
    font-size: 14px;
    font-weight: 600;
}
#puzzleStage #puzzleSettings {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 10px;
}
#puzzleStage #puzzleSettings QLabel {
    color: #cfd4da;
}
#puzzleStage #puzzleSettings QCheckBox {
    color: #f5f6f8;
    font-size: 13px;
    spacing: 8px;
}
#puzzleStage #puzzleSettings QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid rgba(255, 255, 255, 0.34);
    border-radius: 4px;
    background-color: rgba(255, 255, 255, 0.06);
}
#puzzleStage #puzzleSettings QCheckBox::indicator:hover {
    border-color: rgba(255, 255, 255, 0.62);
}
#puzzleStage #puzzleSettings QCheckBox::indicator:checked {
    background-color: #ffffff;
    border-color: #ffffff;
    image: url("$icon_check_dark");
}
#puzzleSettingsPopupFrame {
    background: transparent;
    border: none;
}
QListWidget#puzzleSettingsList {
    background-color: $surface_alt;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget#puzzleSettingsList::item {
    padding: 4px 8px;
    border-radius: 5px;
    color: $text;
}
QListWidget#puzzleSettingsList::item:hover {
    background-color: $hover;
    color: $text;
}
QListWidget#puzzleSettingsList::item:selected {
    background-color: $accent_soft;
    color: $text;
}
#puzzleSheet {
    background: $bw_paper;
    border-left: 1px solid $bw_panel_border;
}
#puzzleSheet #puzzleDailyCard,
#puzzleSheet #puzzleChallengeCard,
#puzzleSheet #puzzleRecordsCard {
    border-bottom: 1px solid $bw_border;
}
#puzzleSheet #puzzleModeIcon {
    background: $bw_dark;
    border: 1px solid $bw_dark_border;
    border-radius: 8px;
}
#puzzleSheet #puzzleModeTitle {
    color: $bw_text;
    font-size: 18px;
    font-weight: 600;
}
#puzzleSheet #puzzleModeButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 0px 18px;
    font-size: 13.5px;
    font-weight: 600;
}
#puzzleSheet #puzzleModeButton:hover {
    background: $bw_tile_hover;
}
#puzzleSheet #puzzleModeButton:pressed {
    background: $bw_tile_pressed;
}
#puzzleSheet #puzzleModeButton[primary="true"],
#puzzleSheet #puzzleChallengeCard QPushButton#puzzleModeButton {
    background: $bw_primary_bg;
    color: $bw_primary_text;
    border: 1px solid $bw_primary_border;
    border-bottom: 3px solid $bw_primary_edge;
    font-weight: 700;
}
#puzzleSheet #puzzleModeButton[primary="true"]:hover,
#puzzleSheet #puzzleChallengeCard QPushButton#puzzleModeButton:hover {
    background: $bw_primary_hover;
}
#puzzleSheet #puzzleModeButton[primary="true"]:pressed,
#puzzleSheet #puzzleChallengeCard QPushButton#puzzleModeButton:pressed {
    background: $bw_primary_pressed;
}
#puzzleChallengeCombo {
    background-color: $bw_input_bg;
    border: 1px solid $bw_input_border;
    border-bottom: 3px solid $bw_input_edge;
    border-radius: 8px;
    color: $bw_text;
    padding: 4px 28px 4px 12px;
    font-size: 13.5px;
    font-weight: 600;
}
#puzzleLibraryBox {
    background: transparent;
    border: none;
}
#puzzleLibraryEmpty {
    border: 1px dashed $bw_border_strong;
    border-radius: 10px;
    background-color: $bw_input_bg;
}
#puzzleImportButton {
    background: $bw_tile_bg;
    color: $bw_tile_text;
    border: 1px solid $bw_tile_border;
    border-bottom: 3px solid $bw_tile_edge;
    border-radius: 8px;
    padding: 0px 22px;
    font-size: 13.5px;
    font-weight: 600;
}
#puzzleImportButton:hover {
    background: $bw_tile_hover;
}
#puzzleImportButton:pressed {
    background: $bw_tile_pressed;
}
"""
)

_CHECK_ICONS = {
    LIGHT: ("assets", "icons", "check.svg"),
    DARK: ("assets", "icons", "check_dark.svg"),
}
_CHEVRON_PATH = ("assets", "icons", "chevron_down.svg")
_CHEVRON_UP_PATH = ("assets", "icons", "chevron_up.svg")


def _icon_url(parts):
    return resource_path(*parts).replace("\\", "/")


def _stylesheet(theme):
    tokens = dict(_TOKENS[theme])
    tokens["icon_check"] = _icon_url(_CHECK_ICONS[theme])
    tokens["icon_check_dark"] = _icon_url(("assets", "icons", "check_dark.svg"))
    tokens["icon_chevron_down"] = _icon_url(_CHEVRON_PATH)
    tokens["icon_chevron_up"] = _icon_url(_CHEVRON_UP_PATH)
    return _TEMPLATE.substitute(tokens)


def token_color(theme, name):
    return _TOKENS.get(theme, _TOKENS[LIGHT])[name]


def _palette(theme):
    tokens = _TOKENS[theme]
    palette = QPalette()
    role = QPalette.ColorRole
    group = QPalette.ColorGroup
    palette.setColor(role.Window, QColor(tokens["bg"]))
    palette.setColor(role.WindowText, QColor(tokens["text"]))
    palette.setColor(role.Base, QColor(tokens["bg"]))
    palette.setColor(role.AlternateBase, QColor(tokens["bg"]).lighter(106))
    palette.setColor(role.Text, QColor(tokens["text"]))
    palette.setColor(role.Button, QColor(tokens["bg"]))
    palette.setColor(role.ButtonText, QColor(tokens["text"]))
    palette.setColor(role.BrightText, QColor(tokens["text"]))
    palette.setColor(role.Highlight, QColor(tokens["accent"]))
    palette.setColor(role.HighlightedText, QColor(tokens["accent_text"]))
    palette.setColor(role.PlaceholderText, QColor(tokens["text_muted"]))
    palette.setColor(role.ToolTipBase, QColor(tokens["bg"]))
    palette.setColor(role.ToolTipText, QColor(tokens["text"]))
    palette.setColor(role.Link, QColor(tokens["text"]))
    palette.setColor(group.Disabled, role.Text, QColor(tokens["text_disabled"]))
    palette.setColor(group.Disabled, role.WindowText, QColor(tokens["text_disabled"]))
    palette.setColor(group.Disabled, role.ButtonText, QColor(tokens["text_disabled"]))
    palette.setColor(group.Disabled, role.Highlight, QColor(tokens["border"]))
    palette.setColor(group.Disabled, role.HighlightedText, QColor(tokens["text_muted"]))
    return palette


LIGHT_STYLESHEET = _stylesheet(LIGHT)
DARK_STYLESHEET = _stylesheet(DARK)


def apply_theme(app, theme):
    if theme not in _TOKENS:
        theme = LIGHT
    app.setStyle("Fusion")
    app.setPalette(_palette(theme))
    app.setStyleSheet(LIGHT_STYLESHEET if theme == LIGHT else DARK_STYLESHEET)


def danger_color(theme):
    """The danger (destructive action) tint for the given theme."""
    return _TOKENS.get(theme, _TOKENS[LIGHT])["danger"]


def muted_color(theme):
    """The muted text tint, for de-emphasised list content."""
    return _TOKENS.get(theme, _TOKENS[LIGHT])["text_muted"]


def accent_color(theme):
    """The selected/accent tint used by lists and current-row marks."""
    return _TOKENS.get(theme, _TOKENS[LIGHT])["history_selected_text"]


def paint_dark_backdrop(
    painter,
    width,
    height,
    *,
    gradient_end=None,
    stops=((0.0, "#17191d"), (0.55, "#0d0f12"), (1.0, "#0a0c0e")),
    glow_center=(0.84, 0.28),
    glow_radius=None,
    glow_stops=((0.0, 12), (0.7, 0)),
    streak_alpha=7,
    border_alpha=0,
):
    """Fill a dark panel with the shared gradient, glow and diagonal texture."""
    width = max(1, width)
    height = max(1, height)
    rect = QRectF(0, 0, width, height)
    end = gradient_end or (width, height)
    base = QLinearGradient(0, 0, end[0], end[1])
    for position, color in stops:
        base.setColorAt(position, QColor(color))
    painter.fillRect(rect, base)
    radius = glow_radius if glow_radius is not None else width * 0.42
    glow = QRadialGradient(
        QPointF(width * glow_center[0], height * glow_center[1]),
        radius,
    )
    for position, alpha in glow_stops:
        glow.setColorAt(position, QColor(255, 255, 255, alpha))
    painter.fillRect(rect, glow)
    pen = QPen(QColor(255, 255, 255, streak_alpha))
    pen.setWidth(1)
    painter.setPen(pen)
    for offset in range(0, width + height + 1, 9):
        painter.drawLine(offset, 0, offset - height, height)
    if border_alpha:
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha)))
        painter.drawLine(0, height - 1, width, height - 1)
