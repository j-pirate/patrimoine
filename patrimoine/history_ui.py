"""Courbe et répartitions de l’accueil, dessinées avec Qt."""

from datetime import date
from html import escape

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QFrame, QSizePolicy, QToolTip, QWidget

from .art import BORDER, INK, MUTED, TEAL, TINT
from .forms import CountInput
from .history import PERIODS, timeline
from .widgets import button, font, label, layout, paint_text, row, scroll

TRACK = "#e5eeee"


def ring(p, center, size, point):
    thickness = size * 0.19
    r = (size - thickness) / 2
    circle = QRectF(center.x() - r, center.y() - r, r * 2, r * 2)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(TRACK), thickness))
    p.drawEllipse(circle)
    offset = 0
    for part in point["parts"]:
        angle = round(part["fraction"] * 5760)
        p.setPen(QPen(QColor(part["color"]), thickness, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(circle, 1440 - offset, -angle)
        offset += angle
    if point["missing"]:
        paint_text(p, circle, "?", 14 if size > 40 else 10, "#945611", 63, True)


def detail(point):
    if point["missing"]:
        return "Taux à renseigner · " + ", ".join(point["missing"])
    if not point["parts"]:
        return "Solde nul"
    return "\n".join(f"{part['name']}   {part['pct']}" for part in point["parts"])


def heading(point):
    return point["title"] + (" · à venir" if point["projected"] else "")


class Breakdown(QWidget):
    """Légende complète, défilable si le portefeuille contient de nombreux actifs."""

    def show_point(self, point):
        self.point = point
        self.setMinimumHeight(144 + 23 * max(1, len(point["parts"])))
        self.setAccessibleName(f"{heading(point)} · {point['usd']}\n{detail(point)}")
        self.setToolTip(escape(detail(point)).replace("\n", "<br>"))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        point, width = self.point, self.width()
        paint_text(p, QRectF(4, 4, width - 8, 21), heading(point), 13, MUTED, 63, True)
        paint_text(p, QRectF(4, 25, width - 8, 27), point["usd"], 18, INK, 75, True)
        ring(p, QPointF(width / 2, 95), 76, point)
        if not point["parts"]:
            paint_text(p, QRectF(4, 142, width - 8, 22), detail(point), 13, MUTED, 50, True)
        metrics = QFontMetrics(font(13))
        for index, part in enumerate(point["parts"]):
            y = 140 + 23 * index
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(part["color"]))
            p.drawEllipse(QPointF(17, y + 11), 4.5, 4.5)
            name = metrics.elidedText(part["name"], Qt.ElideRight, width - 117)
            paint_text(p, QRectF(30, y, width - 117, 22), name, 13)
            p.setFont(font(13, 63))
            p.drawText(QRectF(width - 86, y, 74, 22), Qt.AlignRight | Qt.AlignVCenter, part["pct"])


class HistoryPlot(QWidget):
    def __init__(self, selection):
        super().__init__()
        self.selection = selection
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(242)

    def set_series(self, data):
        QToolTip.hideText()
        self.data = data
        self.points = data["points"]
        self.select(data["selected"])

    def select(self, index):
        self.selected = index
        point = self.points[index]
        self.selection(point)
        self.setAccessibleName(f"Évolution · {heading(point)} · {point['usd']}\n{detail(point)}")
        self.update()

    def plot(self):
        names = [tick["label"] for tick in self.data["ticks"]]
        left = max([34] + [QFontMetrics(font(12)).horizontalAdvance(s) + 13 for s in names])
        return QRectF(left, 17, max(1, self.width() - left - 22), self.height() - 83)

    def position(self, i):
        area = self.plot()
        fraction = self.points[i]["position"] or 0
        return QPointF(
            area.left() + i * area.width() / (len(self.points) - 1),
            area.bottom() - area.height() * fraction,
        )

    def mouseMoveEvent(self, event):
        area = self.plot()
        relative = (event.x() - area.left()) / area.width()
        index = max(0, min(len(self.points) - 1, round(relative * (len(self.points) - 1))))
        if index != self.selected:
            self.select(index)
        pos = self.position(index)
        if abs(event.x() - pos.x()) <= 16 and (
            abs(event.y() - pos.y()) < 16 or event.y() >= area.bottom() + 6
        ):
            point = self.points[index]
            note = detail(point).splitlines()
            if len(note) > 7:
                note = note[:7] + ["…"]
            text = "<b>" + heading(point) + " · " + point["usd"] + "</b><br>"
            text += "<br>".join(escape(s) for s in note)
            QToolTip.showText(event.globalPos(), text, self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event):
        self.mouseMoveEvent(event)

    def leaveEvent(self, event):
        QToolTip.hideText()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            offset = 1 if event.key() == Qt.Key_Right else -1
            self.select(max(0, min(len(self.points) - 1, self.selected + offset)))
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        area = self.plot()
        bottom = area.bottom()
        for tick in self.data["ticks"]:
            y = bottom - tick["position"] * area.height()
            p.setPen(QPen(QColor(BORDER), 1, Qt.DashLine))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor(MUTED))
            p.setFont(font(12))
            p.drawText(
                QRectF(0, y - 10, area.left() - 10, 20), Qt.AlignRight | Qt.AlignVCenter, tick["label"]
            )
        points = [self.position(i) for i in range(len(self.points))]
        step = area.width() / (len(points) - 1)
        focus = points[self.selected]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TINT))
        band = min(40, step * 0.86)
        p.drawRoundedRect(QRectF(focus.x() - band / 2, 4, band, self.height() - 5), 10, 10)
        gradient = QLinearGradient(0, area.top(), 0, bottom)
        gradient.setColorAt(0, QColor(22, 158, 133, 52))
        gradient.setColorAt(1, QColor(22, 158, 133, 2))
        for i in range(1, len(points)):
            if self.points[i]["missing"] or self.points[i - 1]["missing"]:
                continue
            start, end = points[i - 1], points[i]
            path = QPainterPath(QPointF(start.x(), bottom))
            path.lineTo(start)
            path.lineTo(end)
            path.lineTo(end.x(), bottom)
            p.fillPath(path, gradient)
            style = Qt.DashLine if self.points[i]["projected"] else Qt.SolidLine
            p.setPen(QPen(QColor(TEAL), 2.5, style, Qt.RoundCap))
            p.drawLine(start, end)
        for i, point in enumerate(self.points):
            pos = points[i]
            active = i == self.selected
            color = TEAL if active else MUTED
            if point["missing"]:
                paint_text(p, QRectF(pos.x() - 9, bottom - 18, 18, 20), "?", 15, "#945611", 75, True)
            else:
                radius = 5.3 if active else 3.9
                p.setPen(QPen(QColor(TEAL), 2))
                p.setBrush(QColor(TEAL if active else "white"))
                p.drawEllipse(pos, radius, radius)
            text = point["label"]
            if step < 39 and self.data["span"] == 1:
                text = text[0].upper()
            paint_text(
                p,
                QRectF(pos.x() - step / 2, bottom + 7, step, 22),
                text,
                12,
                color,
                75 if active else 50,
                True,
            )
            ring(p, QPointF(pos.x(), bottom + 46), min(24, step * 0.72), point)


class HistoryCard(QFrame):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("card")
        self.items, self.codes = window.items, window.codes
        self.today = date.today()
        self.span = 1
        box = layout(self, 12, (17, 15, 17, 14))
        top = row(gap=6)
        top.addWidget(label("Évolution du patrimoine", 17, bold=True))
        top.addStretch()
        self.choices = {}
        for span in PERIODS:
            choice = button(
                f"{span} an" + ("s" if span > 1 else ""),
                lambda s=span: self.set_span(s),
                role="choice",
                height=34,
            )
            self.choices[span] = choice
            top.addWidget(choice)
        self.back = button("", lambda: self.year.stepDown(), "left", "quiet", "Année précédente", 34)
        self.forward = button("", lambda: self.year.stepUp(), "right", "quiet", "Année suivante", 34)
        self.year = CountInput()
        self.year.setRange(1, self.today.year)
        self.year.setValue(self.today.year)
        self.year.setAccessibleName("Année de fin")
        self.year.setKeyboardTracking(False)
        self.year.setFixedWidth(96)
        self.year.setAlignment(Qt.AlignCenter)
        top.addWidget(self.back)
        self.start = label("", 14, MUTED, True)
        top.addWidget(self.start)
        top.addWidget(self.year)
        top.addWidget(self.forward)
        box.addLayout(top)
        content = row(gap=16)
        self.breakdown = Breakdown()
        self.panel = scroll(self.breakdown)
        self.panel.setFixedSize(238 if window.tight else 262, 242)
        self.panel.setStyleSheet("QScrollArea { background: #f5f9f9; border-radius: 12px; }")
        self.plot = HistoryPlot(self.update_detail)
        content.addWidget(self.plot, 1)
        content.addWidget(self.panel)
        box.addLayout(content)
        self.note = label("", 12, MUTED, wrap=True)
        box.addWidget(self.note)
        self.year.valueChanged.connect(self.refresh)
        self.set_span(1)

    def update_detail(self, point):
        self.breakdown.show_point(point)
        self.panel.verticalScrollBar().setValue(0)

    def set_span(self, span):
        self.span = span
        for n, b in self.choices.items():
            b.setObjectName("chosen" if n == span else "choice")
            b.style().unpolish(b)
            b.style().polish(b)
        self.year.setMinimum(span)
        self.refresh()

    def refresh(self):
        year = self.year.value()
        data = timeline(self.items, self.codes, year, self.span, self.today)
        self.plot.set_series(data)
        self.start.setText(f"{year - self.span + 1} –" if self.span > 1 else "")
        self.start.setVisible(self.span > 1)
        self.back.setEnabled(year > self.span)
        self.forward.setEnabled(year < self.today.year)
        note = "En USD aux taux actuels. Survolez les points ou utilisez les flèches du clavier."
        if any(p["projected"] for p in data["points"]):
            note += " Pointillés pour les dates à venir selon les opérations saisies."
        if data["missing"]:
            note += " Taux à renseigner pour " + ", ".join(data["missing"]) + "."
        self.note.setText(note)
