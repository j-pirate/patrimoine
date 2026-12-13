"""Navigation, consultation et commandes de l’application."""

import sqlite3
from datetime import date, datetime
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QKeySequence
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QShortcut,
    QWidget,
)

from . import __version__
from .art import MUTED, glyph, icon
from .example import example
from .forms import AssetForm, CurrencyForm, Dialog, ScopeForm, confirm, entry, inform
from .ledger import TITLES, money, plain, summarize
from .widgets import (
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

PAGES = {
    "home": "Accueil",
    "wallet": "Actifs",
    "group": "Profils et groupes",
    "currency": "Devises",
}
LOGO = Path(__file__).with_name("patrimoine.svg")


def asset_info(item, hidden=False):
    if item["kind"] == "cash":
        return item["currency_name"], item["code"]
    if item["kind"] == "metal":
        amount = MASK if hidden else plain(item["quantity"])
        suffix = "s" if item["unit"] == "unité" and item["quantity"] > 1 else ""
        return item["name"], f"{amount} {item['unit']}{suffix}"
    types = "  ·  ".join(f"{n} × {t}" for t, n in item["lots"])
    return item["name"], f"{types}  ·  {item['country']}"


def readable(item):
    return date.fromisoformat(item["day"]).strftime("%d/%m/%Y")


def pair(title, detail, size=15):
    box = layout(gap=4)
    box.addWidget(label(title, size, bold=True, wrap=True))
    box.addWidget(label(detail, 13, MUTED, wrap=True))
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
        self.term = ""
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
        self.category = category
        self.term = ""
        self.redraw()

    def select(self, scope, page=None):
        self.scope = scope
        self.book.remember(scope)
        self.navigate(page or self.page)

    def toggle_mask(self):
        self.hidden = not self.hidden
        self.redraw(keep_scroll=True)

    def toggle_demo(self):
        if self.demo:
            self.book.close()
            self.book = self.personal
        else:
            self.book = example()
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
        mark = QLabel()
        mark.setPixmap(self.windowIcon().pixmap(38, 38))
        nav.addWidget(mark)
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
        self.wordmark.setVisible(self.width() > 985)
        parent.addWidget(frame)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "wordmark"):
            self.wordmark.setVisible(self.width() > 985)
            if self.tight != (self.height() < 790):
                self.redraw(keep_scroll=True)

    def redraw(self, keep_scroll=False):
        self.tight = self.height() < 790
        position = self.view.verticalScrollBar().value() if keep_scroll else 0
        self.setWindowTitle("Patrimoine" + (" · Exemple temporaire" if self.demo else ""))
        self.options = self.book.scopes()
        self.codes = self.book.currencies()
        self.items = self.book.assets(self.scope)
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
        if self.page in ("home", "wallet"):
            self.content.addWidget(
                Selector(self.options, self.scope, self.select, self.new_profile, self.tight)
            )
            self.content.addSpacing(12 if self.tight else 16)
        {"home": self.home, "wallet": self.inventory, "group": self.profiles, "currency": self.currencies}[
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
        if self.page in ("wallet", "home"):
            if self.group:
                lock = QLabel()
                lock.setPixmap(glyph("lock", MUTED, 16))
                top.addWidget(lock)
                top.addWidget(label("Groupe en lecture seule", 14, MUTED))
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

    def home(self):
        summary = summarize(self.items, self.codes)
        self.content.addWidget(Banner(summary, self.codes, self.scope, self.hidden, self.tight))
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

    def inventory(self):
        if not self.items:
            self.no_items()
            return
        controls = row()
        self.search = entry("Rechercher un actif ou un profil", self.term)
        self.search.addAction(icon("search", MUTED, 18), self.search.LeadingPosition)
        self.search.textChanged.connect(self.filter_items)
        controls.addWidget(self.search, 1)
        select = Combo()
        select.addItem("Toutes les catégories", None)
        for key, title in TITLES.items():
            select.addItem(title, key)
        select.setCurrentIndex(max(0, select.findData(self.category)))
        select.currentIndexChanged.connect(lambda: self.filter_items(self.search.text()))
        controls.addWidget(select)
        self.filter_selector = select
        self.content.addLayout(controls)
        self.content.addSpacing(17)
        self.rows = []
        blocks = layout(gap=10)
        self.content.addLayout(blocks)
        for item in self.items:
            kind = item["kind"]
            name, detail = asset_info(item, self.hidden)
            block = card()
            bar = row(block, 12, (17, 15, 13, 15))
            bar.addWidget(tile(kind, 40))
            bar.addLayout(pair(name, detail), 4)
            bar.addLayout(pair(item["owner"] if self.group else TITLES[kind], readable(item), 13), 3)
            amount = MASK if self.hidden else money(item["amount"], self.codes[item["code"]]["symbol"])
            amounts = pair(amount, item["code"], 16)
            for i in range(2):
                amounts.itemAt(i).widget().setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            bar.addLayout(amounts, 3)
            bar.addSpacing(7)
            if self.group:
                bar.addWidget(
                    button("", lambda x=item: self.show_item(x), "right", "quiet", "Voir la fiche", 34)
                )
            else:
                action_icons(bar, lambda x=item: self.edit_item(x), lambda x=item: self.delete_item(x))
            record = " ".join((name, detail, item["code"], item["owner"], TITLES[kind], readable(item)))
            self.rows.append((block, kind, record.casefold()))
            blocks.addWidget(block)
        self.no_match = label("Aucun actif ne correspond à cette recherche.", 15, MUTED)
        self.no_match.setAlignment(Qt.AlignCenter)
        self.content.addWidget(self.no_match)
        self.filter_items(self.term)

    def filter_items(self, term):
        self.term = term
        self.category = self.filter_selector.currentData()
        found = False
        for block, kind, record in self.rows:
            show = (not self.category or kind == self.category) and term.strip().casefold() in record
            block.setVisible(show)
            found |= show
        self.no_match.setVisible(not found)

    def show_item(self, item):
        dlg = Dialog(self, "Fiche de l’actif", "Fermer")
        dlg.body.addLayout(pair(*asset_info(item, self.hidden)))
        dlg.body.addLayout(pair(TITLES[item["kind"]], f"{item['owner']}  ·  {readable(item)}"))
        value = MASK if self.hidden else money(item["amount"], self.codes[item["code"]]["symbol"])
        dlg.body.addLayout(pair(value, f"{item['code']}  ·  Groupe en lecture seule"))
        dlg.cancel.hide()
        dlg.exec_()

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
        form = AssetForm(self, self.book, self.scope, item, self.category or "cash")
        saved = form.exec_()
        if saved:
            self.term = ""
            if self.category:
                self.category = form.kind
        if saved or self.book.currencies() != self.codes:
            self.redraw(keep_scroll=bool(item))

    def delete_item(self, item):
        name = asset_info(item)[0]
        if confirm(
            self,
            "Supprimer cet actif ?",
            f"« {name} » sera retiré du patrimoine de {self.scope.name}.",
            "Supprimer",
            lambda: self.book.delete_asset(self.scope, item["id"]),
        ):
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
            msg = f"Seul un profil sans actif et sans groupe peut être supprimé. Supprimer « {option.name} » ?"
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
        dlg = Dialog(self, "Aide et sauvegarde", "Fermer", width=555)
        dlg.cancel.hide()
        dlg.body.addLayout(
            pair(
                f"Patrimoine  ·  {__version__}",
                "Sélectionnez un profil sur l’accueil. Cliquez sur un diagramme pour afficher ses actifs. "
                "Les groupes combinent les montants en lecture seule.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Calcul en dollars US",
                "Les achats comptent une fois à leur prix total. Les montants en numéraire s’additionnent. "
                "Saisissez les taux manuellement dans Devises.",
            )
        )
        dlg.body.addLayout(
            pair(
                "Raccourcis",
                "Ctrl+1 à Ctrl+4 pour changer de page. Ctrl+N pour ajouter un actif. Ctrl+H pour masquer "
                "les montants sur l’accueil et la liste. F1 pour l’aide.",
            )
        )
        dlg.body.addWidget(line())
        if self.demo:
            dlg.body.addLayout(
                pair("Exemple temporaire", "Les changements de cet exemple sont perdus en le quittant.")
            )
        else:
            path = label(self.book.path, 13, MUTED, wrap=True)
            path.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dlg.body.addWidget(label("Données locales sans chiffrement", 15, bold=True))
            dlg.body.addWidget(path)
            dlg.body.addWidget(button("Sauvegarder la base", self.backup, "save"))
        demo = button(
            "Quitter l’exemple" if self.demo else "Découvrir un exemple temporaire",
            lambda: dlg.done(2),
            "back" if self.demo else "eye",
            "link",
        )
        dlg.body.addWidget(demo)
        if dlg.exec_() == 2:
            self.toggle_demo()

    def backup(self):
        name = "patrimoine-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".sqlite3"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Sauvegarder dans un nouveau fichier",
            str(Path.home() / name),
            "Base SQLite (*.sqlite3)",
            options=QFileDialog.DontConfirmOverwrite,
        )
        if not path:
            return
        try:
            self.book.backup(path)
        except FileExistsError:
            inform(
                self, "Nom déjà utilisé", "Choisissez un nouveau nom pour conserver le fichier existant."
            )
        except (OSError, sqlite3.Error) as exc:
            inform(self, "Échec de la sauvegarde", str(exc))
        else:
            inform(self, "Sauvegarde terminée", path)

    def closeEvent(self, event):
        if self.demo:
            self.book.close()
        self.personal.close()
        super().closeEvent(event)
