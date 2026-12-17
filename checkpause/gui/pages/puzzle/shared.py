import math
from xml.sax.saxutils import escape

from PySide6.QtCore import QByteArray, QSize, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from checkpause.core.chess_board import Board as RulesBoard
from checkpause.core.pieces import WHITE, Move
from checkpause.data.puzzles import (
    MISTAKES_ID,
    solved_keys,
)
from checkpause.gui.icons import action_icon
from checkpause.gui.theme import LIGHT, token_color
from checkpause.i18n import t


def _collection_name(collection, language):
    if getattr(collection, "id", "") == MISTAKES_ID:
        return t("puzzle_home_mistakes", language)
    if collection.builtin:
        return t("puzzle_builtin_name", language)
    return collection.name


def _solution_text(fen, moves, opponent_first=False):
    """The movable line as SAN, so the result panel reads like a game.

    With ``opponent_first`` the first move is the opponent's setup, not part of
    what the solver had to find; apply it but leave it out of the label.
    """
    board = RulesBoard(fen)
    move_list = list(moves or [])
    start = 0
    if opponent_first and move_list:
        try:
            setup = Move.from_uci(str(move_list[0]))
        except ValueError:
            setup = None
        if setup is not None and setup in board.legal_moves:
            board.push(setup)
            start = 1
    parts = []
    for uci in move_list[start:]:
        try:
            move = Move.from_uci(str(uci))
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        san = board.san(move)
        if board.turn == WHITE:
            parts.append(f"{board.fullmove_number}.{san}")
        else:
            parts.append(san)
        board.push(move)
    return " ".join(parts)


_THEME_NAMES = {
    "advancedPawn": ("进阶兵", "Advanced pawn"),
    "advantage": ("占据优势", "Advantage"),
    "anastasiaMate": ("阿纳斯塔西娅杀", "Anastasia's mate"),
    "arabianMate": ("阿拉伯杀", "Arabian mate"),
    "attackingF2F7": ("攻击 f2/f7", "Attacking f2/f7"),
    "attraction": ("吸引", "Attraction"),
    "backRankMate": ("底线杀", "Back-rank mate"),
    "baldwinMate": ("鲍德温杀", "Baldwin's mate"),
    "bishopEndgame": ("象残局", "Bishop endgame"),
    "bodenMate": ("博登杀", "Boden's mate"),
    "capturingDefender": ("消灭防守者", "Capturing the defender"),
    "castling": ("易位", "Castling"),
    "clearance": ("清线", "Clearance"),
    "collinearMove": ("共线移动", "Collinear move"),
    "crushing": ("碾压", "Crushing"),
    "defensiveMove": ("防守着", "Defensive move"),
    "deflection": ("引离", "Deflection"),
    "discoveredAttack": ("发现攻击", "Discovered attack"),
    "doubleBishopMate": ("双象杀", "Double-bishop mate"),
    "doubleCheck": ("双将", "Double check"),
    "dovetailMate": ("燕尾杀", "Dovetail mate"),
    "endgame": ("残局", "Endgame"),
    "enPassant": ("吃过路兵", "En passant"),
    "epauletteMate": ("肩章杀", "Epaulette mate"),
    "equality": ("均势", "Equality"),
    "exposedKing": ("暴露的王", "Exposed king"),
    "fork": ("捉双", "Fork"),
    "grecoMate": ("格雷科杀", "Greco's mate"),
    "hangingPiece": ("悬子", "Hanging piece"),
    "hookMate": ("钩杀", "Hook mate"),
    "interference": ("阻断", "Interference"),
    "intermezzo": ("中间着", "Intermezzo"),
    "killBoxMate": ("杀棋盒", "Kill-box mate"),
    "kingEndgame": ("王残局", "King endgame"),
    "kingsideAttack": ("王翼进攻", "Kingside attack"),
    "knightEndgame": ("马残局", "Knight endgame"),
    "long": ("长题", "Long puzzle"),
    "mate": ("将杀", "Mate"),
    "mateIn1": ("一步杀", "Mate in 1"),
    "mateIn2": ("两步杀", "Mate in 2"),
    "mateIn3": ("三步杀", "Mate in 3"),
    "mateIn4": ("四步杀", "Mate in 4"),
    "mateIn5": ("五步杀", "Mate in 5"),
    "middlegame": ("中局", "Middlegame"),
    "morphysMate": ("摩尔菲杀", "Morphy's mate"),
    "oneMove": ("一步题", "One move"),
    "opening": ("开局", "Opening"),
    "operaMate": ("歌剧杀", "Opera mate"),
    "overloading": ("过载", "Overloading"),
    "pawnEndgame": ("兵残局", "Pawn endgame"),
    "pin": ("牵制", "Pin"),
    "promotion": ("升变", "Promotion"),
    "queenEndgame": ("后残局", "Queen endgame"),
    "queenRookEndgame": ("后车残局", "Queen and rook endgame"),
    "queensideAttack": ("后翼进攻", "Queenside attack"),
    "quietMove": ("静着", "Quiet move"),
    "rookEndgame": ("车残局", "Rook endgame"),
    "sacrifice": ("弃子", "Sacrifice"),
    "sharpMate": ("尖锐杀", "Sharp mate"),
    "short": ("短题", "Short puzzle"),
    "skewer": ("串击", "Skewer"),
    "smotheredMate": ("闷杀", "Smothered mate"),
    "stalemate": ("逼和", "Stalemate"),
    "supportedMate": ("有援杀", "Supported mate"),
    "trapping": ("困子", "Trapping"),
    "underPromotion": ("低升变", "Underpromotion"),
    "undervaluedPiece": ("低估棋子", "Undervalued piece"),
    "veryLong": ("超长题", "Very long puzzle"),
    "vukovicMate": ("武科维奇杀", "Vukovic mate"),
    "xRay": ("X 射线", "X-ray"),
    "zugzwang": ("迫走", "Zugzwang"),
}


def _theme_name(theme, language):
    pair = _THEME_NAMES.get(str(theme))
    if pair is None:
        text = str(theme).replace("_", " ")
        text = "".join(" " + char.lower() if char.isupper() else char for char in text).strip()
        return text or "—"
    return pair[0] if language.startswith("zh") else pair[1]


class _NoticeMixin:
    """Show or hide the view's inline notice label."""

    def set_notice(self, text=""):
        self._notice.setText(text or "")
        self._notice.setVisible(bool(text))


class _CardBase(QFrame):
    def __init__(self, caption_key, parent=None):
        super().__init__(parent)
        self._caption_key = caption_key
        self.value = QLabel("—")
        self.value.setObjectName("puzzleStatValue")
        self.caption = QLabel()
        self.caption.setObjectName("puzzleStatCaption")

    def set_value(self, value):
        self.value.setText("—" if value is None else str(value))

    def retranslate(self, language):
        self.caption.setText(t(self._caption_key, language))


class _StatCard(_CardBase):
    def __init__(self, caption_key, parent=None):
        super().__init__(caption_key, parent)
        self.setObjectName("puzzleStatCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(2)
        layout.addWidget(self.value)
        layout.addWidget(self.caption)


class _ActionCard(_CardBase):
    clicked = Signal()

    def __init__(self, caption_key, parent=None):
        super().__init__(caption_key, parent)
        self.setObjectName("puzzleActionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.value.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        arrow = QLabel("→")
        arrow.setObjectName("puzzleActionArrow")
        arrow.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        meta = QHBoxLayout()
        meta.setContentsMargins(0, 0, 0, 0)
        meta.setSpacing(6)
        meta.addWidget(self.caption)
        meta.addStretch(1)
        meta.addWidget(arrow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(2)
        layout.addWidget(self.value)
        layout.addLayout(meta)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(event)


_RADAR_RINGS = 6


_RADAR_PLACEHOLDER_VERTICES = 9


_RADAR_PLACEHOLDER = 3 / _RADAR_RINGS


def _svg_color(value):
    text = str(value).strip()
    if text.startswith("rgba(") and text.endswith(")"):
        parts = [part.strip() for part in text[5:-1].split(",")]
        if len(parts) == 4:
            try:
                red, green, blue = (max(0, min(255, int(part))) for part in parts[:3])
                alpha = max(0.0, min(1.0, float(parts[3])))
            except ValueError:
                return "#000000", 1.0
            return f"#{red:02x}{green:02x}{blue:02x}", alpha
    return text, 1.0


class _ThemeRadar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = LIGHT
        self._dark = False
        self._language = "zh-CN"
        self._entries = []
        self._labels = []
        self._svg_cache = None
        self.setObjectName("puzzleThemeRadar")
        self.setMinimumWidth(420)
        self.setFixedHeight(430)
        self.setMaximumWidth(680)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(640, 430)

    def set_theme(self, theme):
        self._theme = theme
        self._svg_cache = None
        self.update()

    def set_dark(self, dark):
        self._dark = bool(dark)
        self._svg_cache = None
        self.setMouseTracking(not self._dark)
        if self._dark:
            self.setToolTip("")
        self.update()

    def set_entries(self, entries, labels, language):
        self._entries = list(entries)
        self._labels = list(labels)
        self._language = language
        self._svg_cache = None
        self.update()

    def resizeEvent(self, event):
        self._svg_cache = None
        super().resizeEvent(event)

    def is_placeholder(self):
        return len(self._entries) < 3 or any(
            entry.get("performance") is None for entry in self._entries
        )

    def _scale(self):
        values = [float(entry["performance"]) for entry in self._entries]
        low = min(values)
        high = max(values)
        for step in (50, 100, 150, 200, 250, 300, 400, 500):
            lower = math.floor((low - 100) / step) * step
            if high + 100 <= lower + _RADAR_RINGS * step:
                return lower, step
        return math.floor((low - 100) / 500) * 500, 500

    def _geometry(self):
        width = self.width()
        height = self.height()
        center = (width / 2, height / 2)
        if self._dark:
            radius = max(40.0, min(width / 2 - 106, height / 2 - 84))
        else:
            radius = max(60.0, min(width / 2 - 105, height / 2 - 44))
        return center, radius

    @staticmethod
    def _vertex(center, radius, index, count, fraction=1.0):
        angle = -math.pi / 2 + 2 * math.pi * index / count
        return (
            center[0] + math.cos(angle) * radius * fraction,
            center[1] + math.sin(angle) * radius * fraction,
        )

    @staticmethod
    def _points(center, radius, count, fractions):
        return " ".join(
            f"{x:.1f},{y:.1f}"
            for x, y in (
                _ThemeRadar._vertex(center, radius, index, count, fractions[index])
                for index in range(count)
            )
        )

    def _text(self, x, y, value, color, size, anchor, weight=None):
        family = escape(self.font().family())
        weight_attr = f' font-weight="{weight}"' if weight else ""
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}"'
            f' font-family="{family}" text-anchor="{anchor}"{weight_attr}>'
            f"{escape(value)}</text>"
        )

    def _svg_palette(self):
        if self._dark:
            return {
                "dark": True,
                "accent": "#ffffff",
                "border": "#ffffff",
                "border_alpha": 0.08,
                "muted": "#8d959e",
                "text": "#f0f2f5",
                "surface": "#14171b",
                "surface_alpha": 1.0,
            }
        border, border_alpha = _svg_color(token_color(self._theme, "border"))
        surface, surface_alpha = _svg_color(token_color(self._theme, "surface"))
        return {
            "dark": False,
            "accent": token_color(self._theme, "accent"),
            "border": border,
            "border_alpha": border_alpha,
            "muted": token_color(self._theme, "text_muted"),
            "text": token_color(self._theme, "text"),
            "surface": surface,
            "surface_alpha": surface_alpha,
        }

    def _radar_grid_parts(self, center, radius, count, palette):
        dark = palette["dark"]
        accent = palette["accent"]
        border = palette["border"]
        border_alpha = palette["border_alpha"]
        parts = []
        for ring in range(_RADAR_RINGS, 0, -1):
            points = self._points(center, radius, count, [ring / _RADAR_RINGS] * count)
            parts.append(f'<polygon points="{points}" fill="{accent}" fill-opacity="0.012"/>')
        for ring in range(1, _RADAR_RINGS + 1):
            points = self._points(center, radius, count, [ring / _RADAR_RINGS] * count)
            outer = ring == _RADAR_RINGS
            if dark:
                ring_alpha = 0.26 if outer else 0.115
            else:
                ring_alpha = border_alpha * (2.0 if outer else 1.5)
            stroke_width = 1.4 if outer else 1.0
            parts.append(
                f'<polygon points="{points}" fill="none" stroke="{border}"'
                f' stroke-opacity="{min(1.0, ring_alpha):.2f}" stroke-width="{stroke_width}"/>'
            )
        spoke_alpha = 0.075 if dark else min(1.0, border_alpha * 1.2)
        parts.append(f'<g stroke="{border}" stroke-opacity="{spoke_alpha:.2f}" stroke-width="1">')
        for index in range(count):
            x, y = self._vertex(center, radius, index, count)
            parts.append(
                f'<line x1="{center[0]:.1f}" y1="{center[1]:.1f}"' f' x2="{x:.1f}" y2="{y:.1f}"/>'
            )
        parts.append("</g>")
        return parts

    def _radar_data_parts(self, center, radius, count, fractions, lower, step, palette):
        dark = palette["dark"]
        accent = palette["accent"]
        muted = palette["muted"]
        surface = palette["surface"]
        surface_alpha = palette["surface_alpha"]
        points = self._points(center, radius, count, fractions)
        parts = []
        if dark:
            parts.append(
                f'<polygon points="{points}" fill="none" stroke="{accent}"'
                ' stroke-opacity="0.18" stroke-width="9" stroke-linejoin="round"/>'
            )
            parts.append(
                f'<polygon points="{points}" fill="url(#area)" stroke="{accent}"'
                ' stroke-width="2.8" stroke-linejoin="round"/>'
            )
        else:
            parts.append(
                f'<g transform="translate(0, 4)">'
                f'<polygon points="{points}" fill="{accent}" fill-opacity="0.10"/></g>'
            )
            parts.append(
                f'<polygon points="{points}" fill="none" stroke="{accent}"'
                ' stroke-opacity="0.14" stroke-width="9" stroke-linejoin="round"/>'
            )
            parts.append(
                f'<polygon points="{points}" fill="url(#area)" stroke="{accent}"'
                ' stroke-width="2.4" stroke-linejoin="round"/>'
            )
        for index, fraction in enumerate(fractions):
            if fraction <= 0:
                continue
            x, y = self._vertex(center, radius, index, count, fraction)
            if dark:
                parts.append(
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8.5" fill="#ffffff"'
                    ' fill-opacity="0.16"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="#ffffff"'
                    f' stroke="{surface}" stroke-opacity="1" stroke-width="1.4"/>'
                )
            else:
                parts.append(
                    f'<circle cx="{x:.1f}" cy="{y + 1.4:.1f}" r="4.6"'
                    f' fill="{accent}" fill-opacity="0.16"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{accent}"'
                    f' stroke="{surface}" stroke-opacity="{surface_alpha:.2f}"'
                    ' stroke-width="1.6"/>'
                )
        if dark:
            return parts
        for ring in range(1, _RADAR_RINGS + 1):
            x, y = self._vertex(center, radius, 0, count, ring / _RADAR_RINGS)
            parts.append(self._text(x + 6, y + 3, str(lower + ring * step), muted, 10, "start"))
        return parts

    def _radar_label_parts(self, center, radius, count, palette):
        dark = palette["dark"]
        text = palette["text"]
        muted = palette["muted"]
        parts = []
        label_radius = radius + (26 if dark else 20)
        for index, label in enumerate(self._labels):
            x, y = self._vertex(center, label_radius, index, count)
            cosine = math.cos(-math.pi / 2 + 2 * math.pi * index / count)
            if cosine > 0.25:
                anchor, x = "start", x + 6
            elif cosine < -0.25:
                anchor, x = "end", x - 6
            else:
                anchor = "middle"
            if not dark:
                parts.append(self._text(x, y + 4.5, label, text, 13, anchor, 500))
                continue
            parts.append(self._text(x, y + 4.5, label, text, 13, anchor, 600))
            value = self._entries[index].get("performance")
            if value is not None:
                parts.append(
                    self._text(
                        x,
                        y + 18.5,
                        str(round(float(value))),
                        muted,
                        10.5,
                        anchor,
                        500,
                    )
                )
        return parts

    def _build_svg(self):
        width = max(1, self.width())
        height = max(1, self.height())
        count = len(self._entries)
        center, radius = self._geometry()
        palette = self._svg_palette()
        dark = palette["dark"]
        accent = palette["accent"]
        muted = palette["muted"]
        placeholder = self.is_placeholder()
        lower, step = (0, 100) if placeholder else self._scale()
        span = _RADAR_RINGS * step
        fractions = [0.0] * count
        area_top = "0.20" if dark else "0.42"
        area_bottom = "0.045" if dark else "0.10"
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"',
            f' viewBox="0 0 {width} {height}">',
            "<defs>",
            '<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">',
            f'<stop offset="0" stop-color="{accent}" stop-opacity="{area_top}"/>',
            f'<stop offset="1" stop-color="{accent}" stop-opacity="{area_bottom}"/>',
            "</linearGradient>",
            '<radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">',
            f'<stop offset="0" stop-color="{accent}" stop-opacity="0.06"/>',
            f'<stop offset="0.7" stop-color="{accent}" stop-opacity="0.02"/>',
            f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/>',
            "</radialGradient>",
            "</defs>",
            f'<circle cx="{center[0]:.1f}" cy="{center[1]:.1f}" r="{radius:.1f}"'
            ' fill="url(#glow)"/>',
        ]
        parts.extend(self._radar_grid_parts(center, radius, count, palette))
        if placeholder:
            points = self._points(
                center,
                radius,
                _RADAR_PLACEHOLDER_VERTICES,
                [_RADAR_PLACEHOLDER] * _RADAR_PLACEHOLDER_VERTICES,
            )
            parts.append(
                f'<polygon points="{points}" fill="{accent}" fill-opacity="0.02"'
                f' stroke="{muted}" stroke-width="1.6" stroke-linejoin="round"/>'
            )
            parts.append(
                self._text(
                    center[0],
                    center[1] + 6,
                    t("puzzle_profile_no_themes", self._language),
                    muted,
                    15,
                    "middle",
                )
            )
        else:
            for index, entry in enumerate(self._entries):
                fractions[index] = min(1.0, max(0.0, (float(entry["performance"]) - lower) / span))
            parts.extend(
                self._radar_data_parts(center, radius, count, fractions, lower, step, palette)
            )
            parts.extend(self._radar_label_parts(center, radius, count, palette))
        parts.append("</svg>")
        return "".join(parts)

    def paintEvent(self, _event):
        if self.width() < 80 or self.height() < 80:
            return
        if self._svg_cache is None:
            self._svg_cache = self._build_svg()
        renderer = QSvgRenderer(QByteArray(self._svg_cache.encode("utf-8")))
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter)
        painter.end()

    def mouseMoveEvent(self, event):
        count = len(self._entries)
        if self._dark or count < 3 or self.is_placeholder():
            self.setToolTip("")
            return
        center, _radius = self._geometry()
        delta_x = event.position().x() - center[0]
        delta_y = event.position().y() - center[1]
        if abs(delta_x) < 1 and abs(delta_y) < 1:
            return
        turn = 2 * math.pi / count
        angle = (math.atan2(delta_y, delta_x) + math.pi / 2) % (2 * math.pi)
        index = int(round(angle / turn)) % count
        entry = self._entries[index]
        text = t(
            "puzzle_profile_theme_tip",
            self._language,
            axis=self._labels[index],
            performance=entry.get("performance"),
            attempts=entry.get("attempts", 0),
            accuracy=entry.get("accuracy", 0),
        )
        if entry.get("unclear"):
            text = f"{text}\n{t('puzzle_profile_theme_tip_unclear', self._language)}"
        self.setToolTip(text)

    def leaveEvent(self, event):
        self.setToolTip("")
        super().leaveEvent(event)


class _CollectionCard(QPushButton):
    clicked_id = Signal(str)

    def __init__(self, collection, language, parent=None):
        super().__init__(parent)
        self._collection = collection
        self.setObjectName("puzzleCollectionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._name = QLabel()
        self._name.setObjectName("puzzleCollectionName")
        self._meta = QLabel()
        self._meta.setObjectName("puzzleCollectionMeta")
        self._bar = QProgressBar()
        self._bar.setObjectName("puzzleCollectionBar")
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(4)
        self._bar.setRange(0, 100)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(self._name, 1)
        top.addWidget(self._meta)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        layout.addLayout(top)
        layout.addWidget(self._bar)
        layout.addStretch(1)
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        for widget in (self._name, self._meta, self._bar):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.clicked.connect(lambda: self.clicked_id.emit(self._collection.id))
        self.retranslate(language)

    def sizeHint(self):
        hint = super().sizeHint()
        return QSize(hint.width(), 92)

    def minimumSizeHint(self):
        return QSize(0, 92)

    def retranslate(self, language):
        solved = len(solved_keys(self._collection))
        total = self._collection.count or 0
        self._name.setText(_collection_name(self._collection, language))
        self._meta.setText(
            t(
                "puzzle_collection_progress",
                language,
                solved=solved,
                total=total,
            )
        )
        self._bar.setValue(min(100, round(solved / total * 100)) if total else 0)


class _ModeCard(QFrame):
    clicked = Signal()

    def __init__(
        self,
        title_key,
        action_key="puzzle_mode_start",
        icon_name="",
        layout_mode="row",
        parent=None,
    ):
        super().__init__(parent)
        self._title_key = title_key
        self._action_key = action_key
        self._icon_name = icon_name
        self._theme = LIGHT
        self._layout_mode = layout_mode
        self.setObjectName("puzzleModeCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._icon = QLabel()
        self._icon.setObjectName("puzzleModeIcon")
        self._icon.setFixedSize(32, 32)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.title = QLabel()
        self.title.setObjectName("puzzleModeTitle")
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(10)
        title_row.addWidget(self._icon)
        title_row.addWidget(self.title)
        title_row.addStretch(1)

        self.button = QPushButton()
        self.button.setObjectName("puzzleModeButton")
        self.button.setFixedHeight(40)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(self.clicked.emit)

        self._extra = QWidget()
        self._extra_layout = QVBoxLayout(self._extra)
        self._extra_layout.setContentsMargins(0, 0, 0, 0)
        self._extra_layout.setSpacing(0)

        if layout_mode == "row":
            layout = QHBoxLayout(self)
            layout.setContentsMargins(20, 0, 20, 0)
            layout.setSpacing(10)
            layout.addLayout(title_row, 1)
            layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 16, 20, 16)
            layout.setSpacing(14)
            layout.addLayout(title_row)
            body = QHBoxLayout()
            body.setContentsMargins(0, 0, 0, 0)
            body.setSpacing(12)
            self._extra.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            if layout_mode == "daily":
                self.button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                self.button.setFixedHeight(46)
                body.addWidget(self._extra, 0)
                body.addWidget(self.button, 1)
            else:
                self.button.setFixedWidth(112)
                body.addWidget(self._extra, 1)
                body.addWidget(self.button, 0)
            layout.addLayout(body, 1)

    def add_control(self, widget):
        self._extra_layout.addWidget(widget)

    def apply_icons(self, theme):
        self._theme = theme
        if not self._icon_name:
            return
        pixmap = action_icon(theme, self._icon_name, size=16, color="#ffffff").pixmap(
            QSize(16, 16), 1.0
        )
        self._icon.setPixmap(pixmap)

    def retranslate(self, language):
        self.title.setText(t(self._title_key, language))
        self.button.setText(t(self._action_key, language))


class _BoardColumn(QWidget):
    def __init__(self, board, parent=None):
        super().__init__(parent)
        self._board = board
        self._board.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._board, 1)

    def natural_height(self):
        return self._board.natural_height()


class _FloatingBackButton(QPushButton):
    """Icon-only back control used by pages that float over their content."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("puzzleBackButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(32, 32)
        self.setIconSize(QSize(20, 20))

    def apply_icons(self, theme, color=None):
        self.setIcon(action_icon(theme, "back", color=color))

    def retranslate(self, language):
        self.setAccessibleName(t("puzzle_train_back", language))
