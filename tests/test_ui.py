"""Parcours Qt sans écran ni données personnelles."""

import os
import socket
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QDate, QEvent, Qt, QTimer
from PyQt5.QtGui import QMouseEvent, QPalette
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QCheckBox, QDialog, QLabel, QPushButton

from patrimoine.__main__ import application, claim_window
from patrimoine.example import example
from patrimoine.forms import AssetForm, CurrencyForm, Dialog, OutflowForm, ScopeForm, StorageForm
from patrimoine.ledger import Ledger, summarize
from patrimoine.rent_ui import LeaseForm, PaymentDate, ReleaseForm, RentSheet, SerialForm
from patrimoine.spreadsheet import workbook
from patrimoine.transfer import read_backup, restore, revision
from patrimoine.widgets import MASK, Banner, Diagram, Selector
from patrimoine.window import PAGE_SIZE, MainWindow


def click(widget):
    QTest.mouseClick(widget, Qt.LeftButton)
    QApplication.processEvents()


def find(parent, caption):
    return next(
        b
        for b in parent.findChildren(QPushButton)
        if b.isVisible() and (b.text().strip() == caption or b.toolTip() == caption)
    )


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application(["test-patrimoine"])

    def setUp(self):
        self.book = Ledger()
        self.window = MainWindow(self.book)
        self.window.resize(1160, 800)
        self.window.show()
        self.app.processEvents()
        if self.app.platformName() == "xcb":
            self.window.activateWindow()
            self.assertTrue(QTest.qWaitForWindowActive(self.window))
        self.addCleanup(self.window.close)

    def dialog(self, trigger, expected, fill):
        """Exécuter des actions dans la boucle modale, en remontant les échecs au test."""
        errors = []

        def interact():
            dlg = self.app.activeModalWidget()
            try:
                self.assertIsInstance(dlg, expected)
                fill(dlg)
                click(dlg.submit)
                self.assertEqual(dlg.result(), QDialog.Accepted, dlg.error.text())
            except Exception as exc:
                errors.append(exc)
                if dlg:
                    dlg.reject()

        QTimer.singleShot(0, interact)
        trigger()
        self.app.processEvents()
        if errors:
            raise errors[0]

    def test_home_history_period_hover_keyboard_and_privacy(self):
        w = self.window
        self.assertIsNone(w.history)
        w.toggle_demo()
        self.app.processEvents()
        click(find(w, "Évolution"))
        card = w.history
        plot = card.plot
        self.assertEqual(len(plot.points), 12)
        self.assertEqual(card.year.value(), card.today.year)
        self.assertFalse(card.forward.isEnabled())
        click(card.back)
        self.assertEqual(card.year.value(), card.today.year - 1)
        card.year.setValue(2025)
        click(card.choices[5])
        self.assertEqual(len(plot.points), 5)
        self.assertEqual(plot.points[-1]["date"], "2025-12-31")
        pos = plot.position(3).toPoint()
        event = QMouseEvent(QEvent.MouseMove, pos, plot.mapToGlobal(pos), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
        with patch("patrimoine.history_ui.QToolTip.showText") as tip:
            self.app.sendEvent(plot, event)
            self.assertIn("31 déc. 2024", tip.call_args.args[1])
            self.assertIn("Or", tip.call_args.args[1])
            self.assertIn("%", tip.call_args.args[1])
        self.assertEqual(card.breakdown.point["total"], 133500)
        QTest.keyClick(plot, Qt.Key_Right)
        self.assertEqual(card.breakdown.point["total"], 229500)
        click(card.choices[10])
        self.assertEqual(len(plot.points), 10)
        w.toggle_mask()
        self.app.processEvents()
        self.assertIsNone(w.history)
        w.toggle_mask()
        w.select(next(s for s in w.options if s.name == "Alice Martin"))
        w.history.year.setValue(2025)
        self.assertEqual(w.history.plot.points[-1]["total"], 178500)

    def test_create_storage_from_entry_and_show_balance_on_home(self):
        w = self.window
        alice = self.book.save_scope("person", "Alice")
        bob = self.book.save_scope("person", "Bob")
        group = self.book.save_scope("group", "Duo", (alice.id, bob.id))
        w.resize(820, 650)
        w.select(alice, "home")

        def credit(form):
            self.assertIsNone(form.storage_choice.currentData())
            form.money.setText("100")
            form.day.setDate(QDate(2026, 1, 1))
            self.dialog(
                lambda: click(find(form, "Ajouter un lieu de stockage")),
                StorageForm,
                lambda dialog: dialog.name.setText("Banque HSBC"),
            )
            self.assertEqual(form.storage_choice.currentText(), "Banque HSBC")
            self.assertEqual(form.money.text(), "100")

        self.dialog(w.new_asset, AssetForm, credit)
        self.assertEqual(w.items[0]["storage_name"], "Banque HSBC")
        self.assertTrue(any(x.isVisible() and x.text() == "Banque HSBC" for x in w.findChildren(QLabel)))
        self.assertEqual(w.view.horizontalScrollBar().maximum(), 0)
        w.select(group, "home")
        self.app.processEvents()
        self.assertTrue(any(x.isVisible() and x.text() == "Banque HSBC" for x in w.findChildren(QLabel)))
        self.assertFalse(any(x.isVisible() and x.text() == "Gérer les lieux" for x in w.findChildren(QPushButton)))

    def test_second_launch_activates_same_base_and_releases_lock_on_close(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "base.sqlite3"
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as second:
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as first:
                    self.assertTrue(claim_window(first, path))
                    self.assertFalse(claim_window(second, path))
                    self.assertEqual(first.recv(16), b"show")
                self.assertTrue(claim_window(second, path))

    def test_stale_form_and_old_profile_after_external_import(self):
        with tempfile.TemporaryDirectory() as d, closing(example(True)) as alice, closing(Ledger()) as bob:
            path = Path(d) / "active.sqlite3"
            alice.remember(alice.scopes()[0])
            alice.backup(path)
            b = Ledger(path)
            w = MainWindow(b)
            self.addCleanup(w.close)
            w.show()
            w.navigate("wallet")
            who = w.scope
            old = next(i for i in w.items if i["kind"] == "cash")
            form = AssetForm(w, b, who, old)
            with closing(Ledger(path)) as other:
                other.save_asset(who, "cash", old["day"], "3500", "EUR", name="Nouveau libellé", key=old["id"])
                form.money.setText("1250")
                form.submit.click()
                self.assertIn("changé", form.error.text())
                form.reject()
                self.assertEqual(other.assets(who, old["id"])[0]["amount"], 3500)
                w.navigate("rent")
                self.assertTrue(w.rent_view.records)
                person = bob.save_scope("person", "Bob")
                bob.save_asset(person, "cash", "2026-01-01", "900", "USD")
                restore(other, bob, revision(other))
                with self.assertRaises(ValueError):
                    b.save_asset(who, "cash", "2026-01-01", "110", "USD", key=1)
                with self.assertRaises(ValueError):
                    b.delete_asset(who, 1)
                exported = Path(d) / "ancien-profil.ods"
                with patch("patrimoine.rent_ui.QFileDialog.getSaveFileName", return_value=(str(exported), "")), \
                        patch("patrimoine.rent_ui.inform") as info:
                    w.rent_view.export()
                self.assertFalse(exported.exists())
                self.assertIn("changé", info.call_args.args[2])
                self.assertFalse(w.current_view())
                self.assertEqual(w.scope, person)
                self.assertEqual(w.items[0]["amount"], 900)
            w.close()

    def test_price_scale_survives_unchanged_edit(self):
        b = self.book
        who = b.save_scope("person", "Alice")
        for kind in ("metal", "property"):
            key = b.save_asset(
                who, kind, "2024-01-01", "100,000", "USD", name="Lot", country="France",
                lots=[("Garage", 3)], quantity="3", unit="g",
            )
            b.save_outflow(who, key, "2024-01-02", quantity="1", lots=[("Garage", 1)])
            item = b.assets(who, key)[0]
            before = workbook(b)
            form = AssetForm(self.window, b, who, item)
            self.assertEqual(form.money.text(), "100,000")
            form.submit.click()
            self.assertEqual(form.result(), QDialog.Accepted)
            self.assertEqual(str(b.assets(who, key)[0]["balance"]["amount"]), "66.667")
            self.assertEqual(workbook(b), before)

    def test_purchase_date_prompt_can_be_cancelled_or_confirmed(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "wallet")
        asset = next(item for item in w.items if item["name"] == "Résidence du Parc")
        form = AssetForm(w, w.book, w.scope, asset)
        form.day.setDate(QDate(2026, 1, 1))

        with patch.object(Dialog, "exec_", return_value=QDialog.Rejected):
            form.submit.click()
        self.assertEqual(form.result(), QDialog.Rejected)
        self.assertEqual(w.book.assets(w.scope, asset["id"])[0]["day"], asset["day"])

        shown = []

        def confirm(review):
            shown.append((review.windowTitle(), [text.text() for text in review.findChildren(QLabel)]))
            review.submit.click()
            return review.result()

        with patch.object(Dialog, "exec_", confirm):
            form.submit.click()
        self.assertEqual(form.result(), QDialog.Accepted)
        self.assertEqual(shown[0][0], "Vérifier la date d’achat")
        self.assertTrue(any("Noé Leroy" in text for text in shown[0][1]))
        self.assertEqual(w.book.assets(w.scope, asset["id"])[0]["day"], "2026-01-01")

    def test_total_beyond_input_limit_requires_split(self):
        b = self.book
        a = b.save_scope("person", "Alice")
        for amount in ("600000000000000", "400000000000000"):
            b.save_asset(a, "cash", "2020-01-01", amount, "USD")
        dlg = OutflowForm(self.window, b, a, b.assets(a))
        dlg.show()
        click(find(dlg, "Tout retirer"))
        self.assertIn("plusieurs sorties", dlg.error.text())
        self.assertEqual(dlg.money.text(), "")
        dlg.reject()
        self.assertEqual(len(workbook(b)["Journal"]), 2)

    def test_paged_journal_preserves_global_search_sort_and_actions(self):
        b, w = self.book, self.window
        a = b.save_scope("person", "Alice")
        reference = "Z" * 100
        for n in range(PAGE_SIZE + 3):
            b.save_asset(a, "cash", "2024-04-04", "1", "USD", name=f"Lot {n}" if n else reference)
        b.save_outflow(a, 1, "2024-05-01", amount="2")
        w.resize(820, 650)
        w.select(a, "wallet")
        self.app.processEvents()
        self.assertEqual(len(w.rows), PAGE_SIZE)
        self.assertEqual(w.view.horizontalScrollBar().maximum(), 0)
        for action in ("Sortir", "Modifier", "Supprimer"):
            self.assertFalse(find(w.rows[0][0], action).visibleRegion().isEmpty())
        w.search.setText(reference)
        self.assertEqual(len(w.rows), 1)
        w.search.clear()
        click(w.next_page)
        self.assertEqual(len(w.rows), 4)
        w.toggle_mask()
        self.assertEqual(w.page_number.value(), 2)
        w.search.setText(f"sortie n° {PAGE_SIZE + 4}")
        self.assertEqual([x.property("number") for x, _, _ in w.rows], [PAGE_SIZE + 4])
        w.sort_selector.setCurrentIndex(1)
        self.assertEqual(len(w.rows), 1)
        w.search.clear()
        self.assertEqual(w.rows[0][0].property("number"), PAGE_SIZE + 4)
        w.sort_selector.setCurrentIndex(0)
        w.reveal_movement(1, debit=True)
        for _ in range(3):
            self.app.processEvents()
        self.assertEqual(w.page_number.value(), 2)
        self.assertFalse(w.rows[-1][0].visibleRegion().isEmpty())

    def test_adjust_retained_units_and_identify_lease(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "rent")
        w.rent_view.show_tab("units")
        self.app.processEvents()
        self.dialog(
            lambda: click(find(w, "Numéros conservés")), SerialForm, lambda dlg: dlg.numbers.setText("1, 3")
        )
        self.assertEqual(list(w.rent_view.partial[0].serials()), [1, 3])
        record = next(r for r in w.rent_view.records if r.tenant == "Atelier Rivage")
        sheet = RentSheet(w, record, 2026)
        self.assertTrue(any("Lot 6 · Entrée n° 3" in text.text() for text in sheet.findChildren(QLabel)))
        sheet.reject()

    def test_from_empty_to_mixed_assets(self):
        w = self.window
        self.assertEqual(w.page, "home")
        self.assertIsNone(w.scope)
        self.dialog(
            lambda: click(w.findChild(Selector)), ScopeForm, lambda dlg: QTest.keyClicks(dlg.name, "Alice")
        )
        self.assertEqual(w.scope.name, "Alice")

        def property_purchase(form):
            click(form.choices["property"])
            self.assertTrue(form.types.isVisible())
            form.name.setText("Lot centre")
            self.assertFalse(form.country.text())
            self.assertIn("France", form.country.placeholderText())
            self.assertEqual(form.country.palette().color(QPalette.PlaceholderText).name(), "#849198")
            form.country.setText("France")
            form.lots[0][1].setValue(4)
            form.lots[0][2].setCurrentText("Garage")
            click(find(form, "Ajouter un type"))
            form.lots[1][1].setValue(3)
            form.lots[1][2].setCurrentText("Appartement")
            form.day.setDate(QDate(2023, 10, 4))
            form.money.setText("100 000")

        self.dialog(lambda: click(find(w, "Ajouter un actif")), AssetForm, property_purchase)
        self.assertEqual(len(w.items), 1)
        self.assertEqual(w.items[0]["lots"], [["Garage", 4], ["Appartement", 3]])
        self.assertEqual(w.items[0]["day"], "2023-10-04")

        def money(form):
            def euro(dlg):
                QTest.keyClicks(dlg.code, "EUR")
                self.assertEqual(dlg.name.text(), "Euro")

            self.dialog(lambda: click(find(form, "Ajouter une devise")), CurrencyForm, euro)
            self.assertEqual(form.currency.currentData(), "EUR")
            form.money.setText("10000")

        self.dialog(w.new_asset, AssetForm, money)
        self.assertEqual(w.findChild(Banner).total, "Taux à renseigner")
        click(find(w, "Renseigner les taux"))
        self.assertEqual(w.page, "currency")
        self.dialog(lambda: click(find(w, "Modifier")), CurrencyForm, lambda dlg: dlg.rate.setText("1,1"))
        click(find(w, "Accueil"))
        self.assertEqual(w.findChild(Banner).total, "111 000,00 $")

        def coin(form):
            click(form.choices["metal"])
            form.name.setText("Bitcoin")
            form.quantity.setText("0,00000001")
            form.unit.setCurrentText("unité")
            form.currency.setCurrentText("USD")
            form.money.setText("9000")

        self.dialog(w.new_asset, AssetForm, coin)
        self.assertEqual(w.findChild(Banner).total, "120 000,00 $")
        diagrams = {d.kind: d for d in w.findChildren(Diagram)}
        self.assertEqual(len(diagrams), 3)
        self.assertAlmostEqual(diagrams["metal"].ratio ** 2, 0.09)
        click(diagrams["property"])
        self.assertEqual(w.page, "wallet")
        self.assertEqual(w.category, "property")
        self.assertEqual(sum(block.isVisible() for block, _, _ in w.rows), 1)
        self.dialog(
            lambda: click(find(w, "Modifier")), AssetForm, lambda form: form.money.setText("120000")
        )
        self.assertEqual(summarize(w.items, w.codes).total, 140000)
        self.dialog(lambda: click(find(w, "Supprimer")), QDialog, lambda dlg: None)
        self.assertEqual(len(w.items), 2)
        w.filter_selector.setCurrentIndex(0)
        w.search.setText("Bitcoin")
        self.assertEqual(sum(block.isVisible() for block, _, _ in w.rows), 1)

    def test_group_and_selection(self):
        w = self.window
        click(find(w, "Profils et groupes"))
        for name in ("Alice", "Bob"):
            self.dialog(
                lambda: click(find(w, "Créer un profil")),
                ScopeForm,
                lambda dlg, who=name: dlg.name.setText(who),
            )
            self.book.save_asset(w.scope, "cash", "2024-01-02", "100", "USD")

        def fill(dlg):
            dlg.name.setText("Famille")
            for box in dlg.checks.values():
                box.setChecked(True)

        self.dialog(lambda: click(find(w, "Créer un groupe")), ScopeForm, fill)
        self.assertTrue(w.group)
        click(find(w, "Accueil"))
        self.assertEqual(w.findChild(Banner).total, "200,00 $")
        click(w.findChild(Diagram))
        self.assertEqual(len(w.rows), 2)
        self.assertFalse(
            any(
                b.isVisible() and b.toolTip() in ["Modifier", "Supprimer"]
                for b in w.findChildren(QPushButton)
            )
        )
        selector = w.findChild(Selector)
        click(selector)
        menu = selector.popup
        QTest.keyClick(menu, Qt.Key_Down)
        QTest.keyClick(menu, Qt.Key_Return)
        self.app.processEvents()
        self.assertFalse(w.group)
        self.assertEqual(w.scope.name, "Alice")
        self.assertEqual(len(w.items), 1)

    def test_demo_and_mask(self):
        w = self.window
        click(find(w, "Découvrir un exemple"))
        self.assertTrue(w.demo)
        self.assertEqual(len(w.items), 6)
        self.assertEqual(w.findChild(Banner).total, "212 450,00 $")
        QTest.keyClick(w, Qt.Key_H, Qt.ControlModifier)
        self.app.processEvents()
        self.assertEqual(w.findChild(Banner).total, MASK)
        self.assertTrue(all(d.value == MASK for d in w.findChildren(Diagram)))
        click(find(w, "Quitter l’exemple"))
        self.assertFalse(w.demo)
        self.assertEqual(w.book.scopes(), [])
        self.assertEqual(list(w.book.currencies()), ["USD"])

    def test_journal_window_sizes(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "wallet")
        for width, height in [(820, 800), (820, 620), (1024, 706), (1200, 800)]:
            w.resize(width, height)
            self.app.processEvents()
            self.assertEqual(w.view.horizontalScrollBar().maximum(), 0)
            self.assertTrue(find(w, "Nouvelle sortie").isVisible())
            self.assertTrue(find(w, "Nouvelle entrée").isVisible())

    def test_alice_gold_is_second_and_vacation_uses_savings(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "wallet")
        self.app.processEvents()
        self.assertEqual(w.sort_selector.currentText(), "Date croissante")
        self.assertEqual([x["number"] for x in w.journal], [1, 2, 3, 4, 5, 6])
        self.assertEqual((w.journal[1]["name"], w.journal[1]["day"]), ("Or", "2024-06-18"))
        self.assertEqual(w.journal[2]["name"], "AB")
        entry = w.journal[3]
        self.assertEqual((entry["name"], entry["owner"]), ("Épargne", "Alice Martin"))
        self.assertEqual((entry["amount"], entry["balance"]["amount"]), (15000, 14500))
        self.assertEqual(w.journal[5]["allocations"], ((entry["id"], 4, 500),))
        self.assertEqual([block.property("number") for block, _, _ in w.rows], [1, 2, 3, 4, 5, 6])
        w.sort_selector.setCurrentText("Date décroissante")
        self.app.processEvents()
        self.assertEqual([x["number"] for x in w.journal], [6, 5, 4, 3, 2, 1])
        self.assertEqual(w.journal[-2]["name"], "Or")

    def test_outflow_journal(self):
        w = self.window
        person = self.book.save_scope("person", "Alice")
        self.book.save_currency("EUR", "Euro", "€", "1.10")
        key = self.book.save_asset(
            person,
            "property",
            "2024-01-05",
            "45000",
            "EUR",
            name="AB",
            country="France",
            lots=[("Garage", 3)],
        )
        self.book.save_asset(person, "cash", "2024-02-01", "1500", "EUR")
        w.select(person)
        self.app.processEvents()
        click(find(w, "Entrées et Sorties"))
        w.filter_selector.setCurrentIndex(w.filter_selector.findData("property"))

        def garage(dlg):
            self.assertEqual(dlg.item["id"], key)
            self.assertFalse(dlg.source.isEnabled())
            self.assertEqual(dlg.counts["Garage"].maximum(), 3)
            self.assertEqual(dlg.day.minimumDate(), QDate(2024, 1, 5))
            dlg.counts["Garage"].setValue(1)
            dlg.day.setDate(QDate(2025, 5, 11))
            self.assertIn("−15 000,00 €", dlg.preview.text())

        self.dialog(lambda: click(find(w, "Sortir")), OutflowForm, garage)
        self.assertEqual(w.origins[key]["balance"]["lots"], [("Garage", 2)])

        def cash(dlg):
            self.assertEqual(dlg.source.count(), 2)
            dlg.source.setCurrentIndex(dlg.source.findData(key))
            self.assertEqual(dlg.counts["Garage"].maximum(), 2)
            dlg.source.setCurrentIndex(0)
            self.assertEqual(dlg.item["kind"], "cash")
            dlg.day.setDate(QDate(2025, 6, 2))
            dlg.money.setText("2000")
            click(dlg.submit)
            self.assertTrue(dlg.error.isVisible())
            dlg.money.setText("500")
            self.assertIn("−500,00 €", dlg.preview.text())

        self.dialog(lambda: click(find(w, "Nouvelle sortie")), OutflowForm, cash)
        self.assertEqual(len(w.journal), 4)
        w.sort_selector.setCurrentText("Date décroissante")
        self.app.processEvents()
        self.assertEqual(w.journal[0]["day"], "2025-06-02")
        w.direction_selector.setCurrentIndex(2)
        w.search.setText("ab")
        w.sort_selector.setCurrentText("Date croissante")
        self.app.processEvents()
        self.assertEqual(w.journal[0]["day"], "2024-01-05")
        self.assertEqual(w.journal[-1]["day"], "2025-06-02")
        self.assertEqual(w.direction, "out")
        self.assertEqual(w.search.text(), "ab")
        self.assertEqual(sum(block.isVisible() for block, _, _ in w.rows), 1)
        self.dialog(
            lambda: click(find(w, "Origine")),
            QDialog,
            lambda dlg: self.assertIn("Entrée", dlg.windowTitle()),
        )
        self.dialog(
            lambda: click(find(w, "Modifier")), OutflowForm, lambda dlg: dlg.counts["Garage"].setValue(2)
        )
        self.assertEqual(w.origins[key]["balance"]["amount"], 15000)
        click(find(w, "Accueil"))
        self.assertEqual(w.findChild(Banner).total, "17 600,00 $")
        click(find(w, "Entrées et Sorties"))
        self.assertEqual(w.sort_selector.currentText(), "Date croissante")
        w.direction_selector.setCurrentIndex(2)
        self.dialog(lambda: click(find(w, "Supprimer")), QDialog, lambda dlg: None)
        self.assertEqual(w.origins[key]["balance"]["amount"], 45000)
        self.assertEqual(len(w.journal), 3)

    def test_mixed_and_exhausted(self):
        w = self.window
        person = self.book.save_scope("person", "Alice")
        key = self.book.save_asset(
            person,
            "property",
            "2020-03-15",
            "30000",
            "USD",
            name="A",
            country="France",
            lots=[("Garage", 1), ("Appartement", 2)],
        )
        w.select(person, "wallet")
        self.app.processEvents()

        def select_lot(dlg):
            dlg.counts["Garage"].setValue(1)
            self.assertTrue(dlg.money.isVisible())
            dlg.money.setText("4000")

        self.dialog(lambda: click(find(w, "Sortir")), OutflowForm, select_lot)
        self.assertEqual(w.origins[key]["balance"]["amount"], 26000)

        def all_left(dlg):
            self.assertFalse(dlg.counts["Garage"].isEnabled())
            click(find(dlg, "Tout retirer"))
            self.assertFalse(dlg.money.isVisible())
            self.assertIn("−26 000,00 $", dlg.preview.text())

        self.dialog(lambda: click(find(w, "Sortir")), OutflowForm, all_left)
        self.assertFalse(find(w, "Sortir").isEnabled())
        click(find(w, "Accueil"))
        self.assertEqual(w.findChild(Banner).total, "0,00 $")
        self.assertFalse(w.findChildren(Diagram))
        click(find(w, "Voir les mouvements"))
        self.assertEqual(len(w.journal), 3)

    def test_weight_and_read_only_group(self):
        w = self.window
        alice = self.book.save_scope("person", "Alice")
        bob = self.book.save_scope("person", "Bob")
        family = self.book.save_scope("group", "Famille", [alice.id, bob.id])
        key = self.book.save_asset(
            alice, "metal", "2020-03-15", "3000", "USD", name="Or", quantity="20", unit="g"
        )
        w.select(alice, "wallet")
        self.app.processEvents()
        self.dialog(lambda: click(find(w, "Sortir")), OutflowForm, lambda dlg: dlg.quantity.setText("2,5"))
        self.assertEqual(w.origins[key]["balance"]["amount"], 2625)
        w.select(family, "wallet")
        self.app.processEvents()
        self.assertEqual(len(w.journal), 2)
        self.assertFalse(
            any(
                b.isVisible() and b.text().strip() in ["Sortir", "Nouvelle sortie", "Nouvelle entrée"]
                for b in w.findChildren(QPushButton)
            )
        )
        self.dialog(
            lambda: click(find(w.rows[1][0], "Voir la fiche")),
            QDialog,
            lambda dlg: self.assertIn("Sortie", dlg.windowTitle()),
        )
        click(find(w, "Accueil"))
        self.assertEqual(w.findChild(Banner).total, "2 625,00 $")

    def test_profile_hover(self):
        w = self.window
        alice = self.book.save_scope("person", "Alice")
        self.book.save_scope("person", "Bob")
        w.select(alice, "home")
        self.app.processEvents()
        selector = w.findChild(Selector)
        click(selector)
        menu = selector.popup
        bob = menu.actions()[1]
        point = menu.actionGeometry(bob).center()
        if self.app.platformName() == "offscreen":
            event = QMouseEvent(QEvent.MouseMove, point, menu.mapToGlobal(point),
                                Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            self.app.sendEvent(menu, event)
        else:
            QTest.mouseMove(menu, point, 20)
            QTest.qWait(80)
        self.app.processEvents()
        self.assertEqual(menu.activeAction(), bob)
        color = menu.grab().toImage().pixelColor(point)
        self.assertEqual(color.name(), "#d3f1e7")
        self.assertEqual(w.scope, alice)
        menu.close()

    def test_cash_fifo_dialog(self):
        w = self.window
        bob = self.book.save_scope("person", "Bob")
        self.book.save_asset(bob, "cash", "2024-01-01", "600", "USD")
        alice = self.book.save_scope("person", "Alice")
        first = self.book.save_asset(alice, "cash", "2024-01-01", "150", "USD", name="Salaire")
        self.book.save_outflow(alice, first, "2024-01-02", amount="50")
        w.select(alice, "wallet")
        self.app.processEvents()
        w.sort_selector.setCurrentText("Date décroissante")
        self.app.processEvents()

        def income(form):
            self.assertTrue(form.cash_name.isVisible())
            form.cash_name.setText("Prime")
            form.day.setDate(QDate(2024, 1, 3))
            form.money.setText("200")

        self.dialog(w.new_asset, AssetForm, income)
        self.assertEqual(w.journal[0]["name"], "Prime")
        self.assertEqual(w.journal[0]["number"], 3)

        def spend(form):
            self.assertEqual(form.source.count(), 1)
            form.day.setDate(QDate(2024, 1, 4))
            form.money.setText("101")
            self.assertIn("−101,00", form.preview.text())
            self.assertFalse(any("N° 1 · 100,00" in x.text() for x in form.findChildren(QLabel)))
            self.assertFalse(form.description.text())
            form.description.setText("Courses")

        self.dialog(lambda: click(find(w, "Sortir")), OutflowForm, spend)
        self.assertEqual(len(w.journal), 4)
        self.assertEqual(w.journal[0]["name"], "Courses")
        self.assertEqual(w.origins[first]["balance"]["amount"], 0)
        self.assertEqual(w.journal[1]["balance"]["amount"], 199)
        self.assertEqual([op["number"] for op in w.journal], [4, 3, 2, 1])
        labels = [x.text() for x in w.rows[0][0].findChildren(QLabel)]
        self.assertIn("N° 4", labels)
        self.assertFalse(any("Depuis" in text for text in labels))
        self.assertFalse(any(x.text().startswith("Reste") for x in w.rows[1][0].findChildren(QLabel)))
        for term, expected in [
            ("n°2", [2]), ("N° 3", [3]), ("sortie n° 4", [4]), ("entrée n° 4", []),
            ("origine n°1", []), ("origine n° 3", []),
        ]:
            w.search.setText(term)
            self.assertEqual([b.property("number") for b, _, _ in w.rows if b.isVisible()], expected)
        w.search.setText("courses")
        self.assertEqual(sum(block.isVisible() for block, _, _ in w.rows), 1)
        self.assertFalse(any("Origine" in b.text() for b in w.rows[0][0].findChildren(QPushButton)))

        def rename(form):
            self.assertIn("n° 4", form.windowTitle())
            self.assertEqual(form.description.text(), "Courses")
            form.description.setText("Marché")

        self.dialog(lambda: click(find(w, "Modifier")), OutflowForm, rename)
        self.assertEqual(w.journal[0]["name"], "Marché")
        self.assertEqual(w.journal[0]["number"], 4)
        self.assertEqual(w.journal[1]["balance"]["amount"], 199)

    def test_number_search_is_exact_and_kept_when_reversing_dates(self):
        alice = self.book.save_scope("person", "Alice")
        first = self.book.save_asset(alice, "cash", "2026-03-01", "30", "USD")
        self.book.save_outflow(alice, first, "2026-04-04", amount="5")
        for day in range(1, 10):
            self.book.save_asset(alice, "cash", f"2026-01-{day:02}", "1", "USD")
        w = self.window
        w.select(alice, "wallet")
        self.app.processEvents()
        self.assertEqual(w.journal[0]["number"], 1)
        w.sort_selector.setCurrentText("Date décroissante")
        self.app.processEvents()
        self.assertEqual(w.journal[0]["number"], 11)
        w.sort_selector.setCurrentText("Date croissante")
        self.app.processEvents()
        self.assertEqual([r["number"] for r in w.journal], list(range(1, 12)))
        w.search.setText("N° 1")
        self.assertEqual([b.property("number") for b, _, _ in w.rows if b.isVisible()], [1])
        w.sort_selector.setCurrentText("Date décroissante")
        self.app.processEvents()
        self.assertEqual([r["number"] for r in w.journal], list(range(11, 0, -1)))
        self.assertEqual(w.search.text(), "N° 1")

    def test_new_operation_is_visible_at_the_end_of_the_journal(self):
        alice = self.book.save_scope("person", "Alice")
        for _ in range(10):
            self.book.save_asset(alice, "cash", "2024-01-01", "30", "USD")
        w = self.window
        w.select(alice, "wallet")
        self.app.processEvents()
        self.dialog(w.new_asset, AssetForm, lambda dlg: dlg.money.setText("40"))
        self.app.processEvents()
        self.assertEqual(w.journal[-1]["number"], 11)
        self.assertFalse(w.rows[-1][0].visibleRegion().isEmpty())
        self.dialog(lambda: click(find(w, "Nouvelle sortie")), OutflowForm, lambda dlg: dlg.money.setText("5"))
        self.app.processEvents()
        self.assertEqual(w.journal[-1]["number"], 12)
        self.assertFalse(w.rows[-1][0].visibleRegion().isEmpty())

    def test_export_from_filtered_private_view_and_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            book = Ledger(root / "active.sqlite3")
            alice = book.save_scope("person", "Alice")
            bob = book.save_scope("person", "Bob")
            book.save_asset(alice, "cash", "2026-03-04", "40.50", "USD", name="Salaire")
            book.save_asset(bob, "cash", "2026-03-05", "77", "USD", name="Prime")
            w = MainWindow(book)
            w.show()
            self.addCleanup(w.close)
            w.select(alice, "wallet")
            w.search.setText("introuvable")
            w.toggle_mask()
            self.app.processEvents()
            saved = root / "export.sqlite3"

            def export():
                dialog = self.app.activeModalWidget()
                if dialog.findChild(QCheckBox).isChecked():
                    click(find(dialog, "Exporter les données"))
                else:
                    dialog.reject()

            with patch("patrimoine.window.QFileDialog.getSaveFileName", return_value=(str(root / "export"), "")), \
                    patch("patrimoine.window.inform") as info:
                QTimer.singleShot(0, export)
                w.help()
                self.assertEqual(info.call_args.args[1], "Export terminé")
            self.assertTrue(saved.with_suffix(".ods").is_file())
            book.save_scope("person", "Après l’export")
            with patch("patrimoine.window.QFileDialog.getOpenFileName", return_value=(str(saved), "")), \
                    patch("patrimoine.window.inform") as info:
                QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
                w.import_backup()
                self.assertEqual(len(book.scopes()), 3)
                self.assertFalse((root / "sauvegardes").exists())
                self.dialog(w.import_backup, QDialog,
                            lambda dlg: self.assertEqual(dlg.submit.text(), "Remplacer les données"))
                self.assertEqual(info.call_args.args[1], "Import terminé")
            self.assertEqual(w.page, "home")
            self.assertEqual(w.scope, alice)
            self.assertTrue(w.hidden)
            self.assertEqual(book.scopes(), [alice, bob])
            self.assertEqual(book.assets(bob)[0]["name"], "Prime")
            self.assertEqual(book.assets(alice)[0]["day"], "2026-03-04")
            safe = list((root / "sauvegardes").glob("*.sqlite3"))
            self.assertEqual(len(safe), 1)
            old = read_backup(safe[0])
            self.assertEqual(len(old.scopes()), 3)
            old.close()
            w.close()

    def test_sheet_failure_keeps_native_backup_and_demo_never_restores(self):
        w = self.window
        w.toggle_demo()
        with tempfile.TemporaryDirectory() as directory:
            export = Path(directory) / "exemple.sqlite3"
            with patch("patrimoine.window.QFileDialog.getSaveFileName", return_value=(str(export), "")), \
                    patch("patrimoine.window.write_ods", side_effect=OSError("disque plein")), \
                    patch("patrimoine.window.inform") as info:
                w.backup()
                self.assertEqual(info.call_args.args[1], "Sauvegarde créée sans tableur")
            copy = read_backup(export)
            self.assertEqual(copy.scopes(), w.book.scopes())
            copy.close()
            with patch("patrimoine.window.QFileDialog.getOpenFileName") as choose:
                w.import_backup()
                choose.assert_not_called()
            self.assertEqual(self.book.scopes(), [])

    def test_create_rental_with_several_units_record_month_and_release(self):
        w = self.window
        a = self.book.save_scope("person", "Éloïse")
        self.book.save_asset(
            a, "property", "2021-12-01", "45000", "USD", name="AB", country="France",
            lots=[("Garage", 7), ("Appartement", 2)],
        )
        w.select(a, "home")
        QTest.keyClick(w, Qt.Key_5, Qt.ControlModifier)
        self.app.processEvents()
        self.assertEqual(w.page, "rent")
        self.assertEqual(w.rent_view.size, 9)
        self.assertEqual(w.view.horizontalScrollBar().maximum(), 0)
        errors = []
        steps = []

        def new(form):
            self.assertIsInstance(form, LeaseForm)
            form.tenant.setText("Léa Dumas")
            form.start.setDate(QDate(2023, 10, 10))
            form.net.setText("750,50")
            form.tax.setText("150,10")
            first = list(form.checks.values())[1][0]
            first.click()
            click(find(form, "Page suivante"))
            list(form.checks.values())[1][0].click()
            self.assertEqual(len(form.selected), 2)
            self.assertIn("900,60", form.ttc.text())
            form.submit.click()

        def payment(form):
            self.assertIsInstance(form, RentSheet)
            self.assertEqual(len(form.cells), 12)
            form.year.setValue(2023)
            self.assertFalse(form.cells[8][1].isEnabled())
            self.assertTrue(form.cells[9][1].isEnabled())
            form.cells[9][1].click()
            self.assertEqual(form.lease.payments, {"2023-10": None})

            def pay(dlg):
                dlg.day.setDate(QDate(2023, 11, 6))

            self.dialog(lambda: form.cells[9][2].click(), PaymentDate, pay)
            self.assertIn("06/11/2023", form.cells[9][2].text())
            form.next.click()
            self.assertEqual(form.year.value(), 2024)
            self.assertFalse(form.cells[9][1].isChecked())
            form.cells[0][1].click()
            form.prev.click()
            self.assertTrue(form.cells[9][1].isChecked())
            find(form, "Terminer").click()

        def release(form):
            self.assertIsInstance(form, ReleaseForm)
            form.end.setDate(QDate(2024, 2, 1))
            form.submit.click()

        def run():
            dlg = self.app.activeModalWidget()
            try:
                steps.pop(0)(dlg)
                self.assertFalse(dlg.isVisible(), dlg.error.text())
                if steps:
                    QTimer.singleShot(0, run)
            except Exception as exc:
                errors.append(exc)
                if dlg:
                    dlg.reject()

        steps.extend([new, payment, release])
        QTimer.singleShot(0, run)
        click(find(w, "Nouvelle location"))
        if errors:
            raise errors[0]
        self.assertEqual(steps, [])
        self.assertEqual(w.rent_mode, "history")
        lease = w.rent_view.past[0]
        self.assertEqual(lease.tenant, "Léa Dumas")
        self.assertEqual(lease.payments, {"2023-10": "2023-11-06", "2024-01": None})
        self.assertEqual([u.kind for u in lease.units], ["Garage", "Appartement"])
        self.assertEqual(len(self.book.assets(a)), 1)
        self.assertFalse(self.book.assets(a)[0]["outflows"])
        self.assertTrue(all(not b.occupied for b in w.rent_view.blocks))

    def test_cancel_then_delete_from_history(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "rent")
        w.rent_view.show_tab("history")
        record = w.rent_view.past[0]
        before = w.book.assets(w.scope)
        sheet = RentSheet(w, record)
        sheet.show()
        self.app.processEvents()
        remove = find(sheet, "Supprimer la location")
        QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
        click(remove)
        self.assertTrue(sheet.isVisible())
        self.assertEqual(w.rent_view.lookup(record.id), record)
        self.dialog(lambda: click(remove), Dialog, lambda dlg: self.assertEqual(dlg.submit.text(), "Supprimer"))
        self.assertFalse(sheet.isVisible())
        self.assertIsNone(w.rent_view.lookup(record.id))
        self.assertEqual(w.book.assets(w.scope), before)

    def test_rentals_read_only_group_mask_and_year_boundaries(self):
        w = self.window
        w.toggle_demo()
        self.app.processEvents()
        click(find(w, "Loyers"))
        self.assertTrue(w.group)
        w.toggle_mask()
        self.app.processEvents()
        self.assertFalse(any(b.isVisible() and b.text().strip() == "Nouvelle location"
                             for b in w.findChildren(QPushButton)))
        record = next(r for r in w.rent_view.records if r.tenant == "Noé Leroy")
        sheet = RentSheet(w, record, 2025)
        sheet.show()
        self.app.processEvents()
        self.assertFalse(any(b.text().strip() == "Supprimer la location" for b in sheet.findChildren(QPushButton)))
        self.assertTrue(all(not check.isEnabled() for _, check, _, _ in sheet.cells))
        self.assertFalse(sheet.prev.isEnabled())
        self.assertTrue(sheet.next.isEnabled())
        sheet.next.click()
        self.assertEqual(sheet.year.value(), 2026)
        self.assertFalse(sheet.next.isEnabled())
        self.assertEqual(sheet.cells[2][3].text(), "Hors location")
        self.assertEqual(sum(MASK in field.text() for field in sheet.findChildren(QLabel)), 3)
        sheet.reject()
        w.select(w.book.scopes()[0], "rent")
        for width in (820, 1024, 1200):
            w.resize(width, 620)
            self.app.processEvents()
            self.assertEqual(w.view.horizontalScrollBar().maximum(), 0)
            for name in ("Entrées et Sorties", "Profils et groupes", "Loyers"):
                button = find(w, name)
                self.assertGreaterEqual(button.width(), button.sizeHint().width())

    def test_export_rents_button_works_for_a_single_profile(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "rent")
        self.app.processEvents()
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "locations"
            with patch("patrimoine.rent_ui.QFileDialog.getSaveFileName", return_value=(str(dest), "")), \
                    patch("patrimoine.rent_ui.inform") as info:
                click(find(w, "Exporter les loyers"))
                self.assertEqual(info.call_args.args[1], "Loyers exportés")
                self.assertTrue(dest.with_suffix(".ods").exists())
                click(find(w, "Exporter les loyers"))
                self.assertEqual(info.call_args.args[1], "Nom déjà utilisé")

    def test_rental_form_disables_overlap_and_preserves_selection(self):
        w = self.window
        w.toggle_demo()
        w.select(w.book.scopes()[0], "rent")
        page = w.rent_view
        form = LeaseForm(w, page.blocks, page.records)
        form.show()
        form.start.setDate(QDate(2026, 9, 15))
        self.app.processEvents()
        first = list(form.checks.values())[0][0]
        self.assertFalse(first.isEnabled())
        form.start.setDate(QDate(2026, 9, 1))
        form.limited.setChecked(True)
        form.end.setDate(QDate(2026, 9, 10))
        self.assertTrue(first.isEnabled())
        first.click()
        click(find(form, "Page suivante"))
        click(find(form, "Page précédente"))
        self.assertTrue(list(form.checks.values())[0][0].isChecked())
        form.reject()


    def test_reopen_on_home(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "base.sqlite3"
            book = Ledger(path)
            book.save_scope("person", "Alice")
            bob = book.save_scope("person", "Bob")
            w = MainWindow(book)
            w.select(bob, "currency")
            w.close()
            restored = MainWindow(Ledger(path))
            self.assertEqual(restored.scope, bob)
            self.assertEqual(restored.page, "home")
            restored.close()


if __name__ == "__main__":
    unittest.main()
