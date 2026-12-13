"""Parcours Qt sans écran ni données personnelles."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QDate, Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton

from patrimoine.__main__ import application
from patrimoine.forms import AssetForm, CurrencyForm, ScopeForm
from patrimoine.ledger import Ledger, summarize
from patrimoine.widgets import MASK, Banner, Diagram, Selector
from patrimoine.window import MainWindow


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
        self.assertEqual(len(w.items), 5)
        QTest.keyClick(w, Qt.Key_H, Qt.ControlModifier)
        self.app.processEvents()
        self.assertEqual(w.findChild(Banner).total, MASK)
        self.assertTrue(all(d.value == MASK for d in w.findChildren(Diagram)))
        click(find(w, "Quitter l’exemple"))
        self.assertFalse(w.demo)
        self.assertEqual(w.book.scopes(), [])
        self.assertEqual(list(w.book.currencies()), ["USD"])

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
