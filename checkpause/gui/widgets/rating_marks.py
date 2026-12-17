import math

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPainter

GRID = 16
MARK_SIZE = 16

PALETTES = {
    False: {
        "ink": "#0e1216",
        "muted": "#6b737d",
        "soft": "#3b434c",
        "paper": "#ffffff",
    },
    True: {
        "ink": "#ffffff",
        "muted": "#bcc4cc",
        "soft": "#d8dee4",
        "paper": "#0b0d10",
    },
}

LABEL_KINDS = {
    "Brilliant": "brilliant",
    "Great": "great",
    "Best": "best",
    "Excellent": "excellent",
    "Good": "good",
    "Book": "book",
    "Forced": "forced",
    "Only move": "only_move",
    "Inaccuracy": "inaccuracy",
    "Mistake": "mistake",
    "Miss": "miss",
    "Blunder": "blunder",
}


def _blank():
    return [[0] * GRID for _ in range(GRID)]


def _radius(x, y):
    return math.hypot(x - 7.5, y - 7.5)


def _ring(outer, inner):
    return [[1 if inner <= _radius(x, y) <= outer else 0 for x in range(GRID)] for y in range(GRID)]


def _segment_distance(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx = bx - ax
    dy = by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _polyline(points, width, closed=False):
    mask = _blank()
    segments = list(zip(points, points[1:], strict=False))
    if closed:
        segments.append((points[-1], points[0]))
    for y in range(GRID):
        for x in range(GRID):
            if min(_segment_distance(x, y, a, b) for a, b in segments) <= width / 2.0:
                mask[y][x] = 1
    return mask


def _dot(cx, cy, radius):
    return [
        [1 if (x - cx) ** 2 + (y - cy) ** 2 <= radius * radius else 0 for x in range(GRID)]
        for y in range(GRID)
    ]


def _merge(*masks):
    merged = _blank()
    for mask in masks:
        for y in range(GRID):
            for x in range(GRID):
                merged[y][x] |= mask[y][x]
    return merged


def _spark(limit):
    return [
        [1 if abs(x - 7.5) ** 0.5 + abs(y - 7.5) ** 0.5 <= limit else 0 for x in range(GRID)]
        for y in range(GRID)
    ]


def _solid_square():
    mask = _blank()
    corners = {(1, 1), (14, 1), (1, 14), (14, 14)}
    for y in range(GRID):
        for x in range(GRID):
            if 1 <= x <= 14 and 1 <= y <= 14 and (x, y) not in corners:
                mask[y][x] = 1
    return mask


def _filled_rects(*rects):
    mask = _blank()
    for x0, y0, x1, y1 in rects:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                mask[y][x] = 1
    return mask


def _closed_book():
    cover = _filled_rects(
        (3, 2, 11, 2),
        (3, 12, 11, 12),
        (3, 2, 3, 12),
        (11, 2, 11, 12),
        (4, 2, 4, 12),
        (12, 4, 12, 12),
        (4, 13, 12, 13),
    )
    lines = _filled_rects((6, 5, 8, 5), (6, 7, 9, 7))
    ribbon = _filled_rects((6, 13, 8, 14), (6, 15, 6, 15), (8, 15, 8, 15))
    return cover, lines, ribbon


def _dashed_ring():
    ring = _ring(7.0, 6.0)
    mask = _blank()
    for y in range(GRID):
        for x in range(GRID):
            if ring[y][x]:
                angle = (math.degrees(math.atan2(y - 7.5, x - 7.5)) + 360) % 45
                if 8 <= angle <= 37:
                    mask[y][x] = 1
    return mask


def _manual(rows, x0):
    mask = _blank()
    for dy, row in enumerate(rows):
        for dx, char in enumerate(row):
            if char == "#":
                mask[dy + 4][dx + x0] = 1
    return mask


def _bang(x0, top, bottom, dot_top):
    mask = _blank()
    for y in range(top, bottom + 1):
        mask[y][x0] = 1
        mask[y][x0 + 1] = 1
    for y in range(dot_top, dot_top + 2):
        mask[y][x0] = 1
        mask[y][x0 + 1] = 1
    return mask


def _build_layers():
    ring_l = _ring(7.0, 6.0)
    ring_m = _ring(7.25, 5.8)
    ring_h = _ring(7.4, 5.45)
    check = _polyline([(4.7, 8.0), (7.2, 10.5), (11.2, 5.8)], 2.2)
    qmark = _merge(
        _polyline(
            [
                (5.8, 6.0),
                (6.7, 4.8),
                (8.5, 4.8),
                (9.5, 5.8),
                (9.4, 7.0),
                (8.0, 8.1),
                (7.7, 8.7),
            ],
            1.85,
        ),
        _dot(7.6, 11.7, 1.15),
    )
    x_ring = _merge(
        _polyline([(4.8, 4.8), (10.2, 10.2)], 2.2),
        _polyline([(10.2, 4.8), (4.8, 10.2)], 2.2),
    )
    x_square = _merge(
        _polyline([(4.3, 4.3), (10.7, 10.7)], 2.4),
        _polyline([(10.7, 4.3), (4.3, 10.7)], 2.4),
    )
    diamond = _polyline(
        [(7.5, 2.9), (12.1, 7.5), (7.5, 12.1), (2.9, 7.5)],
        1.8,
        closed=True,
    )
    equals = [
        [1 if 4 <= x <= 11 and y in (5, 6, 9, 10) else 0 for x in range(GRID)] for y in range(GRID)
    ]
    book_cover, book_lines, book_ribbon = _closed_book()
    two_bang = _merge(_bang(5, 3, 8, 11), _bang(9, 3, 8, 11))
    one_bang = _bang(7, 4, 8, 10)
    inq = _merge(
        _manual([".##.", "#..#", "...#", "..#.", ".#..", "....", ".##.", ".##."], 4),
        _manual(["##", "##", "##", "##", "..", "..", "##", "##"], 10),
    )
    square = _solid_square()
    return {
        "brilliant": [(square, "ink"), (two_bang, "paper")],
        "great": [(ring_h, "ink"), (one_bang, "ink")],
        "best": [(ring_h, "ink"), (check, "ink")],
        "excellent": [(ring_m, "ink"), (check, "ink")],
        "good": [(ring_l, "muted"), (_dot(7.5, 7.5, 2.6), "ink")],
        "book": [(book_cover, "ink"), (book_lines, "ink"), (book_ribbon, "soft")],
        "forced": [(ring_l, "muted"), (equals, "soft")],
        "only_move": [(ring_l, "muted"), (diamond, "soft")],
        "inaccuracy": [(_dashed_ring(), "muted"), (inq, "soft")],
        "mistake": [(ring_m, "ink"), (qmark, "ink")],
        "miss": [(ring_h, "ink"), (x_ring, "ink")],
        "blunder": [(square, "ink"), (x_square, "paper")],
    }


LAYERS = _build_layers()


def _runs(mask):
    for y, row in enumerate(mask):
        x = 0
        while x < GRID:
            if not row[x]:
                x += 1
                continue
            start = x
            while x < GRID and row[x]:
                x += 1
            yield start, y, x - start


def paint_rating_mark(painter, label, rect, on_dark=False):
    kind = LABEL_KINDS.get(label)
    if kind is None:
        return
    palette = PALETTES[bool(on_dark)]
    if not isinstance(rect, QRectF):
        rect = QRectF(rect)
    step_x = rect.width() / GRID
    step_y = rect.height() / GRID
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    for mask, color_key in LAYERS[kind]:
        color = QColor(palette[color_key])
        for start, y, length in _runs(mask):
            painter.fillRect(
                QRectF(
                    rect.x() + start * step_x,
                    rect.y() + y * step_y,
                    length * step_x,
                    step_y,
                ),
                color,
            )
    painter.restore()
