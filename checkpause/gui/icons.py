"""Vector icon helpers for the GUI.

Icons live in ``assets/icons`` as single-colour SVGs. They are rendered on
demand and re-tinted with ``CompositionMode_SourceIn`` so one file serves
both the light and the dark theme.
"""

from functools import cache, lru_cache

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from checkpause.assets import AVATARS, DEFAULT_AVATAR
from checkpause.resources import resource_path

ICON_DIR = ("assets", "icons")

NAV_COLORS = {
    "light": {"normal": "#2a2e33", "active": "#000000", "disabled": "#b7bbbf"},
    "dark": {"normal": "#d3d7db", "active": "#ffffff", "disabled": "#5f646a"},
}

RAIL_COLORS = {
    "light": {"normal": "#cfd4da", "active": "#0c0e11"},
    "dark": {"normal": "#cfd4da", "active": "#0c0e11"},
}

ON_ACCENT_COLORS = {
    "light": {"normal": "#ffffff", "active": "#ffffff", "disabled": "#d6d9dd"},
    "dark": {"normal": "#1b1e22", "active": "#111316", "disabled": "#8f9399"},
}

APP_ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

_SCALES = (1.0, 2.0)


@cache
def _renderer(name):
    renderer = QSvgRenderer(resource_path(*ICON_DIR, name + ".svg"))
    return renderer if renderer.isValid() else None


def _pixmap(name, pixels, color=None):
    renderer = _renderer(name)
    if renderer is None:
        return None

    pixmap = QPixmap(pixels, pixels)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, pixels, pixels))
    if color is not None:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return pixmap


@cache
def _piece_renderer(piece_set, code):
    renderer = QSvgRenderer(resource_path("assets", "pieces", piece_set, code + ".svg"))
    return renderer if renderer.isValid() else None


def piece_pixmap(piece_set, code, size):
    """A piece SVG drawn at one size, for buttons and avatars."""
    renderer = _piece_renderer(piece_set, code)
    if renderer is None:
        return QPixmap()
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


_AVATAR_DIR = ("assets", "avatars")


@cache
def avatar_pawn(size=36):
    """The default avatar: a grayscale pixel pawn."""
    return _avatar_pixmap("pawn", size)


@cache
def avatar_fish(size=36):
    """The Stockfish avatar: a grayscale pixel fish."""
    return _avatar_pixmap("fish", size)


@cache
def avatar_image(name, size=36):
    """Whatever avatar the profile picked; unknown names fall back to the pawn."""
    if name not in AVATARS:
        name = DEFAULT_AVATAR
    return _avatar_pixmap(name, size)


@cache
def _avatar_asset(name):
    return QPixmap(resource_path(*_AVATAR_DIR, name + ".png"))


def _avatar_pixmap(name, size):
    pixmap = _avatar_asset(name)
    if pixmap.isNull() or pixmap.width() == size:
        return pixmap
    return pixmap.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )


@cache
def nav_icon(theme, name, size=16):
    """Icon for the board navigation buttons, including a disabled state."""
    colors = NAV_COLORS.get(theme, NAV_COLORS["light"])
    icon = QIcon()
    for scale in _SCALES:
        pixels = max(1, int(round(size * scale)))
        for mode, tint in (
            (QIcon.Mode.Normal, colors["normal"]),
            (QIcon.Mode.Disabled, colors["disabled"]),
        ):
            pixmap = _pixmap(name, pixels, tint)
            if pixmap is None:
                continue
            pixmap.setDevicePixelRatio(scale)
            icon.addPixmap(pixmap, mode)
    return icon


@cache
def action_icon(theme, name, size=16, on_accent=False, color=None):
    """Icon for ordinary action buttons, including disabled and hover states.

    ``on_accent`` picks the white variant for buttons painted in the accent
    colour, where the regular dark tint would disappear. ``color`` overrides the
    normal/active tint so an icon can match a coloured button such as the danger
    actions.
    """
    if color is not None:
        disabled = NAV_COLORS.get(theme, NAV_COLORS["light"])["disabled"]
        colors = {"normal": color, "active": color, "disabled": disabled}
    elif on_accent:
        colors = ON_ACCENT_COLORS.get(theme, ON_ACCENT_COLORS["light"])
    else:
        colors = NAV_COLORS.get(theme, NAV_COLORS["light"])
    icon = QIcon()
    for scale in _SCALES:
        pixels = max(1, int(round(size * scale)))
        for mode, tint in (
            (QIcon.Mode.Normal, colors["normal"]),
            (QIcon.Mode.Active, colors["active"]),
            (QIcon.Mode.Disabled, colors["disabled"]),
        ):
            pixmap = _pixmap(name, pixels, tint)
            if pixmap is None:
                continue
            pixmap.setDevicePixelRatio(scale)
            icon.addPixmap(pixmap, mode)
    return icon


def apply_action_icon(button, theme, name, size=16, on_accent=False, color=None):
    """Set an action icon and its display size on a button."""
    button.setIcon(action_icon(theme, name, size=size, on_accent=on_accent, color=color))
    button.setIconSize(QSize(size, size))


@cache
def rail_icon(theme, name, size=20):
    """Icon for the module rail buttons.

    The dark rail paints a white tile for the checked module, so the icon
    carries both states: pale on the rail, dark on the white tile.
    """
    colors = RAIL_COLORS.get(theme, RAIL_COLORS["light"])
    icon = QIcon()
    for scale in _SCALES:
        pixels = max(1, int(round(size * scale)))
        for state, tint in (
            (QIcon.State.Off, colors["normal"]),
            (QIcon.State.On, colors["active"]),
        ):
            pixmap = _pixmap(name, pixels, tint)
            if pixmap is None:
                continue
            pixmap.setDevicePixelRatio(scale)
            icon.addPixmap(pixmap, QIcon.Mode.Normal, state)
    return icon


@cache
def app_logo(pixels):
    """The app mark at one size, for the welcome card."""
    return _pixmap("app_icon", pixels)


@lru_cache(maxsize=1)
def app_icon():
    """Window / taskbar icon, rendered at native sizes without re-tinting."""
    icon = QIcon()
    for size in APP_ICON_SIZES:
        pixmap = _pixmap("app_icon", size)
        if pixmap is not None:
            icon.addPixmap(pixmap)
    if icon.isNull():
        # Fallback to the bundled ICO file if SVG rendering failed.
        fallback = QIcon(resource_path("assets", "app.ico"))
        if not fallback.isNull():
            icon = fallback
    return icon
