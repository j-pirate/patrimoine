"""Numérotation chronologique par profil et suivi des entrées d’origine."""

import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimoine.ledger import Ledger
from patrimoine.movements import movements, preview_cash


def journal(book, profile):
    return movements(book.assets(profile), ascending=True)


class Numbers(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "base.sqlite3"
        self.book = self.open_book()
        self.alice = self.book.save_scope("person", "Alice")
        self.bob = self.book.save_scope("person", "Bob")

    def open_book(self):
        book = Ledger(self.path)
        self.addCleanup(book.close)
        return book

    def test_february_2_precedes_february_3_even_when_added_later(self):
        a, b = self.alice, self.bob
        book = self.book
        first = book.save_asset(a, "cash", "2026-02-03", "150", "USD", name="A")
        self.assertEqual(journal(book, a)[0]["number"], 1)
        book.save_asset(b, "cash", "2025-01-01", "30", "USD")
        second = book.save_asset(a, "cash", "2026-02-02", "10", "USD", name="B")
        self.assertEqual([(r["name"], r["number"]) for r in journal(book, a)], [("B", 1), ("A", 2)])
        self.assertEqual(book.assets(a, first)[0]["number"], 2)
        debit = book.save_outflow(a, second, "2026-02-04", amount="20")
        self.assertEqual(journal(book, a)[-1]["allocations"], ((second, 1, 10), (first, 2, 10)))
        book.save_outflow(a, second, "2026-02-02", amount="5", key=debit)
        rows = journal(book, a)
        self.assertEqual([r["number"] for r in rows], [1, 2, 3])
        self.assertEqual(rows[1]["outflow_id"], debit)
        self.assertEqual(rows[1]["allocations"], ((second, 1, 5),))
        book.delete_outflow(a, second, debit)
        self.assertEqual(book.assets(a, first)[0]["number"], 2)
        book.save_asset(a, "cash", "2026-02-01", "150", "USD", name="A", key=first)
        self.assertEqual([(r["name"], r["number"]) for r in journal(book, a)], [("A", 1), ("B", 2)])
        self.assertEqual(journal(book, b)[0]["number"], 1)

    def test_same_day_is_ordered_by_creation_and_not_split_count(self):
        book, a = self.book, self.alice
        day = "2026-02-02"
        first = book.save_asset(a, "cash", day, "150", "USD")
        debit = book.save_outflow(a, first, day, amount="50")
        second = book.save_asset(a, "cash", day, "200", "USD")
        book.save_outflow(a, second, day, amount="101")
        rows = journal(self.open_book(), a)
        self.assertEqual([r["number"] for r in rows], [1, 2, 3, 4])
        self.assertEqual(rows[1]["outflow_id"], debit)
        self.assertEqual(rows[-1]["allocations"], ((first, 1, 100), (second, 3, 1)))
        book.delete_outflow(a, first, debit)
        self.assertEqual(journal(book, a)[-1]["number"], 3)

    def test_preview_uses_new_numbers_after_a_date_change(self):
        book, a = self.book, self.alice
        x = book.save_asset(a, "cash", "2026-02-01", "30", "USD")
        out = book.save_outflow(a, x, "2026-02-02", amount="10")
        y = book.save_asset(a, "cash", "2026-02-03", "60", "USD")
        credits = book.assets(a)
        preview = preview_cash(credits, "2026-02-04", 35, out)
        self.assertEqual(preview, ((x, 1, 30), (y, 2, 5)))
        self.assertEqual(credits[0]["number"], 3)
        book.save_outflow(a, x, "2026-02-04", amount="35", key=out)
        self.assertEqual(journal(book, a)[-1]["allocations"], preview)

    def test_one_sequence_per_owner_for_all_categories(self):
        book = self.book
        a, b = self.alice, self.bob
        group = book.save_scope("group", "Duo", [a.id, b.id])
        garage = book.save_asset(
            a, "property", "2026-01-03", "30000", "USD",
            name="AB", country="France", lots=[("Garage", 3)],
        )
        cash = book.save_asset(b, "cash", "2025-01-01", "30", "USD")
        book.save_outflow(a, garage, "2026-01-04", lots=[("Garage", 1)])
        gold = book.save_asset(
            a, "metal", "2025-01-01", "200", "USD", name="Or", unit="g", quantity="2"
        )
        book.save_outflow(b, cash, "2025-01-02", amount="10")
        key = book.save_outflow(a, gold, "2025-02-01", quantity="1")
        book.save_outflow(a, gold, "2025-03-01", quantity="0.5", key=key)
        book.save_asset(a, "cash", "2022-01-01", "10", "USD")
        rows = journal(book, a)
        self.assertEqual([row["number"] for row in rows], [1, 2, 3, 4, 5])
        self.assertEqual([row["outflow_id"] is not None for row in rows], [False, False, True, False, True])
        self.assertEqual([r["kind"] for r in rows], ["cash", "metal", "metal", "property", "property"])
        self.assertEqual([row["number"] for row in journal(book, b)], [1, 2])
        group_rows = journal(book, group)
        for profile in (a, b):
            self.assertEqual([r for r in group_rows if r["person"] == profile.id], journal(book, profile))
        self.assertEqual([row["number"] for row in movements(book.assets(a))], [5, 4, 3, 2, 1])

    def test_failed_write_two_windows_deletion_and_restart(self):
        a = self.alice
        other = self.open_book()
        entry = self.book.save_asset(a, "cash", "2026-01-01", "12", "USD")
        with self.assertRaises(ValueError):
            other.save_outflow(a, entry, "2026-01-02", amount="15")
        out = self.book.save_outflow(a, entry, "2026-01-03", amount="6")
        self.assertEqual([row["number"] for row in journal(other, a)], [1, 2])
        other.delete_outflow(a, entry, out)
        book = self.open_book()
        book.save_outflow(a, entry, "2026-01-01", amount="2")
        other.save_asset(a, "cash", "2025-12-01", "3", "USD")
        rows = journal(self.book, a)
        self.assertEqual([row["number"] for row in rows], [1, 2, 3])
        self.assertEqual(rows[2]["allocations"][0][1], 1)
        self.assertEqual(rows[1]["id"], entry)

    def test_migrate_v3_once_with_same_day_split_and_deleted_numbers(self):
        a = self.alice
        day = "2026-01-01"
        entry = self.book.save_asset(a, "cash", day, "150", "USD", name="Paie")
        self.book.save_outflow(a, entry, day, amount="50")
        self.book.save_asset(self.bob, "cash", day, "60", "USD")
        bonus = self.book.save_asset(a, "cash", day, "200", "USD", name="Prime")
        self.book.save_outflow(a, bonus, day, amount="101", description="Courses")
        self.book.close()
        # Dans la 0.1.2, seules les entrées portaient un numéro. Le n° 3 a été supprimé.
        with sqlite3.connect(self.path) as db:
            db.execute("ALTER TABLE outflow DROP COLUMN sequence")
            db.execute("ALTER TABLE asset RENAME COLUMN sequence TO number")
            db.execute("UPDATE asset SET number=2 WHERE id=?", (bonus,))
            db.execute("UPDATE counter SET last_number=3 WHERE person=?", (a.id,))
            db.execute("PRAGMA user_version=3")
        db.close()
        migrated = self.open_book()
        rows = journal(migrated, a)
        self.assertEqual([r["number"] for r in rows], [1, 2, 3, 4])
        self.assertEqual(rows[3]["allocations"], ((entry, 1, 100), (bonus, 2, 1)))
        self.assertEqual(rows[3]["name"], "Courses")
        self.assertEqual(rows[1]["balance"]["amount"], 199)
        self.assertEqual(journal(migrated, self.bob)[0]["number"], 1)
        again = self.open_book()
        self.assertEqual(journal(again, a), rows)
        again.save_outflow(a, bonus, day, amount="10")
        self.assertEqual(journal(migrated, a)[-1]["number"], 5)
        self.assertEqual(again.db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(again.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
