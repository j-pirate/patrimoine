"""Numérotation par profil, répartition FIFO et migration."""

import sqlite3
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimoine.ledger import Ledger, summarize
from patrimoine.movements import cash_limit, movements


class CashFlow(unittest.TestCase):
    def setUp(self):
        self.book = Ledger()
        self.addCleanup(self.book.close)
        self.alice = self.book.save_scope("person", "Alice")
        self.bob = self.book.save_scope("person", "Bob")
        self.both = self.book.save_scope("group", "Duo", [self.alice.id, self.bob.id])
        self.book.save_currency("EUR", "Euro", "€", "1.1")

    def credit(self, value, day="2026-01-01", code="USD", who=None, **kw):
        return self.book.save_asset(who or self.alice, "cash", day, value, code, **kw)

    def spend(self, source, value, day="2026-01-03", **kw):
        return self.book.save_outflow(self.alice, source, day, amount=value, **kw)

    def get(self, key, who=None):
        return self.book.assets(who or self.alice, key)[0]

    def balance(self, key):
        return self.get(key)["balance"]["amount"]

    def test_chronological_numbers_are_per_person(self):
        a = self.credit("3")
        b = self.credit("5", who=self.bob)
        c = self.credit("7", day="2025-01-01")
        self.assertEqual(self.get(a)["number"], 2)
        self.assertEqual(self.get(b, self.bob)["number"], 1)
        self.assertEqual(self.get(c)["number"], 1)
        self.book.delete_asset(self.alice, c)
        self.assertEqual(self.get(a)["number"], 1)
        new = self.book.save_asset(self.alice, "metal", "2024-12-01", "30", "EUR",
                                   name="Or", unit="g", quantity="1")
        self.assertEqual(self.get(new)["number"], 1)
        self.assertEqual(self.get(a)["number"], 2)

    def test_fifo_single_debit_and_names(self):
        a = self.credit("150", name="Salaire")
        self.spend(a, "50", day="2026-01-01")
        c = self.credit("200", day="2026-01-02", name="Prime")
        self.assertEqual(self.balance(a), 100)
        d = self.spend(c, "100", description="Courses")
        self.assertEqual((self.balance(a), self.balance(c)), (0, 200))
        self.spend(a, "101", key=d, description="Courses du mois")
        self.assertEqual((self.balance(a), self.balance(c)), (0, 199))
        entries = self.book.assets(self.alice)
        journal = movements(entries)
        self.assertEqual(len(journal), 4)
        debit = journal[0]
        self.assertEqual(debit["outflow_id"], d)
        self.assertEqual(debit["name"], "Courses du mois")
        self.assertEqual(debit["amount"], 101)
        self.assertEqual([row["number"] for row in journal], [4, 3, 2, 1])
        self.assertEqual(debit["allocations"], ((a, 1, 100), (c, 3, 1)))
        self.assertEqual(summarize(entries, self.book.currencies()).total, 199)
        self.credit("150", key=a, name="Paie")
        self.assertEqual(self.get(a)["name"], "Paie")
        self.book.delete_outflow(self.alice, a, d)
        self.assertEqual((self.balance(a), self.balance(c)), (100, 200))

    def test_scoped_by_person_currency_and_day(self):
        x = self.credit("900", who=self.bob)
        y = self.credit("500", code="EUR")
        a = self.credit("20", day="2026-01-02")
        b = self.credit("10")
        self.spend(a, "15")
        self.assertEqual((self.balance(a), self.balance(b)), (15, 0))
        self.assertEqual(self.balance(y), 500)
        self.assertEqual(self.get(x, self.bob)["balance"]["amount"], 900)
        with self.assertRaises(ValueError):
            self.spend(a, "11", day="2026-01-01")
        with self.assertRaises(ValueError):
            self.spend(a, "15.01")
        with self.assertRaises(ValueError):
            self.book.save_outflow(self.both, a, "2026-04-04", amount="2")
        self.assertEqual(summarize(self.book.assets(self.both), self.book.currencies()).total, 1465)

    def test_replay_backdated_and_reservations(self):
        a = self.credit("100", day="2026-01-02")
        b = self.credit("50", day="2026-01-04")
        self.spend(a, "95")
        pool = self.book.assets(self.alice)
        self.assertEqual(cash_limit(pool, "2026-01-02"), 5)
        self.assertEqual(cash_limit(pool, "2026-01-04"), 55)
        with self.assertRaises(ValueError):
            self.spend(a, "6", day="2026-01-02")
        with self.assertRaises(ValueError):
            self.credit("90", day="2026-01-02", key=a)
        self.assertEqual(self.get(a)["amount"], 100)
        c = self.credit("95", day="2025-12-01")
        self.assertEqual((self.balance(a), self.balance(b), self.balance(c)), (100, 50, 0))
        self.book.delete_asset(self.alice, a)
        self.assertEqual(len(movements(self.book.assets(self.alice))), 3)

    def test_decimal_and_ties(self):
        ids = [self.credit("0.1") for _ in range(3)]
        self.spend(ids[-1], "0,21")
        self.assertEqual([self.balance(x) for x in ids], [0, 0, Decimal("0.09")])
        self.spend(ids[-1], "0,09")
        latest = movements(self.book.assets(self.alice))[0]
        self.assertEqual(latest["allocations"], ((ids[2], 3, Decimal("0.09")),))

    def test_edit_moves_the_first_source_then_delete_replays_the_rest(self):
        a = self.credit("100")
        c = self.credit("60")
        first = self.spend(c, "100", day="2026-01-02")
        second = self.spend(c, "50", description="Loyer")
        self.assertEqual(self.get(c)["outflows"][0]["id"], second)
        self.spend(a, "80", day="2026-01-02", key=first)
        row = movements(self.book.assets(self.alice))[0]
        self.assertEqual(row["allocations"], ((a, 1, 20), (c, 2, 30)))
        self.assertEqual(row["name"], "Loyer")
        with self.assertRaises(ValueError):
            self.book.delete_asset(self.alice, c)
        self.book.delete_outflow(self.alice, a, first)
        self.assertEqual((self.balance(a), self.balance(c)), (50, 60))
        self.book.delete_outflow(self.alice, a, second)
        self.assertEqual((self.balance(a), self.balance(c)), (100, 60))

    def test_legacy_replay_and_roundtrip(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.sqlite3"
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE person(id INTEGER PRIMARY KEY, name TEXT, folded TEXT);
                INSERT INTO person VALUES(1,'Alice','alice'), (2,'Bob','bob');
                CREATE TABLE asset(id INTEGER PRIMARY KEY, person INTEGER, kind TEXT, name TEXT,
                    day TEXT, amount TEXT, code TEXT, quantity TEXT, unit TEXT, country TEXT, lots TEXT);
                CREATE TABLE outflow(id INTEGER PRIMARY KEY, asset_id INTEGER, day TEXT, amount TEXT,
                    quantity TEXT, lots TEXT);
                INSERT INTO asset VALUES (3,1,'cash','','2026-01-01','150','USD',NULL,NULL,NULL,NULL),
                    (7,2,'cash','','2026-01-02','20','USD',NULL,NULL,NULL,NULL),
                    (12,1,'cash','','2026-01-02','200','USD',NULL,NULL,NULL,NULL);
                INSERT INTO outflow VALUES(4,3,'2026-01-01','50',NULL,NULL),
                    (8,12,'2026-01-03','101',NULL,NULL);
                PRAGMA user_version=2;
            """)
            db.close()
            migrated = Ledger(path)
            rows = migrated.assets(self.alice)
            self.assertEqual([r["number"] for r in rows], [3, 1])
            self.assertEqual([r["number"] for r in movements(rows)], [4, 3, 2, 1])
            self.assertEqual([r["balance"]["amount"] for r in rows], [199, 0])
            self.assertEqual(migrated.assets(self.bob)[0]["number"], 1)
            migrated.save_outflow(self.alice, 3, "2026-01-03", amount="101", key=8, description="Loyer")
            migrated.close()
            again = Ledger(path)
            self.assertEqual(movements(again.assets(self.alice))[0]["name"], "Loyer")
            self.assertEqual(again.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            again.close()
