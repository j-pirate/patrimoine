"""Lieux de stockage, répartition du numéraire et compatibilité des sauvegardes."""

import sqlite3
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimoine.ledger import Ledger, summarize
from patrimoine.movements import movements
from patrimoine.spreadsheet import workbook
from patrimoine.storage import stored_assets
from patrimoine.transfer import read_backup, restore, revision


class Storage(unittest.TestCase):
    def setUp(self):
        self.book = Ledger()
        self.addCleanup(self.book.close)
        self.alice = self.book.save_scope("person", "Alice")
        self.bob = self.book.save_scope("person", "Bob")
        self.duo = self.book.save_scope("group", "Duo", (self.alice.id, self.bob.id))
        self.bank = self.book.save_storage("Banque HSBC")
        self.safe = self.book.save_storage("Coffre-fort maison")

    def cash(self, amount, day="2026-01-01", place=None, who=None, key=None):
        return self.book.save_asset(
            who or self.alice, "cash", day, amount, "USD", storage_id=place, key=key
        )

    def test_fifo_by_person_currency_and_place(self):
        self.cash("1000", place=self.safe)
        self.cash("2000")
        self.cash("3000", who=self.bob, place=self.bank)
        first = self.cash("120", "2026-01-02", self.bank)
        second = self.cash("50", "2026-02-01", self.bank)
        self.book.save_currency("EUR", "Euro", "€", "1.1")
        self.book.save_asset(self.alice, "cash", "2025-01-01", "400", "EUR", storage_id=self.bank)
        with self.assertRaisesRegex(ValueError, "Solde insuffisant"):
            self.book.save_outflow(self.alice, second, "2026-02-03", amount="171")
        with self.assertRaisesRegex(ValueError, "Solde insuffisant"):
            self.book.save_outflow(self.alice, second, "2026-01-12", amount="121")
        key = self.book.save_outflow(self.alice, second, "2026-02-03", amount="140")
        debit = next(r for r in movements(self.book.assets(self.alice)) if r["outflow_id"] == key)
        self.assertEqual([(k, v) for k, _, v in debit["allocations"]], [(first, 120), (second, 20)])
        self.assertEqual(debit["storage_name"], "Banque HSBC")
        places = {
            s["name"]: {x["code"]: x["amount"] for x in s["assets"]}
            for s in stored_assets(self.book.assets(self.duo))
        }
        self.assertEqual(
            places,
            {
                "Banque HSBC": {"EUR": 400, "USD": 3030},
                "Coffre-fort maison": {"USD": 1000},
                "Sans lieu": {"USD": 2000},
            },
        )

    def test_assign_existing_cash_and_protect_shared_debits(self):
        key = self.cash("100")
        self.book.save_outflow(self.alice, key, "2026-02-03", amount="15")
        self.cash("100", place=self.bank, key=key)
        journal = movements(self.book.assets(self.alice))
        self.assertEqual([r["storage_id"] for r in journal], [self.bank, self.bank])
        self.assertEqual(journal[1]["balance"]["amount"], 85)
        extra = self.cash("20", "2026-02-01", self.bank)
        self.book.save_outflow(self.alice, extra, "2026-02-04", amount="100")
        old = self.book.assets(self.alice)
        with self.assertRaisesRegex(ValueError, "plusieurs entrées"):
            self.cash("20", "2026-02-01", self.safe, key=extra)
        self.assertEqual(self.book.assets(self.alice), old)

    def test_metal_quantity_valuation_and_storage_management(self):
        gold = self.book.save_asset(
            self.alice,
            "metal",
            "2024-01-01",
            "5000",
            "USD",
            name="Or",
            quantity="200",
            unit="g",
            storage_id=self.safe,
        )
        self.book.save_outflow(self.alice, gold, "2026-06-01", quantity="50")
        self.book.save_asset(
            self.bob,
            "metal",
            "2025-02-01",
            "50",
            "USD",
            name="OR",
            quantity="3",
            unit="g",
            storage_id=self.safe,
        )
        self.book.save_asset(
            self.bob,
            "metal",
            "2025-03-01",
            "30",
            "USD",
            name="Or",
            quantity="0.05",
            unit="kg",
            storage_id=self.safe,
        )
        self.book.save_storage("Coffre partagé", self.safe)
        places = stored_assets(self.book.assets(self.duo))
        self.assertEqual([place["name"] for place in places], ["Coffre partagé"])
        values = {row["unit"]: (row["quantity"], row["amount"]) for row in places[0]["assets"]}
        self.assertEqual(values, {"g": (153, 3800), "kg": (Decimal("0.05"), 30)})
        with self.assertRaisesRegex(ValueError, "déjà"):
            self.book.save_storage(" coffre   PARTAGÉ ")
        with self.assertRaisesRegex(ValueError, "utilisé"):
            self.book.delete_storage(self.safe)
        self.book.delete_storage(self.bank)
        self.assertNotIn(self.bank, self.book.storage_places())
        with self.assertRaisesRegex(ValueError, "valide"):
            self.cash("20", place=self.bank)
        with self.assertRaisesRegex(ValueError, "valide"):
            self.book.save_asset(
                self.alice,
                "property",
                "2025-01-01",
                "100",
                "USD",
                name="Garage",
                country="France",
                lots=[("Garage", 1)],
                storage_id=self.safe,
            )

    def test_backup_restore_and_spreadsheet_include_places(self):
        key = self.cash("100", place=self.bank)
        self.book.save_outflow(self.alice, key, "2026-02-03", amount="15", description="Marché")
        report = workbook(self.book)
        self.assertEqual(report["Lieux de stockage"], [("Banque HSBC",), ("Coffre-fort maison",)])
        self.assertEqual([r[-1] for r in report["Journal"]], ["Banque HSBC"] * 2)
        self.assertIn(
            ("Groupe", "Duo", "Banque HSBC", "Numéraire", 85, "USD", None, None),
            report["Patrimoine par lieu"],
        )
        self.assertEqual(report["Origines"], [])
        self.assertEqual(report["Soldes"], [])
        with TemporaryDirectory() as folder, closing(Ledger(Path(folder) / "données.sqlite3")) as live:
            live.save_storage("Ancien lieu")
            file = Path(folder) / "sauvegarde.sqlite3"
            self.book.backup(file)
            with closing(read_backup(file, live)) as staged:
                safety = restore(live, staged, revision(live))
            self.assertEqual(workbook(live), report)
            with closing(read_backup(safety)) as before:
                self.assertEqual(list(before.storage_places().values()), ["Ancien lieu"])

    def test_registered_name_cannot_be_confused_with_the_default_in_the_report(self):
        named = self.book.save_storage("Sans lieu")
        # Ce nom existe légalement aussi, y compris dans une sauvegarde antérieure.
        other = self.book.save_storage("Sans lieu (lieu enregistré)")
        self.cash("10")
        self.cash("80", place=named)
        self.cash("20", place=other)
        places = stored_assets(self.book.assets(self.alice))
        labels = {p["name"]: p["assets"][0]["amount"] for p in places}
        self.assertEqual(labels["Sans lieu"], 10)
        self.assertEqual(labels["Sans lieu (lieu enregistré)"], 80)
        self.assertEqual(len(labels), 3)
        report = workbook(self.book)
        self.assertEqual({r[-1] for r in report["Journal"]}, set(labels))
        self.assertIn(("Sans lieu",), report["Lieux de stockage"])

    def test_v6_files_keep_cash_history_on_import_and_upgrade(self):
        with TemporaryDirectory() as folder, closing(Ledger()) as legacy:
            alice = legacy.save_scope("person", "Alice")
            first = legacy.save_asset(alice, "cash", "2024-01-01", "120", "USD")
            legacy.save_asset(alice, "cash", "2025-01-01", "50", "USD")
            legacy.save_outflow(alice, first, "2026-02-03", amount="140")
            file = Path(folder) / "1.2.sqlite3"
            legacy.backup(file)
            with closing(sqlite3.connect(file)) as db, db:
                db.execute("ALTER TABLE asset DROP COLUMN storage_id")
                db.execute("DROP TABLE storage")
                db.execute("PRAGMA user_version=6")
            old = file.read_bytes()
            with closing(read_backup(file)) as staged:
                self.assertEqual(staged.assets(alice), legacy.assets(alice))
                self.assertFalse(staged.storage_places())
            self.assertEqual(file.read_bytes(), old)
            with closing(Ledger(file)) as upgraded:
                self.assertEqual(upgraded.assets(alice), legacy.assets(alice))
                self.assertEqual(summarize(upgraded.assets(alice), upgraded.currencies()).total, 30)
                self.assertEqual(upgraded.db.execute("PRAGMA foreign_key_check").fetchall(), [])
