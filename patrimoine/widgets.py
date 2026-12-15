"""Composants communs et visualisations du tableau de bord."""

from math import sqrt

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QAction,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .art import BORDER, INK, MUTED, PALETTE, PAPER, TEAL, TINT, glyph, icon, landscape
from .ledger import TITLES, money, percentage

WHITE = "#ffffff"
DANGER = "#b64240"
MASK = "••••••"
GAP = 18

STYLE = f"""
QWidget {{ color: {INK}; font-size: 14px; }}
QMainWindow, #canvas {{ background-color: {PAPER}; }}
QDialog, #head {{ background-color: white; }}
#head {{ border-bottom: 1px solid {BORDER}; }}
QLabel {{ background: transparent; border: 0; }}
#card {{ background: white; border: 1px solid {BORDER}; border-radius: 15px; }}
#line {{ background-color: {BORDER}; border: 0; }}
QPushButton {{ border: 1px solid {BORDER}; background: white; font-weight: 600;
    padding: 0 15px; border-radius: 9px; }}
QPushButton:hover, QPushButton:focus {{ background: #f0faf7; border-color: #8bc8bd; }}
QPushButton:pressed {{ background: {TINT}; }}
QPushButton#primary {{ background: {TEAL}; color: white; border: 1px solid {TEAL}; }}
QPushButton#primary:hover, QPushButton#primary:focus {{ background: #06594f; }}
QPushButton#danger {{ background: {DANGER}; color: white; border: none; }}
QPushButton#danger:hover {{ background: #852d2c; }}
QPushButton#link, QPushButton#quiet, QPushButton#delete {{ color: {TEAL}; border: none;
    padding: 0 7px; background: transparent; border-radius: 7px; }}
QPushButton#quiet {{ color: {MUTED}; }}
QPushButton#link:hover, QPushButton#link:focus, QPushButton#quiet:hover, QPushButton#quiet:focus {{
    background: {TINT}; }}
QPushButton#delete:hover, QPushButton#delete:focus {{ background: #ffefee; }}
QPushButton#nav, QPushButton#current {{ color: {MUTED}; background: transparent;
    border-radius: 0; padding: 0 10px; border: 0; border-top: 3px solid transparent;
    border-bottom: 3px solid transparent; }}
QPushButton#current {{ color: {TEAL}; border-bottom: 3px solid {TEAL}; }}
QPushButton#nav:hover, QPushButton#nav:focus, QPushButton#current:focus {{ background: #f1faf7; }}
QPushButton#selector {{ background: white; border: 1px solid {BORDER}; border-radius: 13px; }}
QPushButton#selector:hover, QPushButton#selector:focus {{ border: 1px solid #78baae; }}
QPushButton#chosen {{ background: {TINT}; color: {TEAL}; border: 1px solid #63b2a1; padding: 0 9px; }}
QPushButton#choice {{ padding: 0 9px; }}
QPushButton:disabled {{ color: #849ba5; background: #eff3f5; border-color: #e2e8eb; }}
QPushButton#link:disabled {{ color: #849198; background: transparent; }}
QLineEdit, QDateEdit, QComboBox, QSpinBox {{ background: white; border: 1px solid #cdd9dd;
    padding: 5px 10px; selection-background-color: {TEAL}; border-radius: 8px; min-height: 27px; }}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border-color: #249b86; }}
QLineEdit:disabled {{ color: {MUTED}; background: #f4f7f9; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 23px; border: 0; }}
QDateEdit::drop-down, QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView, QMenu {{ border: 1px solid {BORDER}; border-radius: 8px;
    background: white; padding: 5px; selection-color: {TEAL}; selection-background-color: {TINT}; }}
QMenu::item {{ padding: 9px 26px; border-radius: 6px; }}
QMenu::item:selected {{ background: #d3f1e7; color: #075d4f; border-left: 4px solid {TEAL};
    padding-left: 22px; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px; }}
QCheckBox {{ spacing: 10px; padding: 6px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ border: 0; background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #b7c9cc; border-radius: 4px; min-height: 28px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QToolTip {{ background: #183541; color: white; padding: 6px; border: none; }}
QCalendarWidget QWidget {{ color: {INK}; }}
QCalendarWidget QToolButton {{ color: white; }}
"""


def font(px, weight=QFont.Normal):
    f = QFont()
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def label(text, size=14, color=INK, bold=False, wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setStyleSheet(f"font-size: {size}px; color: {color}; font-weight: {600 if bold else 400};")
    w.setWordWrap(wrap)
    return w


def pill(text, color=TEAL, bg=TINT, size=12, radius=6, pad=9):
    w = label(text)
    w.setStyleSheet(
        f"color: {color}; background: {bg}; padding: 3px {pad}px; border-radius: {radius}px;"
        f"font-size: {size}px; font-weight: 600;"
    )
    w.setFixedHeight(size + 13)
    w.setAlignment(Qt.AlignCenter)
    return w


def button(text, fn, picture=None, role="", tip="", height=40, size=18):
    b = QPushButton((" " if text and picture else "") + text)
    b.setObjectName(role)
    b.setCursor(Qt.PointingHandCursor)
    b.setFixedHeight(height)
    b.setAutoDefault(False)
    if picture:
        color = {
            "primary": WHITE,
            "danger": WHITE,
            "delete": DANGER,
            "link": TEAL,
            "chosen": TEAL,
            "current": TEAL,
        }.get(role, MUTED)
        b.setIcon(icon(picture, color, size))
        b.setIconSize(QSize(size, size))
        if not text:
            b.setFixedWidth(height)
    if fn:
        b.clicked.connect(lambda: fn())
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b


def layout(parent=None, gap=12, margin=0, horizontal=False):
    box = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    box.setContentsMargins(*((margin,) * 4 if isinstance(margin, int) else margin))
    box.setSpacing(gap)
    return box


def row(parent=None, gap=12, margin=0):
    return layout(parent, gap, margin, True)


def card():
    w = QFrame()
    w.setObjectName("card")
    return w


def line(vertical=False):
    w = QFrame()
    w.setObjectName("line")
    if vertical:
        w.setFixedSize(1, 25)
    else:
        w.setFixedHeight(1)
    return w


def scroll(widget):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setWidget(widget)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return s


def tile(kind, width=38):
    color, bg = PALETTE.get(kind, (TEAL, TINT))
    w = pill("", color, bg, radius=10, pad=0)
    w.setFixedSize(width, width)
    w.setPixmap(glyph(kind, color, min(22, width - 10)))
    return w


def avatar(scope, size=38):
    if scope is None or scope.kind == "group":
        w = tile("group" if scope else "person", size)
        w.setStyleSheet(f"background: {TINT}; border-radius: {size // 2}px;")
        return w
    parts = scope.name.split()
    initials = parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")
    w = pill(initials.upper(), size=14, radius=size // 2, pad=0)
    w.setFixedSize(size, size)
    return w


class Combo(QComboBox):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.drawPixmap(self.width() - 27, (self.height() - 16) // 2, glyph("down", MUTED, 16))

    def wheelEvent(self, event):
        event.ignore()


class ProfileMenu(QMenu):
    """Mettre la ligne en évidence dès le premier déplacement du pointeur."""

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        action = self.actionAt(event.pos())
        if action and action.isEnabled() and not action.isSeparator() and action != self.activeAction():
            self.setActiveAction(action)


class Selector(QPushButton):
    def __init__(self, scopes, active, select, create, tight=False):
        super().__init__()
        self.setObjectName("selector")
        self.setAccessibleName("Choisir un profil ou un groupe" if active else "Créer un profil")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(56 if tight else 66)
        self.setAutoDefault(False)
        bar = row(self, 12, (18, 0, 21, 0))
        bar.addWidget(avatar(active))
        name = active.name if active else "Créer mon premier profil"
        title = label(name, 16, bold=True)
        title.setText(title.fontMetrics().elidedText(name, Qt.ElideRight, 328))
        title.setToolTip(name)
        bar.addWidget(title)
        if active:
            group = active.kind == "group"
            bar.addWidget(
                pill(
                    f"Groupe · {len(active.members)} membres" if group else "Profil individuel",
                    MUTED,
                    "#f0f4f6",
                )
            )
        bar.addStretch()
        if active:
            bar.addWidget(label("Changer de profil", 13, MUTED))
        tail = QLabel()
        tail.setPixmap(glyph("down" if active else "plus", TEAL, 20))
        bar.addWidget(tail)
        self.popup = ProfileMenu(self)
        self.popup.setMouseTracking(True)
        self.popup.setCursor(Qt.PointingHandCursor)
        for option in scopes:
            act = QAction(icon(option.kind, TEAL), option.name.replace("&", "&&"), self.popup)
            act.setCheckable(True)
            act.setChecked(option == active)
            act.triggered.connect(lambda checked=False, s=option: select(s))
            self.popup.addAction(act)
        self.popup.addSeparator()
        self.popup.addAction(icon("plus", TEAL), "Créer un profil", create)
        self.clicked.connect(self.show_menu if active else create)

    def show_menu(self):
        self.popup.setMinimumWidth(self.width())
        self.popup.popup(self.mapToGlobal(self.rect().bottomLeft()))


def paint_text(p, rect, caption, size=14, color=INK, weight=QFont.Normal, center=False, low=10):
    for px in range(size, low - 1, -1):
        f = font(px, weight)
        if QFontMetrics(f).horizontalAdvance(caption) <= rect.width():
            break
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(rect, (Qt.AlignCenter if center else Qt.AlignLeft | Qt.AlignVCenter), caption)


class Banner(QWidget):
    def __init__(self, summary, currencies, active, private, tight=False):
        super().__init__()
        self.tight = tight
        self.items = []
        self.backdrop = None
        for code, balance in summary.balances.items():
            if active and (code != "USD" or balance or len(currencies) == 1):
                self.items.append((code, MASK if private else money(balance, currencies[code]["symbol"])))
        self.total = (
            MASK
            if private
            else (
                money(summary.total, converted=True) if summary.total is not None else "Taux à renseigner"
            )
        )
        self.setAccessibleName(
            "Patrimoine total. " + ". ".join(f"{c} {x}" for c, x in self.items) + ". Total " + self.total
        )
        self.setFixedHeight((186 if tight else 222) + max(0, len(self.items) - 2) * 32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 17, 17)
        p.setClipPath(clip)
        if not self.backdrop or self.backdrop.size() != self.size() * self.devicePixelRatioF():
            px = QPixmap(self.size() * self.devicePixelRatioF())
            px.setDevicePixelRatio(self.devicePixelRatioF())
            painter = QPainter(px)
            landscape(painter, w, h)
            painter.end()
            self.backdrop = px
        p.drawPixmap(0, 0, self.backdrop)
        left = 32
        span = int(w * 0.41)
        dy = 15 if self.tight else 0
        paint_text(p, QRectF(left, 19 - dy / 2, span, 31), "Patrimoine total", 19, WHITE, 63)
        for i, (code, value) in enumerate(self.items):
            rect = QRectF(left, 64 - dy + i * 32, 49, 23)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#263ee8c5"))
            p.drawRoundedRect(rect, 5, 5)
            paint_text(p, rect, code, 12, "#b9f4e3", 63, True)
            paint_text(p, rect.adjusted(64, -4, span - 48, 4), value, 18, "#e5f4f5", 50)
        if not self.items:
            paint_text(p, QRectF(left, 55 - dy, span, 68), "Aucun profil sélectionné", 16, "#c2dae0")
        p.setPen(QPen(QColor("#43c1dbdd"), 1))
        h += dy
        p.drawLine(left, h - 85, left + min(span, 342), h - 85)
        paint_text(p, QRectF(left, h - 76, 65, 60), "Total", 18, "#bfddd9", 50)
        paint_text(
            p, QRectF(left + 64, h - 78, span - 40, 62), self.total, 30 if self.tight else 35, WHITE, 75
        )


class Branches(QWidget):
    def __init__(self, count, tight=False):
        super().__init__()
        self.count = count
        self.setFixedHeight(34 if tight else 42)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#80aba8"), 1.65, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.scale(1, self.height() / 42)
        x = self.width() / 2
        p.drawLine(QPointF(x, 0), QPointF(x, 16))
        for i in range(self.count):
            dest = (self.width() + GAP) * (i + 0.5) / self.count - GAP / 2
            path = QPainterPath(QPointF(x, 16))
            if abs(dest - x) > 6:
                path.lineTo(dest + (7 if dest < x else -7), 16)
                path.quadTo(dest, 16, dest, 23)
            path.lineTo(dest, 35)
            path.lineTo(dest - 4, 31)
            path.moveTo(dest, 35)
            path.lineTo(dest + 4, 31)
            p.drawPath(path)


class Diagram(QPushButton):
    """L’aire du disque extérieur est proportionnelle à la part de la catégorie."""

    def __init__(self, kind, summary, max_share, private, visit, tight=False):
        super().__init__()
        self.kind = kind
        self.fraction = summary.share(kind)
        self.ratio = sqrt(float(self.fraction / max_share)) if self.fraction and max_share else 0
        self.value = (
            MASK
            if private
            else (
                money(summary.dollars[kind], converted=True)
                if self.fraction is not None
                else "Taux manquant"
            )
        )
        self.percent = percentage(self.fraction) if self.fraction is not None else "—"
        self.setAccessibleName(f"{TITLES[kind]} · {self.percent} · {self.value}")
        self.setToolTip(f"Voir les actifs · {TITLES[kind]} · {self.value}")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(210)
        self.setFixedHeight(222 if tight else 260)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(visit)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color, tint = PALETTE[self.kind]
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(color if self.underMouse() or self.hasFocus() else BORDER), 1))
        p.setBrush(QColor(WHITE))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 15, 15)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(tint))
        p.drawRoundedRect(QRectF(18, 17, 35, 35), 10, 10)
        p.drawPixmap(25, 24, glyph(self.kind, color, 21))
        paint_text(p, QRectF(64, 15, w - 100, 38), TITLES[self.kind], 16, INK, 63)
        p.drawPixmap(w - 35, 25, glyph("open", MUTED, 18))
        cy = (h + 42) / 2
        center = QPointF(w / 2, cy)
        d = self.ratio * (h - (86 if h == 260 else 78))
        inside = d >= 96 and QFontMetrics(font(11)).horizontalAdvance(self.value) < d * 0.74
        if self.fraction is None:
            p.setPen(QPen(QColor(tint), 3, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            d = min(146, h - 85)
            p.drawEllipse(center, d / 2, d / 2)
            inside = True
        else:
            thickness = min(14, d * 0.085)
            pos = center if inside else QPointF(w / 2, max(61 + d / 2, cy - (22 if d >= 74 else 37)))
            radius = (d - thickness) / 2
            rect = QRectF(pos.x() - radius, pos.y() - radius, radius * 2, radius * 2)
            p.setBrush(Qt.NoBrush)
            if d < 22:
                # Cercle de repérage autour des parts de quelques pixels.
                p.setPen(QPen(QColor(color), 1.4, Qt.DotLine))
                p.drawEllipse(pos, 18, 18)
                if d > 0:
                    p.setPen(QPen(QColor(color), 2, Qt.SolidLine, Qt.RoundCap))
                    p.drawPoint(pos)
            if d > 0:
                p.setPen(QPen(QColor(color if d < 10 else tint), max(1, thickness)))
                p.drawEllipse(rect)
            cap = Qt.RoundCap if 0.04 < self.fraction < 0.96 else Qt.FlatCap
            p.setPen(QPen(QColor(color), thickness, Qt.SolidLine, cap))
            if d > 0:
                p.drawArc(rect, 90 * 16, -max(1, round(float(self.fraction) * 360 * 16)))
        if inside:
            percent_y, money_y = cy - 11, cy + (18 if d >= 119 else 15)
        elif d >= 74:
            percent_y, money_y = pos.y(), (pos.y() + d / 2 + h) / 2
        else:
            percent_y, money_y = cy + 20, cy + 48
        pw = d * 0.76 if d >= 74 else w - 24
        mw = d * 0.74 if inside else w - 24
        paint_text(
            p,
            QRectF((w - pw) / 2, percent_y - 21, pw, 42),
            self.percent,
            26 if d >= 132 else 20,
            INK,
            75,
            True,
        )
        paint_text(
            p,
            QRectF((w - mw) / 2, money_y - 14, mw, 28),
            self.value,
            15 if d >= 145 else 13,
            MUTED,
            50,
            True,
        )
