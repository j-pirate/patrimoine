"""Icônes et paysage vectoriels inclus dans l’application."""

from functools import lru_cache
from math import sin
from random import Random

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt5.QtSvg import QSvgRenderer

INK = "#162e39"
MUTED = "#586d79"
TEAL = "#087967"
PAPER = "#f4f7f8"
TINT = "#e3f5ef"
BORDER = "#dce5e8"
PALETTE = {
    "property": ("#118a79", "#e0f3ef"),
    "cash": ("#5670d8", "#e9edfc"),
    "metal": ("#dc8829", "#fff1da"),
}
PATHS = {
    "rent": "M15 14a6 6 0 1 0-5-5L2 17v5h5v-3h3v-3h2l3-3M17 7h.01",
    "calendar": "M3 5h18v16H3ZM7 3v4m10-4v4M3 10h18M8 14h2m4 0h2m-8 3h2",
    "left": "m15 6-6 6 6 6",
    "home": "M3 10 12 3 21 10V20Q21 21 20 21H15V14H9V21H4Q3 21 3 20Z",
    "wallet": "M20 8H5a2 2 0 0 1 0-4h13v4M3 6v12a2 2 0 0 0 2 2h15V8m0 4h-5a2 2 0 1 0 0 4h5Z",
    "person": "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-1a6 5 0 0 1 6-5h4a6 5 0 0 1 6 5v1",
    "group": "M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm-11 12v-1a5 4 0 0 1 5-4h4a5 4 0 0 1 5 4v1M16 4a4 4 0 0 1 0 8m2 3a5 4 0 0 1 4 4v1",
    "currency": "M3 8h17l-4-4M21 16H4l4 4",
    "eye": "M2 12Q12 -4 22 12Q12 28 2 12ZM15 12a3 3 0 1 0-6 0 3 3 0 1 0 6 0Z",
    "off": "M3 3 21 21M10 5Q17 4 22 12l-3 4M6 7l-4 5q6 9 14 6M9 10a3 3 0 0 0 4 5",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9.4 9a2.8 2.8 0 1 1 4 2.4Q12 12 12 14m0 3h.01",
    "minus": "M5 12h14",
    "plus": "M5 12h14M12 5v14",
    "down": "m6 9 6 6 6-6",
    "right": "m9 6 6 6-6 6",
    "x": "M6 6l12 12M6 18 18 6",
    "arrow": "M4 12h16m-6-6 6 6-6 6",
    "open": "M6 18 18 6M7 6h11v11",
    "check": "m4 12 5 5 11-11",
    "edit": "m4 16 13-13 4 4-13 13-5 1ZM14 6l4 4M13 21h8",
    "trash": "M3 6h18M6 6l1 15h10l1-15M10 10v7m4-7v7M9 6V3h6v3",
    "property": "M2 21h20M4 21V4a1 1 0 0 1 1-1h9v18m0-12h6v12M8 7h2M8 11h2M8 15h2m7-2h.1m-.1 4h.1",
    "cash": "M2 5h20v14H2ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM5 12h.2M19 12h-.2M2 9a4 4 0 0 0 4-4m12 14a4 4 0 0 1 4-4",
    "metal": "M3 6a7 3 0 1 0 14 0 7 3 0 1 0-14 0M3 6v8c0 3 5 4 8 3M17 6v4M3 10q2 3 8 3m11 3a5 5 0 1 0-10 0 5 5 0 1 0 10 0Zm-5-2v4",
    "restore": "M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5",
    "save": "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
    "lock": "M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
    "back": "M20 12H4m6-6-6 6 6 6",
}


@lru_cache(maxsize=120)
def glyph(name, color=INK, size=20):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">'
        f'<path fill="none" stroke="{color}" stroke-width="1.85" stroke-linejoin="round" '
        f'stroke-linecap="round" d="{PATHS[name]}"/></svg>'
    )
    px = QPixmap(size * 2, size * 2)
    px.setDevicePixelRatio(2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    QSvgRenderer(svg.encode("utf-8")).render(p, QRectF(0, 0, size, size))
    p.end()
    return px


def icon(name, color=INK, size=20):
    return QIcon(glyph(name, color, size))


def gradient(x1, y1, x2, y2, *colors):
    g = QLinearGradient(x1, y1, x2, y2)
    for i, c in enumerate(colors):
        g.setColorAt(i / (len(colors) - 1), QColor(c))
    return g


NIGHT = "#0c3442"


def landscape(p, width, height):
    """Illustration de l'en-tête. Les coordonnées du paysage sont en 820 × 230."""
    rng = Random(865)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.fillRect(0, 0, width, height, QColor(NIGHT))
    sx = min(width / 880, 1.65)
    sy = min(height / 230, sx * 1.2)
    p.translate(width - 820 * sx, height - 230 * sy)
    p.scale(sx, sy)
    p.fillRect(
        QRectF(0, -height, 820, height + 230),
        gradient(0, -8, 0, 150, "#0e4053", "#27757c", "#80b9a2", "#ffcf87"),
    )
    p.setPen(Qt.NoPen)

    def shape(points, brush):
        p.setBrush(QBrush(QColor(brush) if isinstance(brush, str) else brush))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))

    def line(x1, y1, x2, y2, color, weight=1):
        p.setPen(QPen(QColor(color), weight, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.setPen(Qt.NoPen)

    for _ in range(70):
        x, y = rng.uniform(110, 820), rng.uniform(0, 98)
        r = rng.choice((0.45, 0.6, 0.9))
        p.setBrush(QColor("#85d0f8e6"))
        p.drawEllipse(QPointF(x, y), r, r)
    sun = QPointF(586, 96)
    glow = QRadialGradient(sun, 194)
    for stop, c in [(0, "#ffe196"), (0.3, "#82ffd383"), (1, "#00ffbc82")]:
        glow.setColorAt(stop, QColor(c))
    p.setBrush(glow)
    p.drawEllipse(sun, 195, 195)
    p.setBrush(gradient(0, 67, 0, 122, "#fff2bc", "#ffc675"))
    p.drawEllipse(sun, 29, 29)
    for x, y, w in [
        (405, 59, 83),
        (451, 63, 54),
        (565, 101, 100),
        (605, 98, 36),
        (659, 48, 86),
        (684, 45, 37),
        (265, 85, 100),
    ]:
        shape([(x, y), (x + w * 0.57, y - 2), (x + w, y), (x + w * 0.25, y + 0.6)], "#4ffde3ab")

    for x, y, s in [(493, 52, 0.9), (513, 61, 0.65), (526, 45, 0.48), (475, 39, 0.55)]:
        path = QPainterPath(QPointF(x - 7 * s, y - 2 * s))
        path.quadTo(x - 3 * s, y - 3 * s, x, y + 1 * s)
        path.quadTo(x + 2 * s, y - 4 * s, x + 7 * s, y - 5 * s)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#143f49"), 1.6 * s))
        p.drawPath(path)
        p.setPen(Qt.NoPen)

    # Crêtes lointaines et versants éclairés
    shape(
        [
            (220, 150),
            (330, 77),
            (410, 106),
            (449, 88),
            (472, 98),
            (488, 94),
            (520, 113),
            (532, 109),
            (565, 121),
            (595, 113),
            (613, 115),
            (671, 86),
            (715, 115),
            (820, 120),
            (820, 165),
            (220, 165),
        ],
        gradient(0, 90, 0, 163, "#629993", "#dfc789"),
    )
    shape(
        [
            (450, 151),
            (496, 130),
            (555, 136),
            (620, 108),
            (639, 103),
            (683, 65),
            (704, 82),
            (718, 77),
            (774, 112),
            (820, 96),
            (820, 158),
        ],
        gradient(0, 63, 0, 155, "#256773", "#77a99c"),
    )
    shape([(577, 128), (639, 103), (683, 65), (667, 88), (641, 117), (647, 105), (625, 112)], "#8fb9a2")
    shape([(658, 87), (683, 65), (704, 82), (687, 76), (682, 84), (681, 75)], "#ffe3ac")
    shape(
        [
            (0, 147),
            (209, 99),
            (294, 80),
            (334, 86),
            (389, 49),
            (406, 64),
            (412, 63),
            (441, 92),
            (460, 103),
            (477, 105),
            (495, 121),
            (554, 139),
            (605, 149),
            (610, 163),
            (0, 163),
        ],
        gradient(0, 53, 0, 164, "#145265", "#4d918b"),
    )
    shape(
        [
            (389, 49),
            (406, 64),
            (412, 63),
            (441, 92),
            (460, 103),
            (477, 105),
            (495, 121),
            (448, 106),
            (416, 86),
            (421, 100),
            (398, 77),
        ],
        "#79ac9d",
    )
    shape(
        [
            (347, 77),
            (389, 49),
            (406, 64),
            (412, 63),
            (431, 82),
            (404, 69),
            (397, 70),
            (389, 59),
            (386, 68),
            (381, 63),
            (366, 76),
            (368, 69),
        ],
        "#b2d8be",
    )
    shape(
        [
            (508, 155),
            (572, 134),
            (615, 130),
            (662, 117),
            (704, 88),
            (717, 92),
            (746, 75),
            (771, 82),
            (820, 43),
            (820, 157),
        ],
        gradient(0, 66, 0, 157, "#104451", "#317c7c"),
    )

    # Lac, reflets du ciel et du soleil
    p.fillRect(QRectF(0, 149, 820, 81), gradient(0, 149, 0, 230, "#8cc2ac", "#448f8d", "#18586b"))
    for _ in range(170):
        x, y = rng.uniform(250, 815), rng.uniform(150, 230)
        shade = rng.choice(["#55a9e3ce", "#337fd9bd", "#44376a71"])
        line(x, y, x + rng.uniform(4, 53), y, shade, rng.uniform(0.3, 1.4))
    for _ in range(85):
        y = rng.uniform(149, 230)
        x = rng.gauss(581, 28 - (y - 149) / 5)
        line(x, y, x + rng.uniform(2, 35), y, "#90ffdc93", rng.uniform(0.45, 1.6))

    def fir(x, y, h, color):
        points = [(x, y - h)]
        for t in range(1, 6):
            w = h * (0.045 + t * 0.026)
            points += [(x - w, y - h + t * h * 0.18), (x - w * 0.44, y - h + t * h * 0.18 - 0.05 * h)]
        points += [(x - 0.017 * h, y - 0.16 * h), (x - 0.017 * h, y)]
        shape(points + [(2 * x - a, b) for a, b in reversed(points[1:])], color)

    def bank(start, end, base, rise, color, tree):
        def edge(t):
            return base - rise * (t**1.5 + 0.05 * sin(13 * t) + 0.019 * sin(41 * t))

        points = [(start + (end - start) * i / 70, edge(i / 70)) for i in range(71)]
        shape(points + [(end, base + 2), (start, base + 2)], color)
        for _ in range(165):
            t = rng.random()
            fir(start + (end - start) * t, edge(t) + 2, rng.uniform(0.15, 1) * tree * (0.15 + t), color)

    bank(604, 831, 152, 40, "#165966", 25)
    bank(543, 0, 155, 78, "#155869", 20)
    bank(493, 0, 174, 76, "#0e4354", 34)
    bank(648, 832, 171, 33, "#103f4d", 36)
    line(490, 158, 544, 158, "#9acdb0", 1.4)

    # Voilier et reflet
    shape([(528, 184), (554, 184), (549, 188), (533, 188)], "#103849")
    line(542, 182, 542, 153, "#173d49")
    shape([(540.8, 154), (540.8, 182), (527, 182)], "#fff2cd")
    shape([(543.3, 161), (553, 182), (543.3, 182)], "#ffcf82")
    for x, y, w in [(531, 190, 18), (535, 192, 12), (534, 195, 8), (538, 198, 8)]:
        line(x, y, x + w, y, "#93f7e3ae")

    bank(588, 830, 230, 52, "#0b3442", 53)
    for x, h in [(717, 64), (754, 95), (779, 63), (810, 129)]:
        fir(x, 210, h, "#0b3442")
    bank(461, 0, 230, 38, "#0b3442", 61)
    fade = QLinearGradient(0, 0, 490, 0)
    for stop, c in [(0, NIGHT), (0.12, NIGHT), (0.43, "#dc0c3442"), (0.8, "#3b0c3442"), (1, "#000c3442")]:
        fade.setColorAt(stop, QColor(c))
    p.fillRect(QRectF(-1, -height, 500, height + 230), fade)
    p.restore()
