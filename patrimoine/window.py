"""Navigation, consultation et commandes de l’application."""

import re
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile

from PyQt5.QtCore import QSignalBlocker, Qt, QTimer
from PyQt5.QtGui import QIcon, QKeySequence
from PyQt5.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QShortcut,
    QToolTip,
    QWidget,
)

from . import __version__
from .art import INK, MUTED, TEAL, glyph, icon
from .example import example
from .forms import (
    AssetForm,
    CountInput,
    CurrencyForm,
    Dialog,
    OutflowForm,
    ScopeForm,
    StorageForm,
    confirm,
    entry,
    inform,
)
from .history_ui import HistoryCard
from .ledger import TITLES, money, plain, summarize
from .movements import available, movements
from .rent_ui import RentPage
from .spreadsheet import write_ods
from .storage import storage_label, stored_assets
from .transfer import counts, read_backup, restore, revision
from .widgets import (
    DANGER,
    GAP,
    MASK,
    Banner,
    Branches,
    Combo,
    Diagram,
    Selector,
    avatar,
    button,
    card,
    label,
    layout,
    line,
    pill,
    row,
    scroll,
    tile,
)

PAGE_SIZE = 24
PAGES = {
    "home": "Accueil",
    "wallet": "Entrées et Sorties",
    "group": "Profils et groupes",
    "currency": "Devises",
    "rent": "Loyers",
}
LOGO = Path(__file__).with_name("patrimoine.svg")
REFERENCE = re.compile(r"(?:(entrée|sortie|origines?)\s+)?n[°º]\s*([0-9]+)")


def asset_info(item, hidden=False):
    if item["kind"] == "cash":
        name = item["name"] or item["currency_name"]
        details = f"{item['currency_name']}  ·  Numéraire" if item["name"] else TITLES["cash"]
    elif item["kind"] == "metal":
        name = item["name"]
        amount = MASK if hidden else plain(item["quantity"])
        suffix = "s" if item["unit"] == "unité" and item["quantity"] > 1 else ""
        details = f"{amount} {item['unit']}{suffix}"
    else:
        types = "  ·  ".join(f"{n} × {t}" for t, n in item["lots"])
        return item["name"], f"{types}  ·  {item['country']}"
    if item["storage_name"]:
        details += "  ·  " + storage_label(item["storage_name"])
    return name, details


def count_text(book):
    values = counts(book)
    words = ("profil", "groupe", "entrée", "sortie", "devise", "location", "règlement", "lieu")
    labels = [f"{n} {word}{'s' if n > 1 else ''}" for n, word in zip(values, words, strict=True)]
    labels[-1] = f"{values[-1]} lieu{'x' if values[-1] > 1 else ''} de stockage"
    return "  ·  ".join(labels[:5]) + "\n" + "  ·  ".join(labels[5:])


def readable(item):
    return date.fromisoformat(item["day"]).strftime("%d/%m/%Y")


def pair(title, detail, size=15):
    box = layout(gap=4)
    for text, px, color, bold in ((title, size, INK, True), (detail, 13, MUTED, False)):
        # Des points de coupure invisibles empêchent une référence longue de décaler les actions.
        display = re.sub(r"(\S{12})(?=\S)", r"\1" + "\u200b", text)
        field = label(display, px, color, bold, wrap=True)
        if display != text:
            field.setAccessibleName(text)
            field.setToolTip(text)
        box.addWidget(field)
    return box


def action_icons(box, edit, remove):
    box.addWidget(button("", edit, "edit", "quiet", "Modifier", 34))
    box.addWidget(button("", remove, "trash", "delete", "Supprimer", 34))


class MainWindow(QMainWindow):
    def __init__(self, book):
        super().__init__()
        self.personal = self.book = book
        self.setWindowIcon(QIcon(str(LOGO)))
        self.scope = book.remembered()
        self.page = "home"
        self.category = None
        self.hidden = False
        self.ascending = True
        self.direction = None
        self.term = ""
        self.journal_page = 0
        self.rent_mode = None
        self.setMinimumSize(820, 540)
        size = self.screen().availableGeometry()
        self.resize(min(1200, size.width() - 45), min(800, size.height() - 65))
        QShortcut(QKeySequence("Ctrl+N"), self, self.new_asset)
        QShortcut(QKeySequence("Ctrl+H"), self, self.toggle_mask)
        QShortcut(QKeySequence("F1"), self, self.help)
        for i, key in enumerate(PAGES, start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, lambda target=key: self.navigate(target))
        self.redraw()

    @property
    def demo(self):
        return self.book is not self.personal

    @property
    def group(self):
        return self.scope is not None and self.scope.kind == "group"

    def navigate(self, page, category=None):
        self.page = page
        self.journal_page = 0
        self.rent_mode = None
        self.category = category
        self.direction = None
        self.term = ""
        self.redraw()

    def select(self, scope, page=None):
        try:
            self.book.remember(scope)
        except (ValueError, sqlite3.Error) as exc:
            self.redraw()
            self.statusBar().showMessage(str(exc), 8000)
            return
        self.scope = scope
        self.navigate(page or self.page)

    def toggle_mask(self):
        QToolTip.hideText()
        self.hidden = not self.hidden
        self.redraw(keep_scroll=True)

    def toggle_demo(self):
        if self.demo:
            self.book.close()
            self.book = self.personal
        else:
            self.book = example(with_outflows=True)
        self.scope = self.book.remembered()
        self.navigate("home")

    def header(self, parent):
        frame = QFrame()
        frame.setObjectName("head")
        frame.setFixedHeight(60 if self.tight else 72)
        bar = row(frame, 0)
        bar.addStretch()
        inner = QWidget()
        inner.setMaximumWidth(1260)
        bar.addWidget(inner, 1000)
        bar.addStretch()
        nav = row(inner, 5, (26, 0, 25, 0))
        self.mark = QLabel()
        self.mark.setPixmap(self.windowIcon().pixmap(38, 38))
        nav.addWidget(self.mark)
        nav.addSpacing(4)
        self.wordmark = label("Patrimoine", 21, bold=True)
        nav.addWidget(self.wordmark)
        nav.addStretch(2)
        for key, name in PAGES.items():
            nav.addWidget(
                button(
                    name,
                    lambda k=key: self.navigate(k),
                    key,
                    "current" if self.page == key else "nav",
                    height=frame.height() - 1,
                    size=19,
                )
            )
        nav.addStretch(3)
        nav.addWidget(
            button(
                "",
                self.toggle_mask,
                "off" if self.hidden else "eye",
                "quiet",
                ("Afficher" if self.hidden else "Masquer") + " les montants (Ctrl+H)",
                39,
                21,
            )
        )
        nav.addSpacing(4)
        nav.addWidget(line(True))
        nav.addSpacing(4)
        nav.addWidget(button("", self.help, "help", "quiet", "Aide et sauvegarde (F1)", 39, 21))
        self.mark.setVisible(self.width() >= 880)
        self.wordmark.setVisible(self.width() > 1050)
        parent.addWidget(frame)

    def compact_layout(self):
        return self.height() < 790 or self.width() < 870

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "wordmark"):
            self.mark.setVisible(self.width() >= 880)
            self.wordmark.setVisible(self.width() > 1050)
            if self.tight != self.compact_layout():
                self.redraw(keep_scroll=True)

    def redraw(self, keep_scroll=False):
        version = self.book.data_version()
        if self.book.view_version not in (None, version):
            # Ne jamais reprendre un ancien identifiant après le remplacement de la base.
            self.scope = self.book.remembered()
            self.category = self.direction = self.rent_mode = None
            self.term = ""
            self.statusBar().showMessage("Données actualisées. Vérifiez le profil sélectionné.", 8000)
        self.book.view_version = version
        self.tight = self.compact_layout()
        position = self.view.verticalScrollBar().value() if keep_scroll else 0
        self.setWindowTitle("Patrimoine" + (" · Exemple temporaire" if self.demo else ""))
        self.options = self.book.scopes()
        self.codes = self.book.currencies()
        self.items = self.book.assets(self.scope)
        self.origins = {x["id"]: x for x in self.items}
        canvas = QWidget()
        canvas.setObjectName("canvas")
        root = layout(canvas, 0)
        self.header(root)
        container = QWidget()
        outer = row(container, 0, (25, 0, 25, 0))
        outer.addStretch()
        center = QWidget()
        center.setMaximumWidth(1100)
        outer.addWidget(center, 1000)
        outer.addStretch()
        self.content = layout(center, 0, (0, 14, 0, 14) if self.tight else (0, 25, 0, 25))
        self.page_title()
        if self.page in ("home", "wallet", "rent"):
            self.content.addWidget(
                Selector(self.options, self.scope, self.select, self.new_profile, self.tight)
            )
            self.content.addSpacing(12 if self.tight else 16)
        {"home": self.home, "wallet": self.inventory, "group": self.profiles, "currency": self.currencies,
         "rent": self.rents}[
            self.page
        ]()
        self.content.addStretch()
        self.view = scroll(container)
        root.addWidget(self.view)
        previous = self.takeCentralWidget()
        self.setCentralWidget(canvas)
        if previous:
            previous.deleteLater()
        if position:
            self.view.verticalScrollBar().setValue(position)

    def page_title(self):
        top = row(gap=12)
        top.addWidget(label(PAGES[self.page], 25 if self.tight else 29, bold=True))
        if self.demo:
            top.addWidget(
                button(
                    "Quitter l’exemple",
                    self.toggle_demo,
                    "back",
                    "link",
                    "L’exemple n’est pas enregistré",
                    34,
                )
            )
        top.addStretch()
        if self.page == "home" and self.items and not self.hidden:
            top.addWidget(button("Évolution", self.show_history, "calendar", height=42))
        if self.page in ("wallet", "home", "rent"):
            if self.page == "rent" and self.scope:
                top.addWidget(button("Exporter les loyers", lambda: self.rent_view.export(), "save",
                                     tip="Tableur du profil ou groupe sélectionné, montants en clair", height=42))
            if self.group:
                lock = QLabel()
                lock.setPixmap(glyph("lock", MUTED, 16))
                top.addWidget(lock)
                top.addWidget(label("Groupe en lecture seule", 14, MUTED))
            elif self.scope and self.page == "rent":
                top.addWidget(button("Nouvelle location", lambda: self.rent_view.new(), "plus", "primary", height=42))
            elif self.scope and self.page == "wallet":
                top.addWidget(button("Nouvelle sortie", self.outflow, "minus", height=42))
                top.addWidget(button("Nouvelle entrée", self.new_asset, "plus", "primary", height=42))
            elif self.scope:
                top.addWidget(
                    button("Ajouter un actif", self.new_asset, "plus", "primary", height=43, size=20)
                )
            else:
                top.addWidget(button("Découvrir un exemple", self.toggle_demo, "eye", "", height=43))
        elif self.page == "group":
            top.addWidget(button("Créer un groupe", self.new_group, "group"))
            top.addWidget(button("Créer un profil", self.new_profile, "plus", "primary"))
        else:
            top.addWidget(button("Ajouter une devise", self.currency_form, "plus", "primary"))
        self.content.addLayout(top)
        self.content.addSpacing(12 if self.tight else 19)

    def empty(self, heading, detail, cta=None, fn=None, symbol="plus"):
        box = card()
        body = layout(box, 9, (20, 25, 20, 25))
        icons = row(gap=10)
        icons.addStretch()
        for kind in TITLES:
            icons.addWidget(tile(kind, 44))
        icons.addStretch()
        body.addLayout(icons)
        body.addSpacing(3)
        for w in [label(heading, 18, bold=True), label(detail, 14, MUTED, wrap=True)]:
            w.setAlignment(Qt.AlignCenter)
            body.addWidget(w)
        if cta:
            body.addSpacing(6)
            body.addWidget(button(cta, fn, symbol, "primary"), 0, Qt.AlignCenter)
        self.content.addWidget(box)

    def no_items(self):
        if not self.scope:
            self.empty(
                "Votre patrimoine en un coup d’œil",
                "Créez un profil pour enregistrer vos actifs et suivre leur répartition.",
                "Créer un profil",
                self.new_profile,
            )
        elif self.group:
            self.empty(
                "Aucun actif dans ce groupe", "Sélectionnez un profil individuel pour saisir ses actifs."
            )
        else:
            self.empty(
                "Aucun actif enregistré",
                "Ajoutez un actif pour visualiser sa part dans votre patrimoine.",
                "Ajouter mon premier actif",
                self.new_asset,
            )

    def show_history(self):
        self.view.ensureWidgetVisible(self.history)
        self.history.plot.setFocus()

    def home(self):
        self.overview()
        if self.scope:
            self.home_storage()
        self.history = None
        if self.items and not self.hidden:
            self.content.addSpacing(15)
            self.history = HistoryCard(self)
            self.content.addWidget(self.history)

    def home_storage(self):
        places = stored_assets(self.items)
        if self.group and not places:
            return
        frame = card()
        frame.setAccessibleName("Lieux de stockage")
        box = layout(frame, 12, (18, 12, 18, 15))
        top = row()
        top.addWidget(label("Lieux de stockage", 17, bold=True), 1)
        if not self.group:
            top.addWidget(button("Gérer les lieux", self.manage_storage, height=34))
        box.addLayout(top)
        if not places:
            box.addWidget(label("Ajoutez un lieu à une entrée de numéraire, de métal ou de crypto.", 13, MUTED, wrap=True))
        for place in places:
            box.addWidget(line())
            box.addWidget(label(place["name"], 15, bold=True, wrap=True))
            for asset in place["assets"]:
                info = f"{asset['name']}  ·  {asset['code']}"
                if asset["unit"]:
                    quantity = MASK if self.hidden else plain(asset["quantity"])
                    info += f"  ·  {quantity} {asset['unit']}"
                bar = row()
                bar.addWidget(label(info, 13, MUTED, wrap=True), 1)
                value = MASK if self.hidden else money(asset["amount"], self.codes[asset["code"]]["symbol"])
                bar.addWidget(label(value, 14, TEAL, True, True), 0, Qt.AlignRight)
                box.addLayout(bar)
        self.content.addSpacing(15)
        self.content.addWidget(frame)

    def manage_storage(self):
        if not self.current_view():
            return
        dlg = Dialog(self, "Lieux de stockage", "Fermer", width=515)
        dlg.cancel.hide()
        dlg.body.addWidget(button("Ajouter un lieu", lambda: edit(), "plus", "primary"))
        panel = QWidget()
        places = layout(panel, 9)
        dlg.body.addWidget(panel)

        def display():
            while places.count():
                widget = places.takeAt(0).widget()
                widget.hide()
                widget.deleteLater()
            for key, name in self.book.storage_places().items():
                block = card()
                bar = row(block, 8, (12, 8, 8, 8))
                bar.addWidget(label(name, 14, bold=True, wrap=True), 1)
                action_icons(bar, lambda k=key: edit(k), lambda k=key, n=name: remove(k, n))
                places.addWidget(block)
            dlg.fit()

        def edit(key=None):
            if StorageForm(dlg, self.book, key).exec_():
                display()

        def remove(key, name):
            if confirm(dlg, "Supprimer le lieu de stockage ?", name, "Supprimer", lambda: self.book.delete_storage(key)):
                display()

        display()
        dlg.exec_()
        self.redraw(keep_scroll=True)

    def overview(self):
        summary = summarize(self.items, self.codes)
        self.content.addWidget(Banner(summary, self.codes, self.scope, self.hidden, self.tight))
        if self.items and not summary.by_kind:
            self.content.addWidget(Branches(1, self.tight))
            self.empty(
                "Toutes les entrées sont soldées",
                "L’historique de vos opérations reste disponible.",
                "Voir les mouvements",
                lambda: self.navigate("wallet"),
                "wallet",
            )
            return
        if not self.items:
            self.content.addWidget(Branches(1, self.tight))
            self.no_items()
            return
        if summary.missing:
            self.content.addSpacing(12)
            bar = row()
            bar.addWidget(
                label(
                    "Conversion en attente pour " + ", ".join(summary.missing),
                    14,
                    "#885017",
                    True,
                    wrap=True,
                ),
                1,
            )
            bar.addWidget(button("Renseigner les taux", lambda: self.navigate("currency"), "currency"))
            self.content.addLayout(bar)
        self.content.addWidget(Branches(len(summary.by_kind), self.tight))
        charts = row(gap=GAP)
        largest = max((summary.share(k) or 0 for k in summary.by_kind), default=0)
        for kind in TITLES:
            if kind in summary.by_kind:
                charts.addWidget(
                    Diagram(
                        kind,
                        summary,
                        largest,
                        self.hidden,
                        lambda checked=False, k=kind: self.navigate("wallet", k),
                        self.tight,
                    ),
                    1,
                )
        self.content.addLayout(charts)

    def rents(self):
        if not self.scope:
            self.empty("Suivi des loyers", "Créez un profil pour choisir ses biens immobiliers.",
                       "Créer un profil", self.new_profile)
            return
        self.rent_view = RentPage(self)
        self.content.addWidget(self.rent_view)

    def inventory(self):
        if not self.items:
            self.no_items()
            return
        controls = row(gap=9)
        self.search = entry("Rechercher un actif, un lieu ou un n°", self.term)
        self.search.setAccessibleName("Rechercher dans les mouvements")
        self.search.addAction(icon("search", MUTED, 18), self.search.LeadingPosition)
        self.search.textChanged.connect(self.filter_items)
        controls.addWidget(self.search, 1)
        select = Combo()
        select.setAccessibleName("Catégorie")
        select.addItem("Toutes les catégories", None)
        for key, title in TITLES.items():
            select.addItem(title, key)
        select.setCurrentIndex(max(0, select.findData(self.category)))
        select.currentIndexChanged.connect(lambda: self.filter_items(self.search.text()))
        controls.addWidget(select)
        self.filter_selector = select
        self.direction_selector = Combo()
        self.direction_selector.setAccessibleName("Sens du mouvement")
        for text, value in [("Tous les mouvements", None), ("Entrées", "in"), ("Sorties", "out")]:
            self.direction_selector.addItem(text, value)
        self.direction_selector.setCurrentIndex(max(0, self.direction_selector.findData(self.direction)))
        self.direction_selector.currentIndexChanged.connect(lambda: self.filter_items(self.search.text()))
        controls.addWidget(self.direction_selector)
        self.sort_selector = Combo()
        self.sort_selector.setAccessibleName("Trier par date")
        self.sort_selector.addItems(["Date croissante", "Date décroissante"])
        self.sort_selector.setCurrentIndex(0 if self.ascending else 1)
        self.sort_selector.currentIndexChanged.connect(self.change_order)
        controls.addWidget(self.sort_selector)
        self.content.addLayout(controls)
        self.content.addSpacing(15)
        self.journal = movements(self.items, self.ascending)
        self.indexed = [self.search_record(x) for x in self.journal]
        self.pager = QWidget()
        nav = row(self.pager, 8)
        self.range_text = label("", 13, MUTED)
        nav.addWidget(self.range_text)
        nav.addStretch()
        self.prev_page = button("", lambda: self.page_number.stepDown(), "left", "quiet", "Page précédente", 32)
        self.next_page = button("", lambda: self.page_number.stepUp(), "right", "quiet", "Page suivante", 32)
        self.page_number = CountInput()
        self.page_number.setAccessibleName("Page du journal")
        self.page_number.setKeyboardTracking(False)
        self.page_number.setMinimumWidth(94)
        self.page_number.valueChanged.connect(self.change_page)
        self.page_count = label("", 13, MUTED)
        nav.addWidget(self.prev_page)
        nav.addWidget(label("Page", 13, MUTED))
        nav.addWidget(self.page_number)
        nav.addWidget(self.page_count)
        nav.addWidget(self.next_page)
        self.content.addWidget(self.pager)
        self.rows = []
        self.blocks = layout(gap=9)
        self.content.addLayout(self.blocks)
        self.no_match = label("Aucun mouvement ne correspond à cette recherche.", 15, MUTED)
        self.no_match.setAlignment(Qt.AlignCenter)
        self.content.addWidget(self.no_match)
        self.filter_items(self.term, reset=False)

    def change_order(self, index):
        self.ascending = index == 0
        self.journal_page = 0
        self.redraw()

    def change_page(self, number):
        self.journal_page = number - 1
        self.render_page()
        self.view.verticalScrollBar().setValue(0)

    def render_page(self):
        """Seules les opérations de cette page nécessitent des composants Qt."""
        count = len(self.matches)
        pages = max(1, (count + PAGE_SIZE - 1) // PAGE_SIZE)
        self.journal_page = min(self.journal_page, pages - 1)
        start = self.journal_page * PAGE_SIZE
        visible = self.matches[start:start + PAGE_SIZE]
        self.no_match.setVisible(not count)
        self.pager.setVisible(pages > 1)
        with QSignalBlocker(self.page_number):
            self.page_number.setRange(1, pages)
            self.page_number.setValue(self.journal_page + 1)
        self.prev_page.setEnabled(start > 0)
        self.next_page.setEnabled(self.journal_page + 1 < pages)
        self.page_count.setText(f"sur {pages}")
        self.range_text.setText(f"Opérations {start + 1} à {start + len(visible)} sur {count}")
        if visible == [i for _, _, i in self.rows]:
            return
        for block, _, _ in self.rows:
            self.blocks.removeWidget(block)
            block.hide()
            block.deleteLater()
        self.rows.clear()
        for i in visible:
            item = self.journal[i]
            block = self.movement_row(item)
            self.rows.append((block, item["kind"], i))
            self.blocks.addWidget(block)
            block.show()

    def reveal_movement(self, key, *, debit):
        """Rejoindre la bonne page même après une saisie antidatée ou un changement de date."""
        if self.page != "wallet" or not self.items:
            return
        for position, i in enumerate(self.matches):
            item = self.journal[i]
            if (item["outflow_id"] is not None) == debit and item["id"] == key:
                page, offset = divmod(position, PAGE_SIZE)
                if page != self.journal_page:
                    self.change_page(page + 1)
                    QTimer.singleShot(0, lambda: self.reveal_movement(key, debit=debit))
                else:
                    self.view.ensureWidgetVisible(self.rows[offset][0], 0, 12)
                return

    def movement_row(self, item):
        kind = item["kind"]
        source = self.origins[item["entry_id"]]
        debit = item["outflow_id"] is not None
        name, detail = asset_info(item, self.hidden)
        currency = self.codes[item["code"]]["symbol"]
        background = card()
        background.setProperty("direction", "out" if debit else "in")
        background.setProperty("number", item["number"])
        bar = row(background, 10, (15, 13, 12, 13))
        bar.addWidget(tile(kind, 38))
        if self.group:
            detail = f"{detail}  ·  {item['owner']}"
        identity = pair(name, detail)
        if debit and kind != "cash":
            identity.addWidget(label(f"Depuis l’entrée n° {source['number']}", 12, MUTED, wrap=True))
        if not debit and kind != "cash" and item["outflows"]:
            rest = source["balance"]
            if available(source):
                if kind == "property":
                    info = "  ·  ".join(f"{n} × {t}" for t, n in rest["lots"] if n)
                else:
                    info = MASK if self.hidden else f"{plain(rest['quantity'])} {item['unit']}"
                identity.addWidget(label(f"Reste  ·  {info}", 12, TEAL, True, True))
            else:
                identity.addWidget(label("Entrée soldée", 12, MUTED, True))
        bar.addLayout(identity, 5)
        direction = layout(gap=4)
        section = pill("Sortie", DANGER, "#fdeeec") if debit else pill("Entrée")
        direction.addWidget(section, 0, Qt.AlignLeft)
        direction.addWidget(label(f"N° {item['number']}", 13, MUTED, True, wrap=True))
        bar.addLayout(direction, 2)
        bar.addLayout(pair(readable(item), item["code"], 14), 2)
        amount = MASK if self.hidden else ("−" if debit else "+") + money(item["amount"], currency)
        price = label(amount, 16, DANGER if debit else TEAL, True, True)
        price.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar.addWidget(price, 3)
        bar.addSpacing(2)
        if self.group:
            bar.addWidget(button("", lambda: self.show_item(item), "right", "quiet", "Voir la fiche", 34))
        else:
            if debit:
                if kind != "cash":
                    origin_button = button("Origine", lambda: self.show_item(source), "back", "quiet",
                                           "Voir l’entrée d’origine", 34, 16)
                    origin_button.setFixedWidth(88)
                    bar.addWidget(origin_button)
                action_icons(bar, lambda: self.outflow(source, item), lambda: self.remove_outflow(item))
            else:
                withdraw = button(
                    "Sortir", lambda: self.outflow(source), "minus", "link", height=34, size=16
                )
                withdraw.setFixedWidth(88)
                withdraw.setEnabled(available(source))
                if not withdraw.isEnabled():
                    withdraw.setCursor(Qt.ArrowCursor)
                hint = "Retirer dans cette devise et ce lieu" if kind == "cash" else "Enregistrer une sortie"
                withdraw.setToolTip(hint if available(source) else "Solde épuisé")
                bar.addWidget(withdraw)
                action_icons(bar, lambda: self.edit_item(source), lambda: self.delete_item(source))
        return background

    def search_record(self, item):
        name, detail = asset_info(item, self.hidden)
        numbers = ()
        if item["outflow_id"] is not None and item["kind"] != "cash":
            numbers = (self.origins[item["entry_id"]]["number"],)
        ref = f"N° {item['number']}"
        text = " ".join((name, detail, item["code"], item["owner"], TITLES[item["kind"]], readable(item),
                         ref, ref.replace("N° ", "N°"), item["currency_name"]))
        return text.casefold(), numbers

    def filter_items(self, term, *, reset=True):
        self.term = term
        self.category = self.filter_selector.currentData()
        self.direction = self.direction_selector.currentData()
        query = term.strip().casefold()
        ref = REFERENCE.fullmatch(query)
        if ref:
            prefix, digits = ref.groups()
            serial = digits.lstrip("0") or "0"
            expected = {"entrée": "in", "sortie": "out"}.get(prefix)
        self.matches = []
        for i, item in enumerate(self.journal):
            direction = "out" if item["outflow_id"] is not None else "in"
            if (self.category and self.category != item["kind"]) or (self.direction and self.direction != direction):
                continue
            record, origins = self.indexed[i]
            if not ref:
                matches = query in record
            elif prefix in ("origine", "origines"):
                matches = any(str(n) == serial for n in origins)
            else:
                matches = str(item["number"]) == serial and (not expected or direction == expected)
            if matches:
                self.matches.append(i)
        if reset:
            self.journal_page = 0
            self.view.verticalScrollBar().setValue(0)
        self.render_page()

    def show_item(self, item):
        source = self.origins[item.get("entry_id", item["id"])]
        debit = item.get("outflow_id") is not None
        title = f"Sortie n° {item['number']}" if debit else f"Entrée n° {source['number']}"
        dlg = Dialog(self, title, "Fermer")
        dlg.body.addLayout(pair(*asset_info(item, self.hidden)))
        dlg.body.addLayout(pair(TITLES[item["kind"]], f"{item['owner']}  ·  {readable(item)}"))
        symbol = self.codes[item["code"]]["symbol"]
        value = MASK if self.hidden else ("−" if debit else "+") + money(item["amount"], symbol)
        if item["kind"] == "cash":
            dlg.body.addLayout(pair(value, item["code"]))
        else:
            dlg.body.addLayout(pair(value, f"Entrée n° {source['number']} du {readable(source)}  ·  {item['code']}"))
            balance = source["balance"]
            rest = MASK if self.hidden else money(balance["amount"], symbol)
            dlg.body.addWidget(line())
            dlg.body.addWidget(label(f"Solde de l’entrée  ·  {rest}", 14, TEAL, True, True))
            if available(source):
                pos = dict(source, **balance)
                pos["lots"] = [(name, n) for name, n in pos["lots"] if n]
                dlg.body.addWidget(label(asset_info(pos, self.hidden)[1], 13, MUTED, wrap=True))
        dlg.cancel.hide()
        dlg.exec_()

    def current_view(self):
        if self.book.view_version == self.book.data_version():
            return True
        self.redraw()
        return False

    def outflow(self, source=None, current=None):
        if not self.current_view():
            return
        if self.group or not self.scope:
            return
        entries = [source] if source else [item for item in self.items if available(item)]
        if not entries:
            inform(
                self,
                "Aucune entrée disponible",
                "Ajoutez une entrée ou corrigez une sortie pour libérer un solde.",
            )
            return
        form = OutflowForm(self, self.book, self.scope, entries, current)
        if form.exec_():
            if self.direction == "in":
                self.direction = None
            if self.category and self.category != form.item["kind"]:
                self.category = None
            moved = not current or form.day.date().toString(Qt.ISODate) != current["day"]
            if moved:
                self.term = ""
            self.redraw(keep_scroll=bool(current))
            if moved:
                QTimer.singleShot(0, lambda: self.reveal_movement(form.result_value, debit=True))

    def remove_outflow(self, item):
        name = asset_info(item)[0]
        if confirm(
            self,
            f"Supprimer la sortie n° {item['number']} ?",
            f"La sortie du {readable(item)} pour « {name} » sera annulée. "
            "Les soldes concernés seront recalculés.",
            "Supprimer",
            lambda: self.book.delete_outflow(self.scope, item["entry_id"], item["outflow_id"]),
        ):
            if REFERENCE.fullmatch(self.term.strip().casefold()):
                self.term = ""
            self.redraw(keep_scroll=True)

    def new_asset(self):
        if self.page not in ("wallet", "home"):
            return
        if not self.scope:
            self.new_profile()
        elif self.group:
            inform(
                self, "Groupe en lecture seule", "Sélectionnez un profil individuel pour ajouter un actif."
            )
        else:
            self.edit_item()

    def edit_item(self, item=None):
        if not self.current_view():
            return
        form = AssetForm(self, self.book, self.scope, item, self.category or "cash")
        saved = form.exec_()
        if saved:
            self.term = ""
            if self.direction == "out":
                self.direction = None
            if self.category:
                self.category = form.kind
        if saved or self.book.currencies() != self.codes:
            self.redraw(keep_scroll=bool(item))
        if saved and self.page == "wallet" and (not item or form.day.date().toString(Qt.ISODate) != item["day"]):
            QTimer.singleShot(0, lambda: self.reveal_movement(form.result_value, debit=False))

    def delete_item(self, item):
        name = asset_info(item)[0]
        if item["outflows"]:
            inform(
                self,
                "Entrée liée à des sorties",
                "Supprimez d’abord les sorties liées pour effacer cette entrée. Pour retirer des biens ou une somme, utilisez « Sortir ».",
            )
            return
        if confirm(
            self,
            f"Supprimer l’entrée n° {item['number']} ?",
            f"« {name} » sera retiré du patrimoine de {self.scope.name}.",
            "Supprimer",
            lambda: self.book.delete_asset(self.scope, item["id"]),
        ):
            if REFERENCE.fullmatch(self.term.strip().casefold()):
                self.term = ""
            self.redraw(keep_scroll=True)

    def profiles(self):
        names = {s.id: s.name for s in self.options if s.kind == "person"}
        for kind, heading in [("person", "Profils individuels"), ("group", "Groupes")]:
            group = kind == "group"
            self.content.addWidget(label(heading, 17, bold=True))
            self.content.addSpacing(12)
            entries = [s for s in self.options if s.kind == kind]
            if not entries:
                text = (
                    "Réunissez au moins deux profils pour voir leur patrimoine combiné."
                    if group
                    else "Créez un profil par personne pour séparer leurs patrimoines."
                )
                self.content.addWidget(label(text, 14, MUTED, wrap=True))
            for option in entries:
                block = card()
                bar = row(block, 12, (17, 15, 13, 15))
                bar.addWidget(avatar(option))
                if group:
                    detail = "  ·  ".join(names[n] for n in option.members)
                    bar.addLayout(pair(option.name, detail), 1)
                else:
                    bar.addWidget(label(option.name, 15, bold=True, wrap=True), 1)
                if self.scope == option:
                    bar.addWidget(pill("Sélectionné"))
                bar.addWidget(
                    button("Voir", lambda s=option: self.select(s, "home"), "eye", "link", height=34)
                )
                action_icons(
                    bar, lambda s=option: self.profile_form(s.kind, s), lambda s=option: self.remove(s)
                )
                self.content.addWidget(block)
                self.content.addSpacing(10)
            self.content.addSpacing(21)

    def new_profile(self):
        self.profile_form("person")

    def new_group(self):
        if len([s for s in self.options if s.kind == "person"]) < 2:
            inform(
                self,
                "Deux profils nécessaires",
                "Créez au moins deux profils individuels avant de les regrouper.",
            )
            return
        self.profile_form("group")

    def profile_form(self, kind, current=None):
        form = ScopeForm(self, self.book, kind, current)
        if form.exec_():
            selected = form.result_value if not current or current == self.scope else self.book.remembered()
            self.select(selected)

    def remove(self, option):
        if option.kind == "group":
            msg = (
                f"Le groupe « {option.name} » sera supprimé. Les profils et leurs actifs seront conservés."
            )
        else:
            msg = f"Seul un profil sans opération, groupe ni location peut être supprimé. Supprimer « {option.name} » ?"
        if confirm(
            self, "Confirmer la suppression", msg, "Supprimer", lambda: self.book.delete_scope(option)
        ):
            self.select(self.book.remembered())

    def currencies(self):
        self.content.addWidget(
            label(
                "Taux manuels partagés par tous les profils. "
                "Indiquez le nombre de dollars US pour une unité de chaque devise.",
                14,
                MUTED,
                wrap=True,
            )
        )
        self.content.addSpacing(18)
        for code, info in self.codes.items():
            block = card()
            bar = row(block, 14, (18, 17, 15, 17))
            symbol = pill(info["symbol"], size=17)
            symbol.setMinimumSize(44, 40)
            bar.addWidget(symbol)
            bar.addLayout(pair(info["name"], code), 1)
            if code == "USD":
                bar.addWidget(pill("Devise de référence"))
            else:
                if info["rate"]:
                    bar.addWidget(label(f"1 {code} = {plain(info['rate'])} $", 14, bold=True))
                else:
                    bar.addWidget(pill("Taux à renseigner", "#8d5513", "#fff2dd"))
                action_icons(
                    bar, lambda c=info: self.currency_form(c), lambda c=code: self.remove_currency(c)
                )
            self.content.addWidget(block)
            self.content.addSpacing(11)

    def currency_form(self, current=None):
        if CurrencyForm(self, self.book, current).exec_():
            self.redraw(keep_scroll=True)

    def remove_currency(self, code):
        if confirm(
            self,
            "Supprimer cette devise ?",
            f"La devise {code} sera retirée si aucun actif ne l’utilise.",
            "Supprimer",
            lambda: self.book.delete_currency(code),
        ):
            self.redraw(keep_scroll=True)

    def help(self):
        dlg = Dialog(self, "Aide et sauvegarde", "Fermer", width=606)
        dlg.cancel.hide()
        title = "Données de l’exemple uniquement" if self.demo else "Tous les profils et groupes"
        dlg.body.addWidget(label(title, 16, bold=True))
        dlg.body.addWidget(label(count_text(self.book), 13, TEAL, True, True))
        dlg.body.addWidget(label(
            "Le fichier .sqlite3 permet de tout restaurer. Les exports contiennent les montants "
            "même masqués à l’écran, les noms des locataires et les paiements. Ils ne sont pas chiffrés.",
            13, MUTED, wrap=True,
        ))
        sheet = QCheckBox("Créer aussi un tableur LibreOffice (.ods) pour consultation")
        sheet.setChecked(True)
        dlg.body.addWidget(sheet)
        actions = row()
        actions.addWidget(button("Exporter les données", lambda: dlg.done(3), "save", "primary",
                                 "Sauvegarder la base"), 1)
        if not self.demo:
            actions.addWidget(button("Importer une sauvegarde", lambda: dlg.done(4), "restore"), 1)
        dlg.body.addLayout(actions)
        if not self.demo:
            path = label(self.book.path, 12, MUTED, wrap=True)
            path.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dlg.body.addWidget(path)
        dlg.body.addWidget(line())
        dlg.body.addLayout(
            pair(
                f"Patrimoine  ·  {__version__}",
                "Sélectionnez un profil sur l’accueil. Cliquez sur un diagramme pour afficher ses actifs. "
                "Les groupes combinent les montants en lecture seule.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Évolution du patrimoine",
                "Dans Accueil, choisissez 1 an, 5 ans ou 10 ans et l’année de fin. "
                "Les points indiquent les soldes de fin de mois ou d’année aux taux actuels. "
                "Survolez un point pour voir sa répartition.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Entrées et Sorties",
                "Les numéros suivent les dates de chaque profil. À date égale, l’ordre de saisie départage les opérations. "
                "Recherchez « n° 3 » pour retrouver l’opération. Le numéraire est débité par ancienneté "
                "dans la devise et le lieu choisis. Les autres retraits concernent le lot sélectionné.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Lieux de stockage",
                "Créez un lieu dans le récapitulatif de l’accueil ou pendant la saisie. "
                "Le lieu est facultatif pour le numéraire, les métaux et les cryptos.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Loyers",
                "Choisissez un ou plusieurs biens du profil et ouvrez la fiche pour cocher les mois payés. "
                "Terminer conserve la fiche. Supprimer la location efface aussi ses règlements. "
                "Les loyers ne modifient pas le patrimoine.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Calcul en dollars US",
                "Les sorties réduisent le patrimoine au coût d’achat. "
                "Saisissez les taux manuellement dans Devises.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Raccourcis",
                "Ctrl+1 à Ctrl+5 pour changer de page. Ctrl+N pour ajouter un actif. Ctrl+H pour masquer "
                "les montants sur l’accueil et la liste. F1 pour l’aide.",
            )
        )
        dlg.body.addWidget(line())
        if self.demo:
            dlg.body.addLayout(
                pair("Exemple temporaire", "Les changements de cet exemple sont perdus en le quittant.")
            )
        demo = button(
            "Quitter l’exemple" if self.demo else "Découvrir un exemple temporaire",
            lambda: dlg.done(2),
            "back" if self.demo else "eye",
            "link",
        )
        dlg.body.addWidget(demo)
        result = dlg.exec_()
        if result == 2:
            self.toggle_demo()
        elif result == 3:
            self.backup(sheet.isChecked())
        elif result == 4:
            self.import_backup()

    def backup(self, with_sheet=True):
        prefix = "patrimoine-exemple-" if self.demo else "patrimoine-"
        name = prefix + datetime.now().strftime("%Y%m%d-%H%M%S") + ".sqlite3"
        filename, _ = QFileDialog.getSaveFileName(
            self, "Exporter dans un nouveau fichier", str(Path.home() / name),
            "Sauvegarde Patrimoine (*.sqlite3)", options=QFileDialog.DontConfirmOverwrite,
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() == ".ods":
            path = path.with_suffix(".sqlite3")
        elif path.suffix.lower() != ".sqlite3":
            path = Path(filename + ".sqlite3")
        sheet = path.with_suffix(".ods")
        try:
            if with_sheet and sheet.exists():
                raise FileExistsError
            self.book.backup(path)
        except FileExistsError:
            inform(self, "Nom déjà utilisé", "Choisissez un autre nom pour conserver les fichiers existants.")
            return
        except (OSError, sqlite3.Error, ValueError) as exc:
            inform(self, "Échec de la sauvegarde", str(exc))
            return
        message = f"Sauvegarde complète vérifiée\n{path}"
        if with_sheet:
            try:
                # Empêcher tout écart entre les deux exports si une autre fenêtre modifie la base.
                with closing(read_backup(path)) as copy:
                    write_ods(copy, sheet)
            except (OSError, sqlite3.Error, ValueError, BadZipFile) as exc:
                inform(self, "Sauvegarde créée sans tableur", f"{message}\n\nÉchec du tableur\n{exc}")
                return
            message += f"\n\nTableur de consultation\n{sheet}"
        inform(self, "Export terminé", message)

    def import_backup(self):
        if self.demo:
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "Importer une sauvegarde", str(Path.home()),
            "Sauvegarde Patrimoine (*.sqlite3 *.db *.sqlite);;Tous les fichiers (*)",
        )
        if not filename:
            return
        expected = revision(self.book)
        try:
            staged = read_backup(filename, self.book)
        except (OSError, ValueError) as exc:
            inform(self, "Import impossible", f"{exc}\n\nLes données actuelles sont conservées.")
            return
        with closing(staged):
            dlg = Dialog(self, "Restaurer la sauvegarde ?", "Remplacer les données", width=590, role="danger")
            dlg.body.addLayout(pair("Données actuelles", count_text(self.book)))
            dlg.body.addWidget(line())
            dlg.body.addLayout(pair("Sauvegarde à importer", str(filename)))
            dlg.body.addWidget(label(count_text(staged), 13, TEAL, True, True))
            dlg.body.addWidget(label(
                "L’import remplace toute la base actuelle, sans fusion. L’application créera "
                "d’abord une copie de sécurité pour vous permettre de revenir en arrière.", 14, DANGER, wrap=True,
            ))
            dlg.commit = lambda: restore(self.book, staged, expected)
            dlg.cancel.setFocus()
            if not dlg.exec_():
                return
        self.scope = self.book.remembered()
        self.ascending = True
        self.navigate("home")
        inform(self, "Import terminé", f"{count_text(self.book)}\n\nCopie de sécurité\n{dlg.result_value}")

    def closeEvent(self, event):
        if self.demo:
            self.book.close()
        self.personal.close()
        super().closeEvent(event)
