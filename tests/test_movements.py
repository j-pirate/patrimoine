"""Historique lié, contrôle des soldes et conservation des données."""

import sqlite3
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimoine.ledger import SCHEMA_VERSION, Ledger, summarize
from patrimoine.movements import available, movements


class Outflows(unittest.TestCase):
    def setUp(self):
        self.book = Ledger()
        self.addCleanup(self.book.close)
        self.alice = self.book.save_scope("person", "Alice")
        self.bob = self.book.save_scope("person", "Bob")
        self.family = self.book.save_scope("group", "Famille", [self.alice.id, self.bob.id])
        self.book.save_currency("EUR", "Euro", "€", "1.10")

    def total(self, scope=None):
        return summarize(self.book.assets(scope or self.alice), self.book.currencies())

    def item(self, key):
        return self.book.assets(self.alice, key)[0]

    def property(self, key=None, **changes):
        details = dict(
            kind="property",
            name="AB",
            country="France",
            amount="30000",
            code="EUR",
            lots=[("Garage", 3)],
            day="2025-01-06",
        )
        return self.book.save_asset(self.alice, key=key, **(details | changes))

    def remove(self, item, day="2026-03-24", **fields):
        return self.book.save_outflow(self.alice, item, day, **fields)

    def test_only_the_linked_lot_can_be_used(self):
        key = self.property()
        elsewhere = self.property(country="Émirats arabes unis", amount="50000", lots=[("Garage", 5)])
        self.remove(key, lots=[("Garage", 1)])
        self.assertEqual(self.item(key)["balance"]["lots"], [("Garage", 2)])
        for lots in [
            [("Garage", 3)],
            [("Garage", 5)],
            [("Appartement", 1)],
            [("Garage", -1)],
            [("Garage", 1.5)],
            [("Garage", 1), ("Garage", 2)],
            [],
        ]:
            with self.subTest(lots=lots), self.assertRaises(ValueError):
                self.remove(key, lots=lots)
        self.remove(key, lots=[("Garage", 2)])
        self.assertFalse(available(self.item(key)))
        self.assertEqual(self.item(elsewhere)["balance"]["lots"], [("Garage", 5)])
        self.assertEqual(self.total().total, 55000)
        with self.assertRaises(ValueError):
            self.remove(key, lots=[("Garage", 1)])

    def test_mixed_purchase(self):
        key = self.property(lots=[("Garage", 4), ("Appartement", 3)], amount="370000")
        with self.assertRaises(ValueError):
            self.remove(key, lots=[("Garage", 1)])
        self.remove(key, lots=[("Garage", 1)], amount="10000")
        self.remove(key, lots=[("Garage", 2), ("Appartement", 2)], amount="220000")
        self.assertEqual(self.item(key)["balance"]["amount"], 140000)
        for lots, value in [([("Appartement", 2)], "1"), ([("Garage", 1)], "141000")]:
            with self.assertRaises(ValueError):
                self.remove(key, lots=lots, amount=value)
        self.remove(key, lots=[("Garage", 1), ("Appartement", 1)])
        self.assertEqual(self.total().total, 0)
        self.assertFalse(self.total().by_kind)
        self.assertEqual(self.item(key)["outflows"][-1]["amount"], 140000)

    def test_cash_profiles_and_groups(self):
        key = self.book.save_asset(self.alice, "cash", "2025-07-01", "800", "EUR")
        self.book.save_asset(self.bob, "cash", "2025-07-01", "1000", "EUR")
        out = self.remove(key, amount="500")
        self.assertEqual(self.total().balances["EUR"], 300)
        self.assertEqual(self.total(self.bob).total, 1100)
        self.assertEqual(self.total(self.family).total, 1430)
        with self.assertRaises(ValueError):
            self.remove(key, amount="300.01")
        for who in [self.bob, self.family, None]:
            with self.subTest(who=who):
                with self.assertRaises(ValueError):
                    self.book.save_outflow(who, key, "2026-03-24", amount="1")
                with self.assertRaises(ValueError):
                    self.book.delete_outflow(who, key, out)
        self.remove(key, amount="750", key=out)
        self.assertEqual(self.total().total, 55)
        self.book.delete_outflow(self.alice, key, out)
        self.assertEqual(self.total().total, 880)

    def test_dates_and_sorting(self):
        key = self.property()
        first = self.remove(key, day="2025-08-03", lots=[("Garage", 1)])
        self.remove(key, day="2025-01-06", lots=[("Garage", 1)])
        for day in ("2024-12-10", "2025-02-29", "", None):
            with self.assertRaises(ValueError):
                self.remove(key, day=day, lots=[("Garage", 1)])
        with self.assertRaises(ValueError):
            self.remove(key, day="2024-12-31", lots=[("Garage", 1)], key=first)
        self.remove(key, day="2025-06-03", lots=[("Garage", 1)], key=first)
        asc = movements(self.book.assets(self.alice), ascending=True)
        self.assertEqual([x["day"] for x in asc], ["2025-01-06", "2025-01-06", "2025-06-03"])
        self.assertIsNone(asc[0]["outflow_id"])
        self.assertEqual(list(reversed(asc)), movements(self.book.assets(self.alice)))

    def test_parent_and_outflow_edits_are_atomic(self):
        key = self.property()
        out = self.remove(key, lots=[("Garage", 1)])
        self.remove(key, lots=[("Garage", 1)])
        before = self.item(key)
        for changes in [
            dict(lots=[("Garage", 1)]),
            dict(name="Autre"),
            dict(country="Dubaï"),
            dict(lots=[("Maison", 3)]),
            dict(day="2026-03-25"),
            dict(code="USD"),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.property(key, **changes)
            self.assertEqual(self.item(key), before)
        with self.assertRaises(ValueError):
            self.book.delete_asset(self.alice, key)
        with self.assertRaises(ValueError):
            self.remove(key, lots=[("Garage", 3)], key=out)
        other = self.property()
        with self.assertRaises(ValueError):
            self.remove(other, lots=[("Garage", 1)], key=out)
        with self.assertRaises(ValueError):
            self.book.delete_outflow(self.alice, other, out)
        self.property(key, day="2024-01-01", amount="36000")
        self.assertEqual(self.item(key)["balance"]["amount"], 12000)

    def test_precise_weights_and_rounding(self):
        key = self.book.save_asset(
            self.alice,
            "metal",
            "2025-01-01",
            "100",
            "USD",
            quantity="0.00000003",
            unit="unité",
            name="Bitcoin",
        )
        for quantity in ["0", "-1", "0,00000004"]:
            with self.assertRaises(ValueError):
                self.remove(key, quantity=quantity)
        for _ in range(3):
            self.remove(key, quantity="0,00000001")
        self.assertEqual(
            [x["amount"] for x in self.item(key)["outflows"]],
            list(map(Decimal, ["33.33", "33.34", "33.33"])),
        )
        self.assertEqual(self.total().total, 0)
        self.assertEqual(self.item(key)["balance"]["quantity"], 0)
        self.book.delete_outflow(self.alice, key, self.item(key)["outflows"][0]["id"])
        self.assertEqual(self.item(key)["balance"]["quantity"], Decimal("0.00000001"))
        self.assertEqual(self.total().total, Decimal("33.33"))

    def test_depleted_currency_does_not_require_a_rate(self):
        self.book.save_currency("JPY", "Yen", "¥")
        key = self.book.save_asset(self.alice, "cash", "2025-01-01", "500", "JPY")
        self.assertIsNone(self.total().total)
        self.remove(key, amount="500")
        self.assertEqual(self.total().total, 0)
        self.assertEqual(self.total().missing, ())

    def test_disk_migration_backup_and_second_window(self):
        key = self.property()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "ancien.sqlite3"
            self.book.backup(path)
            old = sqlite3.connect(path)
            old.executescript(
                "DROP TABLE outflow; ALTER TABLE asset DROP COLUMN storage_id; "
                "DROP TABLE storage; PRAGMA user_version=1;"
            )
            old.close()
            one = Ledger(path)
            two = Ledger(path)
            self.assertEqual(one.assets(self.alice), self.book.assets(self.alice))
            self.assertEqual(two.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertTrue(available(two.assets(self.alice)[0]))
            one.save_outflow(self.alice, key, "2025-02-01", lots=[("Garage", 2)])
            with self.assertRaises(ValueError):
                two.save_outflow(self.alice, key, "2025-02-01", lots=[("Garage", 2)])
            backup = Path(folder) / "copie.sqlite3"
            two.backup(backup)
            restored = Ledger(backup)
            self.assertEqual(restored.assets(self.family), one.assets(self.family))
            self.assertEqual(restored.db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(restored.assets(self.family)[0]["balance"]["amount"], 10000)
            restored.close()
            two.close()
            one.close()
