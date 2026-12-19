"""Produire les captures du guide à partir des données fictives en mémoire."""

from pathlib import Path

from PyQt5.QtCore import QDate, QPoint, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QFrame

from patrimoine.__main__ import application
from patrimoine.example import example
from patrimoine.forms import AssetForm, OutflowForm
from patrimoine.rent_ui import LeaseForm, RentSheet, SerialForm
from patrimoine.widgets import Selector
from patrimoine.window import MainWindow


def main():
    docs = Path(__file__).resolve().parents[1] / "docs"
    docs.mkdir(exist_ok=True)
    app = application(["patrimoine"])
    book = example(with_outflows=True)
    alice = book.scopes()[0]
    window = MainWindow(book)

    def capture(widget, name):
        app.processEvents()
        QTest.qWait(70)
        if not widget.grab().save(str(docs / (name + ".png"))):
            raise OSError(name)

    window.resize(1200, 1165)
    window.show()
    QTest.mouseMove(window, QPoint(10, 10))
    capture(window, "accueil")
    storage = next(frame for frame in window.findChildren(QFrame) if frame.accessibleName() == "Lieux de stockage")
    capture(storage, "stockage")
    selector = window.findChild(Selector)
    QTest.mouseClick(selector, Qt.LeftButton)
    menu = selector.popup
    QTest.mouseMove(menu, menu.actionGeometry(menu.actions()[1]).center(), 20)
    capture(menu, "profils")
    menu.close()

    window.show_history()
    window.history.set_span(5)
    window.history.year.setValue(min(2026, window.history.today.year))
    window.history.plot.select(3)
    capture(window.history, "evolution")

    window.resize(1200, 900)
    window.select(alice, "rent")
    window.rent_view.show_tab("units")
    capture(window, "biens")
    page = window.rent_view
    form = SerialForm(window, page.partial)
    form.numbers.setText("1, 3")
    form.show()
    form.submit.setFocus()
    capture(form, "numeros")
    form.reject()
    lease = next(r for r in page.records if r.tenant == "Camille Durand")
    form = RentSheet(window, lease, 2026)
    form.show()
    app.processEvents()
    form.scroller.setFixedHeight(form.scroller.height() + form.scroller.verticalScrollBar().maximum())
    form.adjustSize()
    capture(form, "loyers")
    form.reject()
    form = LeaseForm(window, page.blocks, page.records)
    form.start.setDate(QDate(2026, 12, 16))
    form.tenant.setText("Jules Garnier")
    form.net.setText("120")
    form.tax.setText("24")
    for check, _, _ in list(form.checks.values())[1:3]:
        check.click()
    form.show()
    app.processEvents()
    form.submit.setFocus()
    form.tenant.deselect()
    form.scroller.setFixedHeight(form.scroller.height() + form.scroller.verticalScrollBar().maximum())
    form.adjustSize()
    capture(form, "location")
    form.reject()

    window.select(alice, "wallet")
    capture(window, "mouvements")
    entries = {item["name"]: item for item in book.assets(alice)}
    form = AssetForm(window, book, alice, entries["Résidence du Parc"])
    form.show()
    app.processEvents()
    form.submit.setFocus()
    form.name.deselect()
    capture(form, "immobilier")
    form.reject()
    form = OutflowForm(window, book, alice, [entries["AB"]])
    form.show()
    form.day.setDate(QDate(2026, 6, 2))
    form.counts["Garage"].setValue(1)
    capture(form, "sortie")
    form.reject()

    who = book.save_scope("person", "Camille")
    bank = next(key for key, name in book.storage_places().items() if name == "Banque HSBC")
    first = book.save_asset(who, "cash", "2026-12-01", "150", "USD", name="Salaire", storage_id=bank)
    book.save_outflow(who, first, "2026-12-06", amount="50", description="Courses")
    second = book.save_asset(who, "cash", "2026-12-10", "200", "USD", name="Prime", storage_id=bank)
    form = OutflowForm(window, book, who, book.assets(who))
    form.show()
    form.day.setDate(QDate(2026, 12, 15))
    form.money.setText("101")
    form.description.setText("Électricité")
    form.submit.setFocus()
    capture(form, "numeraire")
    form.reject()
    book.save_outflow(who, second, "2026-12-15", amount="101", description="Électricité")
    window.resize(1200, 740)
    window.select(who, "wallet")
    capture(window, "soldes")
    form = AssetForm(window, book, who, kind="property")
    form.show()
    form.day.setDate(QDate(2026, 12, 15))
    capture(form, "exemples")
    form.reject()
    window.close()


if __name__ == "__main__":
    main()
