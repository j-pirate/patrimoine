"""Biens du profil, fiches de location et suivi des douze mois."""

import sqlite3
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import QCheckBox, QFileDialog, QFrame, QGridLayout, QWidget

from .art import BORDER, MUTED, TEAL
from .forms import CountInput, DayInput, Dialog, confirm, entry, field, inform
from .ledger import money, number, plain
from .rentals import (
    MONTHS,
    booking_issue,
    choices,
    choose_serials,
    delete_lease,
    format_serials,
    inventory,
    leases,
    overlaps,
    save_lease,
    set_paid,
)
from .spreadsheet import write_ods
from .widgets import MASK, Combo, button, card, label, layout, line, pill, row, tile


def french(day):
    return date.fromisoformat(day).strftime("%d/%m/%Y")


def calendar(day=None):
    w = DayInput()
    w.setDisplayFormat("dd/MM/yyyy")
    w.setCalendarPopup(True)
    w.setKeyboardTracking(False)
    w.setDate(QDate.fromString(day, Qt.ISODate) if day else QDate.currentDate())
    return w


def iso(widget):
    return widget.date().toString(Qt.ISODate)


def period(lease):
    text = "Début le " + french(lease.start)
    if lease.release:
        text += "   ·   Libre le " + french(lease.release)
    return text


def change_lease(parent, lease, release):
    return save_lease(
        parent.book,
        parent.scope,
        lease.units,
        lease.tenant,
        lease.start,
        plain(lease.net),
        plain(lease.tax),
        lease.code,
        release,
        lease,
    )


def unit_summary(parent, units):
    """Un seul rappel du lot par ligne, même pour plusieurs biens du même achat."""
    lots = {}
    for unit in units:
        key = unit.asset_id, unit.name, unit.country
        lots.setdefault(key, []).append(f"{unit.kind} {unit.serial}")
    lines = []
    for (key, name, country), titles in lots.items():
        asset = parent.origins.get(key)
        reference = f"Lot {key}"
        if asset and asset["kind"] == "property":
            reference += f" · Entrée n° {asset['number']}"
        lines.append(f"{name} · {', '.join(titles)} ({country}) · {reference}")
    return "\n".join(lines)


def pages(blocks, offset, limit):
    rows = []
    for block in blocks:
        if offset >= block.count:
            offset -= block.count
            continue
        for lo, hi in block.spans:
            if offset >= hi - lo + 1:
                offset -= hi - lo + 1
                continue
            start = lo + offset
            offset = 0
            rows.extend((block, block.unit(n)) for n in range(start, min(hi + 1, start + limit - len(rows))))
            if len(rows) == limit:
                return rows
    return rows


def pager(bar, index, length, size, jump):
    if length <= size:
        return
    last = (length - 1) // size
    prev = button("", lambda: jump(index - 1), "left", "quiet", "Page précédente", 30)
    following = button("", lambda: jump(index + 1), "right", "quiet", "Page suivante", 30)
    prev.setEnabled(index > 0)
    following.setEnabled(index < last)
    bar.addWidget(prev)
    bar.addWidget(label(f"{index + 1} / {last + 1}", 13, MUTED))
    bar.addWidget(following)


def portfolio_size(blocks):
    return sum(x.count for x in blocks)


class SerialForm(Dialog):
    """Préciser les identités après une sortie partielle sans changer le nombre de biens."""

    def __init__(self, parent, blocks):
        super().__init__(parent, "Numéros conservés", width=546)
        self.owner = parent
        self.blocks = blocks
        self.choice = Combo()
        self.choice.setMinimumContentsLength(12)
        self.choice.setSizeAdjustPolicy(Combo.AdjustToMinimumContentsLengthWithIcon)
        for block in blocks:
            a = block.asset
            name = f"Entrée n° {a['number']} · {a['name']} · {block.kind} ({a['country']})"
            self.choice.addItem(name)
            self.choice.setItemData(self.choice.count() - 1, name, Qt.ToolTipRole)
        self.body.addLayout(field("Lot et type de bien", self.choice))
        self.info = label("", 14, MUTED, wrap=True)
        self.body.addWidget(self.info)
        self.numbers = entry("Ex. 1, 3-5")
        self.body.addLayout(field("Numéros des biens encore détenus", self.numbers))
        self.body.addWidget(label(
            "Séparez les numéros par des virgules. Pour les biens 1, 3, 4 et 5, écrivez 1, 3-5. "
            "Ce choix ne change ni les sorties ni les anciennes fiches de location.",
            13, MUTED, wrap=True,
        ))
        self.choice.currentIndexChanged.connect(self.load)
        self.load(0)

    def load(self, index):
        block = self.blocks[index]
        self.choice.setToolTip(self.choice.currentText())
        self.numbers.setText(format_serials(block.spans))
        self.info.setText(f"Biens conservés  ·  {block.count} sur {block.initial}")
        self.error.hide()

    def commit(self):
        block = self.blocks[self.choice.currentIndex()]
        choose_serials(self.owner.book, self.owner.scope, block, self.numbers.text())


class LeaseForm(Dialog):
    """Le loyer indiqué couvre tous les biens cochés. La devise est propre à la fiche."""

    def __init__(self, parent, blocks, records, preselect=None, previous=None):
        super().__init__(
            parent,
            "Modifier la location" if previous else "Nouvelle location",
            "Enregistrer" if previous else "Créer la location",
            width=676,
        )
        self.owner = parent
        self.blocks = blocks
        self.records = records
        self.previous = previous
        self.selected = {u.key: u for u in previous.units} if previous else {}
        if preselect:
            self.selected[preselect.key] = preselect
        self.body.addWidget(
            label(
                parent.scope.name + "   ·   Loyer mensuel pour l’ensemble des biens", 13, TEAL, True, True
            )
        )
        self.tenant = entry("Ex. Camille Martin", previous.tenant if previous else "")
        self.tenant.setMaxLength(100)
        self.start = calendar(previous.start if previous else None)
        self.end = calendar(previous.release if previous else None)
        self.end.setStyleSheet("QDateEdit:disabled {background: #f3f6f7; color: #788f9a;}")
        self.limited = QCheckBox("Premier jour libre")
        self.limited.setToolTip("Cochez pour indiquer la date de libération des biens.")
        self.limited.setChecked(bool(previous and previous.release))
        self.end.setEnabled(self.limited.isChecked())
        dates = row(gap=10)
        dates.addLayout(field("Locataire", self.tenant), 5)
        dates.addLayout(field("Début de location", self.start), 3)
        column = layout(gap=5)
        self.limited.setStyleSheet("padding:0px; font-size:13px; font-weight:600; spacing:6px;")
        column.addWidget(self.limited)
        column.addWidget(self.end)
        dates.addLayout(column, 3)
        self.body.addLayout(dates)
        self.net = entry("Ex. 800", plain(previous.net) if previous else "")
        self.tax = entry("0,00", plain(previous.tax) if previous else "")
        self.code = Combo()
        self.code.setEditable(True)
        self.code.lineEdit().setMaxLength(3)
        self.explicit_code = False
        self.code.activated.connect(self.choose_currency)
        self.code.lineEdit().textEdited.connect(self.choose_currency)
        codes = list(dict.fromkeys([b.asset["code"] for b in blocks] + ["EUR", "USD", "CHF", "GBP"]))
        self.code.addItems(codes)
        if previous:
            self.code.setCurrentText(previous.code)
        elif preselect:
            self.code.setCurrentText(next(b.asset["code"] for b in blocks if b.key == preselect.key[:2]))
        payments = row(gap=10)
        payments.addLayout(field("Loyer HT", self.net), 4)
        payments.addLayout(field("Montant de TVA", self.tax), 4)
        payments.addLayout(field("Devise", self.code), 3)
        self.body.addLayout(payments)
        self.ttc = label("", 15, TEAL, True, True)
        self.body.addWidget(self.ttc)
        self.body.addWidget(line())
        if previous:
            self.body.addWidget(label("Biens de la location", 14, bold=True))
            self.body.addWidget(
                label(unit_summary(parent, previous.units), 14, MUTED, wrap=True)
            )
            self.body.addWidget(
                label(
                    "Une correction s’applique à toute la fiche. Pour changer de locataire, terminez cette location et créez-en une autre.",
                    13,
                    MUTED,
                    wrap=True,
                )
            )
        else:
            self.picker = None
            index = 0
            if preselect:
                for block in self.blocks:
                    if block.key == preselect.key[:2]:
                        index += next(i for i, n in enumerate(block.serials()) if n == preselect.serial)
                        break
                    index += block.count
            self.pick_page(index // 6)
            self.body.addWidget(
                label(
                    "Les loyers restent séparés des entrées et sorties du patrimoine.", 13, MUTED, wrap=True
                )
            )
        self.net.textChanged.connect(self.total)
        self.tax.textChanged.connect(self.total)
        self.code.currentTextChanged.connect(self.total)
        self.limited.toggled.connect(self.end.setEnabled)
        self.limited.toggled.connect(self.refresh)
        self.start.dateChanged.connect(self.refresh)
        self.end.dateChanged.connect(self.refresh)
        self.refresh()
        self.total()
        self.tenant.setFocus()

    def choose_currency(self):
        self.explicit_code = True

    def total(self):
        try:
            t = number(self.net.text(), zero=True) + number(self.tax.text().strip() or "0", zero=True)
            value = money(t, self.code.currentText().upper())
        except ValueError:
            value = "—"
        self.ttc.setText("Loyer mensuel TTC   ·   " + value)

    def pick_page(self, index):
        picker = QWidget()
        box = layout(picker, 4)
        bar = row(gap=6)
        self.counter = label("", 14, bold=True)
        bar.addWidget(self.counter)
        bar.addStretch()
        pager(bar, index, portfolio_size(self.blocks), 6, self.pick_page)
        box.addLayout(bar)
        self.checks = {}
        for block, u in pages(self.blocks, index * 6, 6):
            check = QCheckBox()
            check.setCursor(Qt.PointingHandCursor)
            caption = f"{u.title}   ·   {u.country}   ·   Entrée n° {block.asset['number']}"
            check.setToolTip(caption)
            check.setAccessibleName(caption)
            check.setText(check.fontMetrics().elidedText(caption, Qt.ElideRight, 436).replace("&", "&&"))
            check.setChecked(u.key in self.selected)
            check.clicked.connect(lambda yes, unit=u: self.select_unit(unit, yes))
            note = label("", 12, MUTED)
            self.checks[u] = (check, note, block)
            r = row(gap=6)
            r.addWidget(check, 1)
            r.addWidget(note)
            box.addLayout(r)
        if self.picker is None:
            self.body.addWidget(picker)
        else:
            old = self.picker
            self.body.replaceWidget(old, picker)
            old.hide()
            old.deleteLater()
        self.picker = picker
        self.refresh()
        if self.isVisible():
            picker.show()
            self.fit()

    def select_unit(self, unit, checked):
        if checked:
            self.selected[unit.key] = unit
            if len(self.selected) == 1 and not self.explicit_code:
                self.code.setCurrentText(self.checks[unit][2].asset["code"])
        else:
            self.selected.pop(unit.key, None)
        self.refresh()

    def refresh(self):
        self.end.setMinimumDate(self.start.date().addDays(1))
        if self.previous:
            return
        n = len(self.selected)
        self.counter.setText(f"Biens à louer   ·   {n} sélectionné" + ("s" if n > 1 else ""))
        start = iso(self.start)
        end = iso(self.end) if self.limited.isChecked() else None
        reserved = {
            u.key
            for lease in self.records
            if overlaps(lease, start, end)
            for u in lease.units
        }
        for u, (check, note, block) in self.checks.items():
            status = ""
            if start < block.asset["day"]:
                status = "Acquis le " + french(block.asset["day"])
            elif u.key in reserved:
                status = "Déjà loué"
            issue = booking_issue(block, self.records, start, end)
            if issue and not status:
                status = "À vérifier"
            note.setToolTip(issue)
            check.setEnabled(not status or check.isChecked())
            note.setText(status)

    def commit(self):
        return save_lease(
            self.owner.book,
            self.owner.scope,
            self.selected.values(),
            self.tenant.text(),
            iso(self.start),
            self.net.text(),
            self.tax.text().strip(),
            self.code.currentText(),
            iso(self.end) if self.limited.isChecked() else None,
            self.previous,
        )


class ReleaseForm(Dialog):
    def __init__(self, parent, lease):
        super().__init__(parent, "Terminer la location", "Terminer la location", width=486)
        self.owner = parent
        self.lease = lease
        self.body.addWidget(label(lease.tenant, 16, bold=True, wrap=True))
        self.body.addWidget(label(unit_summary(parent, lease.units), 14, MUTED, wrap=True))
        self.end = calendar(lease.release)
        self.end.setMinimumDate(QDate.fromString(lease.start, Qt.ISODate).addDays(1))
        self.body.addLayout(field("Premier jour libre", self.end))
        self.body.addWidget(
            label(
                "Dès cette date, les biens peuvent être reloués. La fiche et les règlements restent consultables dans l’historique.",
                14,
                MUTED,
                wrap=True,
            )
        )

    def commit(self):
        return change_lease(self.owner, self.lease, iso(self.end))


class PaymentDate(Dialog):
    def __init__(self, parent, month, existing):
        super().__init__(parent, "Date du paiement", "Enregistrer", width=422)
        self.day = calendar(existing)
        self.body.addLayout(field(f"Loyer de {MONTHS[int(month[-2:]) - 1].lower()} {month[:4]}", self.day))
        if existing:
            self.body.addWidget(button("Retirer la date et garder le mois payé", self.accept, role="link"))

    def commit(self):
        return iso(self.day)


class RentSheet(Dialog):
    """Les cases et les dates sont enregistrées au fil des changements."""

    def __init__(self, parent, lease, year=None):
        super().__init__(parent, "Fiche de location", "Fermer", width=738)
        self.owner = parent
        self.lease = lease
        self.cancel.hide()
        self.today = date.today().isoformat()
        header = row()
        header.addWidget(tile("rent", 42))
        details = layout(gap=3)
        details.addWidget(label(lease.tenant, 18, bold=True, wrap=True))
        details.addWidget(label(period(lease), 13, MUTED, wrap=True))
        header.addLayout(details, 1)
        if parent.group:
            who = next(s.name for s in parent.options if s.kind == "person" and s.id == lease.person)
            header.addWidget(label(who, 14, TEAL, True, True), 1)
        else:
            header.addWidget(button("Modifier", lambda: self.done(2), "edit", "quiet", height=35))
            if lease.state(self.today) == "En cours":
                header.addWidget(button("Terminer", lambda: self.done(3), height=35))
            self.footer.insertWidget(0, button("Supprimer la location", self.remove, "trash", "danger"))
        self.body.addLayout(header)
        self.body.addWidget(
            label(unit_summary(parent, lease.units), 14, wrap=True)
        )
        rent = row(gap=10)
        for key, value in (("HT", lease.net), ("TVA", lease.tax), ("TTC", lease.total)):
            text = MASK if parent.hidden else money(value, lease.code)
            rent.addWidget(label(f"{key}   {text}", 14, TEAL if key == "TTC" else MUTED, True, True), 1)
        self.body.addLayout(rent)
        self.body.addWidget(line())
        controls = row(gap=5)
        self.prev = button("", lambda: self.year.stepDown(), "left", "quiet", "Année précédente", 32)
        self.next = button("", lambda: self.year.stepUp(), "right", "quiet", "Année suivante", 32)
        self.year = CountInput()
        self.year.setAccessibleName("Année des loyers")
        self.year.setRange(int(lease.start[:4]), int(lease.last_month[:4]) if lease.last_month else 9999)
        self.year.setValue(year or date.today().year)
        self.year.setFixedWidth(104)
        self.year.setAlignment(Qt.AlignCenter)
        self.year.setKeyboardTracking(False)
        controls.addWidget(self.prev)
        controls.addWidget(self.year)
        controls.addWidget(self.next)
        controls.addStretch()
        self.summary = label("", 14, TEAL, True)
        controls.addWidget(self.summary)
        self.body.addLayout(controls)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(9)
        self.cells = []
        for index, name in enumerate(MONTHS):
            cell = QFrame()
            cell.setObjectName("month")
            cell.setFixedHeight(75)
            fields = layout(cell, 1, (9, 6, 9, 6))
            check = QCheckBox(name)
            check.setAccessibleName(f"Loyer payé · {name}")
            check.setCursor(Qt.PointingHandCursor)
            check.setStyleSheet("font-weight:600; spacing:8px; padding: 3px 6px;")
            check.clicked.connect(lambda yes, i=index: self.toggle(i, yes))
            fields.addWidget(check)
            action = button("", lambda i=index: self.change_date(i), role="link", height=28)
            status = label("", 13, MUTED)
            fields.addWidget(action, 0, Qt.AlignLeft)
            fields.addWidget(status, 0, Qt.AlignCenter)
            grid.addWidget(cell, index // 3, index % 3)
            grid.setColumnStretch(index % 3, 1)
            self.cells.append((cell, check, action, status))
        self.body.addLayout(grid)
        note = (
            "Groupe en lecture seule."
            if parent.group
            else "Cochez les mois payés, puis ajoutez une date si vous la connaissez. Enregistrement automatique."
        )
        self.body.addWidget(label(note, 13, MUTED, wrap=True))
        self.year.valueChanged.connect(self.refresh)
        self.refresh()

    def remove(self):
        lease = self.lease
        detail = (
            f"{lease.tenant} · {period(lease)}\n{unit_summary(self.owner, lease.units)}\n\n"
            "Cette fiche et tous ses règlements seront définitivement effacés. "
            "Les biens et les opérations du journal seront conservés."
        )
        if confirm(
            self, "Supprimer la location ?", detail, "Supprimer",
            lambda: delete_lease(self.owner.book, self.owner.scope, lease),
        ):
            self.accept()

    def month(self, index):
        return f"{self.year.value():04d}-{index + 1:02d}"

    def refresh(self):
        self.prev.setEnabled(self.year.value() > self.year.minimum())
        self.next.setEnabled(self.year.value() < self.year.maximum())
        count = total = 0
        for index, (cell, check, action, status) in enumerate(self.cells):
            month = self.month(index)
            active = self.lease.includes(month)
            paid = month in self.lease.payments
            when = self.lease.payments.get(month)
            count += int(paid)
            total += int(active)
            color, border = (
                ("#e6f7f1", "#a4dacc")
                if paid
                else (("white", BORDER) if active else ("#f4f6f7", "#edf1f3"))
            )
            cell.setStyleSheet(
                f"QFrame#month {{background-color: {color};border:1px solid {border};border-radius:10px;}}"
            )
            check.setChecked(paid)
            check.setEnabled(active and not self.owner.group)
            action.setVisible(paid and not self.owner.group)
            status.setVisible(not paid or self.owner.group)
            if paid:
                action.setText("Payé le " + french(when) if when else "+ Ajouter une date")
                action.setToolTip(
                    "Modifier la date du paiement" if when else "Préciser la date du paiement"
                )
                text = "Payé le " + french(when) if when else "Payé"
            elif not active:
                text = "Hors location"
            else:
                text = "À venir" if month > self.today[:7] else "Non payé"
            status.setText(text)
        self.summary.setText(f"{count} / {total} mois payés")

    def change_date(self, index):
        month = self.month(index)
        dlg = PaymentDate(self, month, self.lease.payments.get(month))
        if dlg.exec_():
            self.toggle(index, True, dlg.result_value)

    def toggle(self, index, paid, when=None):
        month = self.month(index)
        if not paid and self.lease.payments.get(month):
            confirm = Dialog(self, "Annuler ce paiement ?", "Marquer non payé", role="danger")
            confirm.body.addWidget(
                label(
                    f"La date du {french(self.lease.payments[month])} sera retirée du loyer de {MONTHS[index].lower()} {month[:4]}.",
                    14,
                    MUTED,
                    wrap=True,
                )
            )
            confirm.cancel.setFocus()
            if not confirm.exec_():
                self.refresh()
                return
        try:
            self.lease = set_paid(self.owner.book, self.owner.scope, self.lease, month, paid, when)
        except (ValueError, sqlite3.Error) as exc:
            inform(self, "Règlement non enregistré", str(exc))
        self.refresh()


class RentPage(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.owner = parent
        self.today = date.today().isoformat()
        self.names = {s.id: s.name for s in parent.options if s.kind == "person"}
        self.records = leases(parent.book, parent.scope)
        self.blocks = inventory(parent.items, self.records, self.today, choices(parent.book))
        self.partial = [b for b in self.blocks if b.count < b.initial]
        self.active = [r for r in self.records if r.state(self.today) != "Terminée"]
        self.past = [r for r in self.records if r.state(self.today) == "Terminée"]
        known = {block.key: block for block in self.blocks}
        self.uncertain = {block.key for block in self.blocks if block.review}
        unmatched = False
        for lease in self.active:
            for unit in lease.units:
                block = known.get(unit.key[:2])
                if not block or not block.contains(unit.serial):
                    unmatched = True
                    if lease.state(self.today) == "En cours":
                        if block:
                            self.uncertain.add(block.key)
                        else:
                            self.uncertain.update(key for key in known if key[0] == unit.asset_id)
        self.size = portfolio_size(self.blocks)
        self.box = layout(self, 12)
        if not self.records and not self.blocks:
            info = card()
            content = layout(info, 10, 24)
            content.addWidget(tile("rent", 46), 0, Qt.AlignCenter)
            content.addWidget(label("Aucun bien immobilier disponible", 17, bold=True), 0, Qt.AlignCenter)
            text = (
                "Choisissez un profil individuel pour saisir un bien."
                if parent.group
                else "Ajoutez d’abord un bien immobilier dans « Entrées et Sorties »."
            )
            content.addWidget(label(text, 14, MUTED, wrap=True), 0, Qt.AlignCenter)
            if not parent.group:
                content.addWidget(
                    button("Voir les entrées", lambda: parent.navigate("wallet", "property"), "wallet"),
                    0,
                    Qt.AlignCenter,
                )
            self.box.addWidget(info)
            return
        mode = parent.rent_mode or ("active" if self.active else "history" if self.past else "units")
        tabs = row(gap=8)
        for key, title, n in (
            ("active", "Locations", len(self.active)),
            ("units", "Biens", self.size),
            ("history", "Historique", len(self.past)),
        ):
            tabs.addWidget(
                button(
                    f"{title}   {n}",
                    lambda k=key: self.show_tab(k),
                    role="chosen" if mode == key else "choice",
                    height=37,
                )
            )
        tabs.addStretch()
        if mode == "active":
            due = [r for r in self.active if r.state(self.today) == "En cours"]
            paid = sum(self.today[:7] in r.payments for r in due)
            tabs.addWidget(
                label(
                    f"{MONTHS[int(self.today[5:7]) - 1]} {self.today[:4]}   ·   {paid} / {len(due)} payés",
                    13,
                    TEAL,
                    True,
                )
            )
        elif mode == "units":
            free = sum(b.count - len(b.occupied) for b in self.blocks if b.key not in self.uncertain)
            if self.partial and not parent.group:
                tabs.addWidget(button("Numéros conservés", self.edit_serials, role="link", height=35))
            tabs.addWidget(
                label(
                    f"{free} bien{'s' if free > 1 else ''} libre{'s' if free > 1 else ''}", 13, TEAL, True
                )
            )
        self.box.addLayout(tabs)
        if any(b.review for b in self.blocks):
            self.box.addWidget(label(
                "La quantité a changé. Vérifiez les numéros conservés dans Biens avant de relouer.",
                13, "#8d5513", wrap=True,
            ))
        if unmatched:
            self.box.addWidget(
                label(
                    "Un bien loué ou réservé ne correspond plus au lot. Vérifiez le type de bien, "
                    "les numéros conservés et les dates. Les sorties ne ferment pas les locations.",
                    13,
                    "#8d5513",
                    wrap=True,
                )
            )
        if mode == "units":
            if not self.size:
                self.box.addWidget(label("Aucun bien immobilier disponible.", 14, MUTED))
            self.grid = None
            self.units_page(0)
            return
        records = self.active if mode == "active" else self.past
        if not records:
            text = (
                "Les locations terminées apparaîtront ici."
                if mode == "history"
                else "Aucune location en cours ou à venir."
            )
            self.box.addWidget(label(text, 14, MUTED))
        for lease in records:
            self.lease_row(lease)
        if records:
            self.box.addWidget(
                label("Les règlements sont suivis ici, sans effet sur le patrimoine.", 13, MUTED, wrap=True)
            )

    def edit_serials(self):
        if self.owner.current_view() and SerialForm(self.owner, self.partial).exec_():
            self.show_tab("units")

    def show_tab(self, mode):
        self.owner.rent_mode = mode
        self.owner.redraw()

    def lease_row(self, lease):
        box = card()
        bar = row(box, 12, (16, 14, 16, 14))
        bar.addWidget(tile("rent", 40))
        who = lease.tenant
        if self.owner.group:
            who += f"   ·   {self.names[lease.person]}"
        title = layout(gap=4)
        title.addWidget(label(who, 16, bold=True, wrap=True))
        title.addWidget(label(unit_summary(self.owner, lease.units), 13, MUTED, wrap=True))
        bar.addLayout(title, 4)
        stage = lease.state(self.today)
        state = layout(gap=5)
        if stage == "En cours":
            state.addWidget(
                pill("Payé")
                if self.today[:7] in lease.payments
                else pill("Non payé", "#96540d", "#fff1d9"),
                0,
                Qt.AlignLeft,
            )
        else:
            state.addWidget(pill(stage, MUTED, "#edf2f6"), 0, Qt.AlignLeft)
        state.addWidget(label(period(lease).replace("   ·   ", "\n"), 12, MUTED, wrap=True))
        bar.addLayout(state, 2)
        price = layout(gap=4)
        value = MASK if self.owner.hidden else money(lease.total, lease.code)
        price.addWidget(label(value, 16, TEAL, True, True))
        price.addWidget(label("TTC par mois", 12, MUTED))
        bar.addLayout(price, 2)
        bar.addWidget(button("Fiche", lambda: self.sheet(lease), "right", "link", "Voir la fiche", 34))
        self.box.addWidget(box)

    def units_page(self, index):
        panel = card()
        box = layout(panel, 7, (16, 10, 16, 10))
        if self.size > 8:
            bar = row(gap=6)
            bar.addWidget(label("Biens immobiliers", 14, bold=True))
            bar.addStretch()
            pager(bar, index, self.size, 8, self.units_page)
            box.addLayout(bar)
        for i, (block, u) in enumerate(pages(self.blocks, index * 8, 8)):
            if i:
                box.addWidget(line())
            bar = row(gap=12)
            bar.addWidget(tile("property", 36))
            info = layout(gap=2)
            info.addWidget(label(u.title, 15, bold=True, wrap=True))
            owner = self.names[block.asset["person"]] + "   ·   " if self.owner.group else ""
            info.addWidget(
                label(f"{owner}{u.country}   ·   Entrée n° {block.asset['number']}", 12, MUTED, wrap=True)
            )
            bar.addLayout(info, 3)
            lease = block.occupied.get(u.serial)
            bar.addWidget(label(lease.tenant if lease else "", 14, MUTED, wrap=True), 2)
            if lease:
                bar.addWidget(pill("Loué"))
            elif block.key in self.uncertain:
                bar.addWidget(pill("À vérifier", "#8d5513", "#fff2dd"))
            else:
                bar.addWidget(pill("Non loué", MUTED, "#edf2f6"))
            if lease:
                bar.addWidget(button("Fiche", lambda r=lease: self.sheet(r), "right", "link", height=35))
            elif not self.owner.group and not block.review:
                bar.addWidget(button("Louer", lambda unit=u: self.new(unit), "plus", "link", height=35))
            box.addLayout(bar)
        if self.grid is None:
            self.box.addWidget(panel)
        else:
            self.box.replaceWidget(self.grid, panel)
            self.grid.hide()
            self.grid.deleteLater()
        self.grid = panel

    def export(self):
        if not self.records:
            inform(self.owner, "Aucune location", "Aucune fiche à exporter pour cette sélection.")
            return
        prefix = "loyers-exemple-" if self.owner.demo else "loyers-"
        suggested = prefix + datetime.now().strftime("%Y%m%d-%H%M%S") + ".ods"
        name, _ = QFileDialog.getSaveFileName(
            self.owner,
            "Exporter les loyers avec locataires et montants en clair",
            str(Path.home() / suggested),
            "Tableur LibreOffice (*.ods)",
            options=QFileDialog.DontConfirmOverwrite,
        )
        if not name:
            return
        path = Path(name if name.lower().endswith(".ods") else name + ".ods")
        try:
            write_ods(self.owner.book, path, rental_scope=self.owner.scope)
        except FileExistsError:
            inform(
                self.owner,
                "Nom déjà utilisé",
                "Choisissez un nouveau nom pour conserver le fichier existant.",
            )
        except (OSError, sqlite3.Error, ValueError, BadZipFile) as exc:
            inform(self.owner, "Échec de l’export", str(exc))
        else:
            inform(
                self.owner, "Loyers exportés", f"{self.owner.scope.name} · Locations et historique\n{path}"
            )

    def new(self, unit=None):
        if not self.owner.current_view():
            return
        if not self.blocks:
            inform(
                self.owner,
                "Aucun bien disponible",
                "Ajoutez d’abord un bien immobilier dans « Entrées et Sorties ».",
            )
            return
        dialog = LeaseForm(self.owner, self.blocks, self.records, unit)
        if dialog.exec_():
            self.sheet(self.lookup(dialog.result_value))

    def lookup(self, key):
        return next((r for r in leases(self.owner.book, self.owner.scope) if r.id == key), None)

    def sheet(self, lease):
        year = None
        while lease:
            if not self.owner.current_view():
                return
            dlg = RentSheet(self.owner, lease, year)
            result = dlg.exec_()
            year = dlg.year.value()
            lease = dlg.lease
            if result not in (2, 3):
                break
            if result == 2:
                form = LeaseForm(self.owner, self.blocks, self.records, previous=lease)
            else:
                form = ReleaseForm(self.owner, lease)
            changed = form.exec_()
            lease = self.lookup(lease.id)
            if result == 3 and changed:
                break
        self.show_tab("history" if lease and lease.state(self.today) == "Terminée" else "active")
