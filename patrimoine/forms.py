"""Formulaires de saisie. Le registre valide les données avant toute écriture."""

import sqlite3

from PyQt5.QtCore import QDate, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPalette
from PyQt5.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from .art import MUTED, TEAL, glyph, icon
from .ledger import MAX_WHOLE, TITLES, UNITS, PurchaseDateWarning, money, number, plain, prepare_outflow
from .movements import cash_bucket, cash_limit, mixed, remaining
from .storage import storage_label
from .widgets import DANGER, Combo, button, label, layout, line, row, scroll


class ExampleInput(QLineEdit):
    """Séparer les exemples du texte saisi, y compris avec une feuille de style Qt."""

    def showEvent(self, event):
        super().showEvent(event)
        palette = self.palette()
        palette.setColor(QPalette.PlaceholderText, QColor("#849198"))
        self.setPalette(palette)


def entry(hint="", text=""):
    w = ExampleInput(text)
    w.setPlaceholderText(hint)
    w.setClearButtonEnabled(True)
    return w


def field(caption, control):
    box = layout(gap=5)
    box.addWidget(label(caption, 13, bold=True))
    if isinstance(control, QWidget):
        control.setAccessibleName(caption)
        box.addWidget(control)
    else:
        box.addLayout(control)
    return box


class Dialog(QDialog):
    def __init__(self, parent, title, action="Enregistrer", width=474, role="primary", symbol=None):
        super().__init__(parent)
        self._ledger = getattr(parent, "book", None) if action != "Fermer" else None
        self._version = self._ledger.view_version if self._ledger else None
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setFixedWidth(width)
        self.wrap = layout(self, 17, 24)
        head = row()
        head.addWidget(label(title, 21, bold=True))
        head.addStretch()
        head.addWidget(button("", self.reject, "x", "quiet", "Fermer", 32))
        self.wrap.addLayout(head)
        area = QWidget()
        self.body = layout(area, 13, (0, 0, 4, 0))
        self.scroller = scroll(area)
        self.wrap.addWidget(self.scroller, 1)
        self.error = label("", 13, DANGER, wrap=True)
        self.error.hide()
        self.wrap.addWidget(self.error)
        self.footer = footer = row()
        footer.addStretch()
        self.cancel = button("Annuler", self.reject)
        footer.addWidget(self.cancel)
        self.submit = button(action, self.save, symbol, role)
        footer.addWidget(self.submit)
        if role == "primary":
            self.submit.setDefault(True)
        self.wrap.addLayout(footer)
        self.result_value = None

    def fit(self):
        height = self.body.totalHeightForWidth(self.width() - 50) + 6
        if height < 7:
            height = self.body.sizeHint().height() + 6
        area = self.screen().availableGeometry()
        extra = self.error.heightForWidth(self.width() - 48) + 17 if self.error.isVisible() else 0
        self.scroller.setFixedHeight(min(height, max(175, area.height() - 214 - extra)))
        self.adjustSize()
        if self.isVisible():
            frame = self.frameGeometry()
            if frame.bottom() > area.bottom() - 8:
                self.move(frame.x(), max(area.top(), area.bottom() - frame.height() - 8))

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()

    def problem(self, text):
        self.error.setText(text)
        self.error.show()
        self.fit()

    def save(self):
        try:
            if self._version is not None and self._version != self._ledger.data_version():
                raise ValueError("La base a changé. Annulez puis rouvrez la fiche.")
            self.result_value = self.commit()
        except (ValueError, sqlite3.Error, OSError) as exc:
            self.problem(str(exc))
            return
        self.accept()

    def commit(self):
        return True


def confirm(parent, title, detail, action, fn):
    dialog = Dialog(parent, title, action, role="danger")
    dialog.body.addWidget(label(detail, 14, MUTED, wrap=True))
    dialog.commit = fn
    dialog.cancel.setFocus()
    return dialog.exec_()


def inform(parent, title, message):
    dialog = Dialog(parent, title, "Fermer")
    dialog.body.addWidget(label(message, 14, MUTED, wrap=True))
    dialog.cancel.hide()
    dialog.exec_()


class ScopeForm(Dialog):
    def __init__(self, parent, book, kind, current=None):
        noun = "groupe" if kind == "group" else "profil"
        super().__init__(
            parent,
            f"Modifier le {noun}" if current else f"Créer un {noun}",
            "Enregistrer" if current else f"Créer le {noun}",
        )
        self.book, self.kind, self.current = book, kind, current
        self.name = entry(
            "Famille Martin" if kind == "group" else "Prénom ou pseudonyme", current.name if current else ""
        )
        self.name.setMaxLength(48)
        self.body.addLayout(field(f"Nom du {noun}", self.name))
        self.checks = {}
        if kind == "group":
            self.body.addWidget(label("Membres du groupe", 14, bold=True))
            self.body.addWidget(
                label(
                    "Choisissez au moins deux profils. Le groupe affiche la somme "
                    "de leurs patrimoines sans modifier leurs actifs.",
                    14,
                    MUTED,
                    wrap=True,
                )
            )
            for person in book.scopes():
                if person.kind == "person":
                    check = QCheckBox(person.name.replace("&", "&&"))
                    check.setChecked(bool(current and person.id in current.members))
                    check.setCursor(Qt.PointingHandCursor)
                    self.checks[person.id] = check
                    self.body.addWidget(check)
        else:
            self.body.addWidget(
                label(
                    "Ce profil dispose de sa propre liste d’actifs sur cet ordinateur.",
                    13,
                    MUTED,
                    wrap=True,
                )
            )
        self.name.setFocus()

    def commit(self):
        ids = [key for key, check in self.checks.items() if check.isChecked()]
        return self.book.save_scope(
            self.kind, self.name.text(), ids, self.current.id if self.current else None
        )


class CurrencyForm(Dialog):
    def __init__(self, parent, book, current=None):
        super().__init__(parent, "Modifier la devise" if current else "Ajouter une devise")
        self.book, self.current = book, current
        self.code = entry("EUR", current["code"] if current else "")
        self.code.setMaxLength(3)
        self.code.setEnabled(not current)
        self.name = entry("Euro", current["name"] if current else "")
        self.symbol = entry("€", current["symbol"] if current else "")
        self.rate = entry("Ex. 1,10", plain(current["rate"]) if current and current["rate"] else "")
        top = row()
        top.addLayout(field("Code", self.code), 1)
        top.addLayout(field("Nom", self.name), 2)
        top.addLayout(field("Symbole", self.symbol), 1)
        self.body.addLayout(top)
        self.body.addLayout(field("Valeur d’une unité en dollars US (facultatif)", self.rate))
        self.body.addWidget(
            label(
                "Le taux s’applique à tous les profils. Sans taux, la devise reste "
                "visible et les conversions attendent votre saisie.",
                13,
                MUTED,
                wrap=True,
            )
        )
        self.code.textEdited.connect(self.suggest)
        (self.rate if current else self.code).setFocus()

    def suggest(self, text):
        presets = {
            "EUR": ("Euro", "€"),
            "GBP": ("Livre sterling", "£"),
            "CHF": ("Franc suisse", "CHF"),
            "JPY": ("Yen", "¥"),
            "CAD": ("Dollar canadien", "$ CA"),
            "AUD": ("Dollar australien", "$ AU"),
        }
        if not self.name.isModified():
            self.name.setText(presets.get(text.upper(), ("", ""))[0])
        if not self.symbol.isModified():
            self.symbol.setText(presets.get(text.upper(), ("", ""))[1])

    def commit(self):
        return self.book.save_currency(
            self.code.text(),
            self.name.text(),
            self.symbol.text(),
            self.rate.text(),
            edit=bool(self.current),
        )


class DayInput(QDateEdit):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.drawPixmap(self.width() - 23, (self.height() - 16) // 2, glyph("down", MUTED, 16))

    def wheelEvent(self, event):
        event.ignore()


class CountInput(QSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.drawPixmap(self.width() - 21, self.height() // 2, glyph("down", MUTED, 15))
        p.translate(self.width() - 6, self.height() // 2)
        p.rotate(180)
        p.drawPixmap(0, 0, glyph("down", MUTED, 15))

    def wheelEvent(self, event):
        event.ignore()


class StorageForm(Dialog):
    def __init__(self, parent, book, key=None):
        super().__init__(parent, "Nouveau lieu de stockage" if key is None else "Modifier le lieu de stockage")
        self.book, self.key = book, key
        self.name = entry("Ex. Coffre-fort maison", book.storage_places().get(key, ""))
        self.name.setMaxLength(48)
        self.body.addLayout(field("Nom du lieu", self.name))
        self.name.setFocus()

    def commit(self):
        return self.book.save_storage(self.name.text(), self.key)


class AssetForm(Dialog):
    def __init__(self, parent, book, scope, current=None, kind="cash"):
        super().__init__(
            parent,
            f"Modifier l’entrée n° {current['number']}" if current else "Nouvelle entrée",
            "Enregistrer" if current else "Ajouter l’entrée",
            width=632,
        )
        self.book, self.scope, self.current = book, scope, current
        self.body.addWidget(label(f"Profil individuel  ·  {scope.name}", 13, TEAL, True, wrap=True))
        self.kind = current["kind"] if current else kind
        choices = row(gap=8)
        self.choices = {}
        for key, title in TITLES.items():
            b = button(title, lambda k=key: self.set_kind(k), key, "choice", height=41, size=17)
            choices.addWidget(b, 2 if key == "metal" else 1)
            self.choices[key] = b
        self.body.addLayout(choices)

        self.cash_name = entry("Ex. Salaire de décembre", current["name"] if current and current["kind"] == "cash" else "")
        self.cash_label = QWidget()
        layout(self.cash_label).addLayout(field("Nom ou descriptif (facultatif)", self.cash_name))
        self.body.addWidget(self.cash_label)
        self.names = QWidget()
        name_row = row(self.names)
        self.name = entry("Nom de l’actif", current["name"] if current and current["kind"] != "cash" else "")
        self.country = entry("Ex. France", (current["country"] or "") if current else "")
        name_row.addLayout(field("Nom", self.name), 3)
        self.place = QWidget()
        layout(self.place).addLayout(field("Pays", self.country))
        name_row.addWidget(self.place, 2)
        self.body.addWidget(self.names)

        self.types = QWidget()
        types = layout(self.types, 6)
        top = row()
        top.addWidget(label("Composition de l’achat", 13, bold=True))
        top.addStretch()
        self.add_lot = button("Ajouter un type", self.add_type, "plus", "link", height=29)
        top.addWidget(self.add_lot)
        types.addLayout(top)
        self.lots = []
        self.rows = layout(gap=6)
        types.addLayout(self.rows)
        self.body.addWidget(self.types)
        for lot in (current["lots"] if current else []) or [("Appartement", 1)]:
            self.add_type(*lot)

        self.measures = QWidget()
        measures = row(self.measures)
        self.quantity = entry(
            "Ex. 0,025", plain(current["quantity"]) if current and current["quantity"] else ""
        )
        self.unit = Combo()
        self.unit.addItems(UNITS)
        if current and current["unit"]:
            self.unit.setCurrentText(current["unit"])
        measures.addLayout(field("Poids ou quantité", self.quantity), 3)
        measures.addLayout(field("Unité", self.unit), 2)
        self.body.addWidget(self.measures)

        self.day = DayInput()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setDate(QDate.fromString(current["day"], Qt.ISODate) if current else QDate.currentDate())
        self.day.setKeyboardTracking(False)
        self.day.setAccessibleName("Date")
        # Le nombre de décimales du prix détermine l’arrondi des sorties au prorata.
        self.money = entry("0,00", format(current["amount"], "f").replace(".", ",") if current else "")
        self.currency = Combo()
        self.currency.setAccessibleName("Devise")
        self.load_codes(current["code"] if current else None)
        cost = row(gap=10)
        dates = layout(gap=5)
        self.day_caption = label("Date", 13, bold=True)
        dates.addWidget(self.day_caption)
        dates.addWidget(self.day)
        cost.addLayout(dates, 4)
        prices = layout(gap=5)
        self.amount_caption = label("Montant", 13, bold=True)
        prices.addWidget(self.amount_caption)
        prices.addWidget(self.money)
        cost.addLayout(prices, 5)
        currencies = row(gap=5)
        currencies.addWidget(self.currency, 1)
        self.add_code = button("", self.add_currency, "plus", "", "Ajouter une devise", height=39)
        currencies.addWidget(self.add_code)
        cost.addLayout(field("Devise", currencies), 4)
        self.body.addLayout(cost)
        self.storage_field = QWidget()
        self.storage_choice = Combo()
        self.storage_choice.setAccessibleName("Lieu de stockage (facultatif)")
        self.storage_choice.setMinimumContentsLength(12)
        self.storage_choice.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        storage_line = row(gap=5)
        storage_line.addWidget(self.storage_choice, 1)
        storage_line.addWidget(button(
            "", self.add_storage, "plus", "", "Ajouter un lieu de stockage", height=39
        ))
        layout(self.storage_field).addLayout(field("Lieu de stockage (facultatif)", storage_line))
        self.load_storage(current["storage_id"] if current else None)
        self.body.addWidget(self.storage_field)
        self.hint = label("", 13, MUTED, wrap=True)
        self.body.addWidget(self.hint)
        self.set_kind(self.kind)
        if current and current["outflows"]:
            for key, choice in self.choices.items():
                choice.setEnabled(key == self.kind)
            for widget in [self.name, self.country, self.unit, self.currency, self.add_code, self.add_lot]:
                widget.setEnabled(False)
            for _, _, type_name, remove in self.lots:
                type_name.setEnabled(False)
                remove.setEnabled(False)
            if self.kind != "cash":
                self.day.setMaximumDate(QDate.fromString(current["outflows"][0]["day"], Qt.ISODate))
            self.money.setFocus()
        else:
            (self.money if self.kind == "cash" else self.name).setFocus()

    def load_codes(self, chosen):
        self.currency.clear()
        for code, info in self.book.currencies().items():
            self.currency.addItem(code, code)
            self.currency.setItemData(self.currency.count() - 1, info["name"], Qt.ToolTipRole)
        if chosen:
            self.currency.setCurrentText(chosen)

    def add_currency(self):
        form = CurrencyForm(self, self.book)
        if form.exec_():
            self.load_codes(form.result_value)

    def load_storage(self, selected):
        self.storage_choice.clear()
        self.storage_choice.addItem(storage_label(None), None)
        for key, name in self.book.storage_places().items():
            self.storage_choice.addItem(storage_label(name), key)
        self.storage_choice.setCurrentIndex(max(0, self.storage_choice.findData(selected)))

    def add_storage(self):
        form = StorageForm(self, self.book)
        if form.exec_():
            self.load_storage(form.result_value)

    def add_type(self, name="Garage", count=1):
        wrap = QWidget()
        bar = row(wrap, 8)
        quantity = CountInput()
        quantity.setAccessibleName("Nombre de biens")
        quantity.setRange(1, 999999)
        quantity.setValue(count)
        quantity.setFixedWidth(108)
        type_name = Combo()
        type_name.setAccessibleName("Type de bien")
        type_name.setEditable(True)
        type_name.addItems(["Appartement", "Garage", "Maison", "Terrain", "Local commercial", "Immeuble"])
        type_name.setCurrentText(name)
        type_name.lineEdit().setMaxLength(48)
        remove = button("", lambda: self.remove_type(wrap), "trash", "delete", "Retirer ce type", height=34)
        bar.addWidget(quantity)
        bar.addWidget(label("×", 16, MUTED))
        bar.addWidget(type_name, 1)
        bar.addWidget(remove)
        self.rows.addWidget(wrap)
        self.lots.append((wrap, quantity, type_name, remove))
        self.lots[0][3].setEnabled(len(self.lots) > 1)
        if self.isVisible():
            wrap.show()
            self.fit()
            QTimer.singleShot(0, lambda: self.scroller.ensureWidgetVisible(wrap))

    def remove_type(self, wrap):
        if len(self.lots) > 1:
            self.lots = [r for r in self.lots if r[0] != wrap]
            self.rows.removeWidget(wrap)
            wrap.hide()
            wrap.deleteLater()
            self.lots[0][3].setEnabled(len(self.lots) > 1)
            self.fit()

    def set_kind(self, kind):
        self.kind = kind
        self.error.hide()
        for key, b in self.choices.items():
            b.setObjectName("chosen" if key == kind else "choice")
            b.setIcon(icon(key, TEAL if key == kind else MUTED, 17))
            b.style().unpolish(b)
            b.style().polish(b)
        self.cash_label.setVisible(kind == "cash")
        self.names.setVisible(kind != "cash")
        self.place.setVisible(kind == "property")
        self.measures.setVisible(kind == "metal")
        self.types.setVisible(kind == "property")
        self.storage_field.setVisible(kind != "property")
        self.day_caption.setText("Date" if kind == "cash" else "Date d’achat")
        self.amount_caption.setText("Montant" if kind == "cash" else "Prix d’achat total")
        self.money.setAccessibleName(self.amount_caption.text())
        self.hint.setText(
            {
                "cash": "",
                "metal": "Indiquez le prix payé pour l’ensemble de la quantité saisie.",
                "property": "Tous les biens de cet achat restent sur une seule fiche, avec un prix global.",
            }[kind]
        )
        self.hint.setVisible(bool(self.hint.text()))
        if self.current and self.current["outflows"]:
            self.hint.setText(
                "Des sorties sont liées à cette entrée. Sa date et ses valeurs restent modifiables si elles couvrent ces sorties."
            )
            self.hint.show()
        if self.isVisible():
            self.fit()

    def commit(self):
        values = dict(
            scope=self.scope,
            kind=self.kind,
            day=self.day.date().toString(Qt.ISODate),
            amount=self.money.text(),
            code=self.currency.currentData(),
            name=self.cash_name.text() if self.kind == "cash" else self.name.text(),
            country=self.country.text(),
            quantity=self.quantity.text(),
            unit=self.unit.currentText(),
            lots=[(t.currentText(), n.value()) for _, n, t, _ in self.lots],
            storage_id=self.storage_choice.currentData() if self.kind != "property" else None,
            key=self.current["id"] if self.current else None,
        )
        try:
            return self.book.save_asset(**values)
        except PurchaseDateWarning as warning:
            reviewed_leases = warning.leases
            review = Dialog(self, "Vérifier la date d’achat", "Confirmer la date", role="danger")
            review.body.addWidget(label(str(warning), 14, MUTED, wrap=True))
            day = self.day.date().toString("dd/MM/yyyy")
            review.body.addWidget(label(f"Date d’achat proposée · {day}", 14, bold=True))
            for _, tenant, start in reviewed_leases:
                date_text = QDate.fromString(start, Qt.ISODate).toString("dd/MM/yyyy")
                review.body.addWidget(label(f"{tenant} · {date_text}", 14, wrap=True))
            review.cancel.setFocus()
            review.commit = lambda: self.book.save_asset(**values, confirmed_leases=reviewed_leases)
            if review.exec_():
                return review.result_value
            raise ValueError("Vérifiez la date d’achat indiquée.") from None


class OutflowForm(Dialog):
    """Numéraire par devise et lieu, autres retraits par lot."""

    def __init__(self, parent, book, scope, entries, current=None):
        super().__init__(
            parent,
            f"Modifier la sortie n° {current['number']}" if current else "Nouvelle sortie",
            "Enregistrer" if current else "Enregistrer la sortie",
            width=574,
        )
        self.book, self.scope = book, scope
        self.current = current
        self.entries = []
        self.cash = {}
        for credit in book.assets(scope):
            if credit["kind"] == "cash":
                self.cash.setdefault(cash_bucket(credit), []).append(credit)
        self.key = current["outflow_id"] if current else None
        self.symbols = book.currencies()
        self.source = Combo()
        self.source.setMinimumContentsLength(12)
        self.source.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        seen = set()
        for item in entries:
            if item["kind"] == "cash":
                bucket = cash_bucket(item)
                if bucket in seen:
                    continue
                seen.add(bucket)
            self.entries.append(item)
            name = item["name"] or item["currency_name"]
            place = f" · {item['country']}" if item["country"] else ""
            day = QDate.fromString(item["day"], Qt.ISODate).toString("dd/MM/yyyy")
            if item["kind"] == "cash":
                text = f"{item['currency_name']}  ·  {item['code']}  ·  {storage_label(item['storage_name'])}"
            else:
                if item["storage_name"]:
                    place = f" · {storage_label(item['storage_name'])}"
                text = f"N° {item['number']}  ·  {name}{place}  ·  {day}  ·  {item['code']}"
            self.source.addItem(text, item["id"])
            self.source.setItemData(self.source.count() - 1, text, Qt.ToolTipRole)
        self.body.addLayout(field("Devise et lieu, ou lot à utiliser", self.source))
        self.source.setEnabled(len(self.entries) > 1 and not current)
        self.source.setToolTip(self.source.currentText())
        self.panel = None
        self.source.currentIndexChanged.connect(self.choose)
        self.choose(0)

    def choose(self, index):
        if self.panel is not None:
            self.body.removeWidget(self.panel)
            self.panel.hide()
            self.panel.deleteLater()
        self.error.hide()
        self.item = self.entries[index]
        self.source.setToolTip(self.source.currentText())
        self.symbol = self.symbols[self.item["code"]]["symbol"]
        self.limit = remaining(self.item, self.key)
        self.pool = self.cash[cash_bucket(self.item)] if self.item["kind"] == "cash" else []
        kind = self.item["kind"]
        self.panel = QWidget()
        self.body.addWidget(self.panel)
        body = layout(self.panel, 11)
        header = row()
        self.available_label = label("", 14, TEAL, True, True)
        header.addWidget(self.available_label, 1)
        header.addWidget(button("Tout retirer", self.fill, role="link", height=30))
        body.addLayout(header)
        body.addWidget(line())
        group = row()
        self.day = DayInput()
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setCalendarPopup(True)
        earliest = min(x["day"] for x in self.pool) if self.pool else self.item["day"]
        self.day.setMinimumDate(QDate.fromString(earliest, Qt.ISODate))
        self.day.setKeyboardTracking(False)
        self.day.setDate(
            QDate.fromString(self.current["day"], Qt.ISODate) if self.current else QDate.currentDate()
        )
        self.day.setMinimumWidth(150)
        group.addLayout(field("Date de sortie", self.day), 2)
        self.money = entry("0,00")
        self.quantity = entry("0")
        self.counts = {}
        self.description = None
        self.manual = None
        if kind == "cash":
            group.addLayout(field(f"Montant à retirer ({self.item['code']})", self.money), 3)
            if self.current:
                self.money.setText(plain(self.current["amount"]))
        elif kind == "metal":
            unit = self.item["unit"]
            group.addLayout(field(f"Quantité à retirer ({unit})", self.quantity), 3)
            if self.current:
                self.quantity.setText(plain(self.current["quantity"]))
        else:
            group.addStretch(3)
        body.addLayout(group)
        if kind == "property":
            initial = dict(self.current["lots"]) if self.current else {}
            for name, count in self.limit["lots"]:
                bar = row()
                bar.addWidget(label(name, 14, bold=True, wrap=True), 1)
                spin = CountInput()
                spin.setAccessibleName(f"Nombre à retirer · {name}")
                spin.setRange(0, count)
                spin.setValue(initial.get(name, 0))
                spin.setEnabled(count > 0)
                spin.setFixedWidth(108)
                self.counts[name] = spin
                bar.addWidget(spin)
                bar.addWidget(label(f"sur {count}", 13, MUTED))
                body.addLayout(bar)
            if mixed(self.item):
                self.manual = QWidget()
                layout(self.manual).addLayout(
                    field(f"Part du prix d’achat à retirer ({self.item['code']})", self.money)
                )
                body.addWidget(self.manual)
                if self.current:
                    self.money.setText(plain(self.current["amount"]))
                note = "Pour un retrait partiel, indiquez le coût des biens retirés. Le dernier retrait solde le lot."
            else:
                note = "La valeur retirée est proportionnelle au nombre de biens."
        elif kind == "metal":
            note = f"Quantité disponible  ·  {plain(self.limit['quantity'])} {unit}. Le calcul utilise le prix d’achat."
        else:
            self.description = entry("Ex. Courses", self.current["description"] if self.current else "")
            body.addLayout(field("Nom ou descriptif (facultatif)", self.description))
            note = ""
        if note:
            body.addWidget(label(note, 13, MUTED, wrap=True))
        self.preview = label("", 15, DANGER, True, True)
        body.addWidget(self.preview)
        self.money.textChanged.connect(self.refresh)
        self.quantity.textChanged.connect(self.refresh)
        self.day.dateChanged.connect(self.refresh)
        for spin in self.counts.values():
            spin.valueChanged.connect(self.refresh)
        self.panel.show()
        self.refresh()
        self.fit()
        if kind == "cash":
            self.money.setFocus()
        elif kind == "metal":
            self.quantity.setFocus()

    def fill(self):
        if self.item["kind"] == "cash":
            if self.limit["amount"] >= 10**MAX_WHOLE:
                self.problem(
                    f"Le solde dépasse {MAX_WHOLE} chiffres entiers. Répartissez le retrait en plusieurs sorties."
                )
                return
            self.money.setText(plain(self.limit["amount"]))
        elif self.item["kind"] == "metal":
            self.quantity.setText(plain(self.limit["quantity"]))
        else:
            for spin in self.counts.values():
                spin.setValue(spin.maximum())

    def fields(self):
        return dict(
            day=self.day.date().toString(Qt.ISODate),
            amount=self.money.text(),
            quantity=self.quantity.text(),
            lots=[(name, s.value()) for name, s in self.counts.items() if s.value()],
            key=self.key,
        )

    def refresh(self):
        if self.manual is not None:
            full = all(s.value() == s.maximum() for s in self.counts.values())
            self.manual.setVisible(not full)
        self.error.hide()
        if self.pool:
            day = self.day.date().toString(Qt.ISODate)
            self.limit["amount"] = cash_limit(self.pool, day, self.key)
        self.available_label.setText(f"Disponible  ·  {money(self.limit['amount'], self.symbol)}")
        try:
            if self.pool:
                amount = number(self.money.text())
                if amount <= self.limit["amount"]:
                    self.preview.setText(f"Valeur retirée  ·  −{money(amount, self.symbol)}")
                else:
                    self.preview.setText("Montant supérieur au solde disponible dans ce lieu.")
            else:
                amount = prepare_outflow(self.item, **self.fields())["amount"]
                self.preview.setText(f"Valeur retirée  ·  −{money(amount, self.symbol)}")
        except ValueError:
            self.preview.setText("Valeur retirée  ·  —")
        if self.isVisible():
            self.fit()

    def commit(self):
        description = self.description.text() if self.description is not None else ""
        return self.book.save_outflow(self.scope, self.item["id"], description=description, **self.fields())
