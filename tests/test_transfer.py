"""Exports complets, compatibilité, protection de la base et tableur de consultation."""

import os
import sqlite3
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

from patrimoine.ledger import RENT_TABLES, TABLES, Ledger
from patrimoine.movements import movements
from patrimoine.spreadsheet import MIME, SHEETS, workbook, write_ods
from patrimoine.transfer import counts, read_backup, restore, revision


def dump(book):
    return {
        table: [tuple(r) for r in book.db.execute(f'SELECT * FROM "{table}" ORDER BY rowid')]
        for table in TABLES
    }


def populate(book):
    a = book.save_scope("person", "Alice")
    b = book.save_scope("person", "Bob")
    f = book.save_scope("group", "Famille", [a.id, b.id])
    book.save_scope("person", "Camille")
    book.save_currency("EUR", "Euro", "€", "1.0825")
    book.save_currency("JPY", "Yen", "¥", "")
    book.save_currency("CHF", "Franc suisse", "CHF", "1.17")
    gold = book.save_asset(
        b,
        "metal",
        "2024-01-03",
        "6800.57",
        "EUR",
        name="Or 24 carats",
        unit="g",
        quantity="101.123456789012",
    )
    book.save_outflow(b, gold, "2024-01-15", quantity="6.000000000001")
    props = book.save_asset(
        a,
        "property",
        "2025-01-02",
        "125000",
        "EUR",
        name="Résidence du Parc",
        country="France",
        lots=[("Garage", 4), ("Appartement", 3)],
    )
    book.save_outflow(a, props, "2025-03-10", amount="30100.23", lots=[("Garage", 1), ("Appartement", 1)])
    book.save_asset(
        b, "metal", "2025-07-14", "12.05", "JPY", name="Unité", unit="unité", quantity="0.00000001"
    )
    k = book.save_asset(a, "cash", "2026-02-02", "150", "USD", name="Salaire")
    book.save_outflow(a, k, "2026-02-04", amount="50", description="Livres & thé")
    book.save_asset(a, "cash", "2026-02-05", "200", "USD", name="Prime")
    book.save_outflow(a, k, "2026-02-08", amount="101", description="Énergie <février>")
    dropped = book.save_asset(b, "cash", "2026-02-08", "0", "USD")
    book.delete_asset(b, dropped)
    book.remember(f)


class Transfer(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = Ledger(self.root / "source.sqlite3")
        self.addCleanup(self.src.close)
        populate(self.src)
        self.file = self.root / "épargne #1 ?.sqlite3"
        self.src.backup(self.file)
        self.live = Ledger(self.root / "active.sqlite3")
        self.live.save_scope("person", "Avant")
        self.addCleanup(self.live.close)

    def test_roundtrip_every_table_and_undo(self):
        original = dump(self.live)
        binary = self.file.read_bytes()
        os.chmod(self.file, 0o400)
        with closing(read_backup(self.file, self.live)) as staged:
            self.assertEqual(counts(staged), (3, 1, 5, 4, 4, 0, 0, 0))
            self.assertEqual(dump(self.src), dump(staged))
            safety = restore(self.live, staged, revision(self.live))
        self.assertEqual(self.file.read_bytes(), binary)
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o400)
        self.assertEqual(safety.stat().st_mode & 0o777, 0o600)
        self.assertEqual(dump(self.live), dump(self.src))
        self.assertEqual(self.live.remembered(), self.src.remembered())
        with closing(Ledger(self.live.path)) as reopened:
            self.assertEqual(dump(reopened), dump(self.src))
            for scope in self.src.scopes():
                self.assertEqual(movements(reopened.assets(scope)), movements(self.src.assets(scope)))
        with closing(read_backup(safety)) as undo:
            self.assertEqual(dump(undo), original)
            restore(self.live, undo, revision(self.live))
            self.assertEqual(dump(self.live), original)

    def test_concurrent_update_during_confirmation_is_preserved(self):
        expected = revision(self.live)
        with closing(read_backup(self.file)) as staged, closing(Ledger(self.live.path)) as second:
            second.save_scope("person", "Autre fenêtre")
            with self.assertRaises(ValueError):
                restore(self.live, staged, expected)
        self.assertEqual(len(self.live.scopes()), 2)

    def test_rollback_after_replacement_and_failure_of_safety_backup(self):
        before = dump(self.live)
        with closing(read_backup(self.file)) as staged:
            with (
                patch.object(self.live, "backup", side_effect=OSError("disque plein")),
                self.assertRaises(OSError),
            ):
                restore(self.live, staged, revision(self.live))
            self.assertEqual(dump(self.live), before)
            with (
                patch("patrimoine.transfer.check_copy", side_effect=ValueError("test")),
                self.assertRaises(ValueError),
            ):
                restore(self.live, staged, revision(self.live))
            self.assertEqual(dump(self.live), before)
            self.assertFalse(self.live.db.in_transaction)

    def test_backup_check_failure_leaves_no_partial_file(self):
        target = self.root / "incomplete.sqlite3"
        with (
            patch("patrimoine.ledger.check_copy", side_effect=ValueError("test")),
            self.assertRaises(ValueError),
        ):
            self.src.backup(target)
        self.assertFalse(target.exists())

    def test_invalid_files_are_rejected_before_use(self):
        before = dump(self.live)
        invalid = self.root / "faux.sqlite3"
        for data in (b"", b"%PDF-1.6", self.file.read_bytes()[:1300]):
            invalid.write_bytes(data)
            with self.assertRaises(ValueError):
                read_backup(invalid, self.live)
        with self.assertRaises(ValueError):
            read_backup(self.live.path, self.live)
        for i, sql in enumerate(
            (
                "PRAGMA user_version=9",
                "DROP TABLE member",
                "UPDATE asset SET person=2341 WHERE id=1",
                "UPDATE asset SET day='2025-02-29'",
                "UPDATE outflow SET amount='9999999' WHERE description != ''",
                "UPDATE asset SET amount='NaN'",
                "UPDATE asset SET lots='[]' WHERE kind='property'",
                "UPDATE outflow SET sequence=0",
                "DELETE FROM currency WHERE code='USD'",
                "CREATE VIEW extra AS SELECT * FROM asset",
            )
        ):
            with self.subTest(sql=sql):
                path = self.root / f"incorrect-{i}.sqlite3"
                path.write_bytes(self.file.read_bytes())
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute(sql)
                with self.assertRaises(ValueError):
                    read_backup(path, self.live)
        self.assertEqual(dump(self.live), before)

    def test_previous_version_migrates_in_memory_only(self):
        with closing(sqlite3.connect(self.file)) as db, db:
            for table in reversed(RENT_TABLES):
                db.execute("DROP TABLE " + table)
            db.execute("ALTER TABLE outflow DROP COLUMN sequence")
            db.execute("ALTER TABLE asset DROP COLUMN storage_id")
            db.execute("DROP TABLE storage")
            db.execute("ALTER TABLE asset RENAME COLUMN sequence TO number")
            db.execute("PRAGMA user_version=3")
        before = self.file.read_bytes()
        with closing(read_backup(self.file)) as preview:
            self.assertEqual(counts(preview), counts(self.src))
            self.assertEqual(workbook(preview), workbook(self.src))
        self.assertEqual(self.file.read_bytes(), before)

    def test_empty_export_restores_only_after_explicit_restore(self):
        empty = self.root / "vide.sqlite3"
        with closing(Ledger()) as fresh:
            fresh.backup(empty)
        with closing(read_backup(empty)) as preview:
            self.assertEqual(counts(preview), (0, 0, 0, 0, 1, 0, 0, 0))
            self.assertEqual(self.live.scopes()[0].name, "Avant")
            safe = restore(self.live, preview, revision(self.live))
            self.assertEqual(self.live.scopes(), [])
            self.assertTrue(safe.exists())

    def test_ods_values_are_complete_and_do_not_duplicate_debits(self):
        report = workbook(self.src)
        self.assertEqual(len(report["Journal"]), 9)
        self.assertEqual(len(report["Soldes"]), 3)
        self.assertEqual(len(report["Immobilier"]), 4)
        self.assertEqual(len(report["Groupes"]), 2)
        self.assertEqual(len(report["Profils"]), 3)
        self.assertEqual(len(report["Devises"]), 4)
        debit = [row for row in report["Journal"] if row[4] == "Énergie <février>"]
        self.assertEqual(len(debit), 1)
        self.assertEqual(debit[0][5], -101)
        self.assertEqual(debit[0][-2:], ("", "Sans lieu"))
        self.assertFalse(any(row[3] == "Énergie <février>" for row in report["Origines"]))
        self.assertEqual(report["Journal"][-1][8], Decimal("0.00000001"))
        self.assertIn(("CHF", "Franc suisse", "CHF", Decimal("1.17")), report["Devises"])

    def test_ods_valid_xml_literal_text_and_unrounded_precision(self):
        big = "999999999999999.123456789012"
        self.src.save_asset(self.src.scopes()[0], "cash", "2026-06-07", big, "USD", name="=1+2")
        path = self.root / "mouvements.ods"
        write_ods(self.src, path)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            write_ods(self.src, path)
        with ZipFile(path) as ods:
            self.assertIsNone(ods.testzip())
            self.assertEqual(ods.read("mimetype").decode(), MIME)
            ElementTree.fromstring(ods.read("META-INF/manifest.xml"))
            data = ods.read("content.xml").decode()
            root = ElementTree.fromstring(data)
            self.assertEqual(len(root.findall(".//{*}table")), len(SHEETS))
            self.assertIn('office:date-value="2026-02-08"', data)
            self.assertIn('office:value="-30100.23"', data)
            self.assertIn('office:value="0.00000001"', data)
            self.assertIn(big.replace(".", ","), data)
            self.assertIn("Énergie &lt;février&gt;", data)
            self.assertIn("Livres &amp; thé", data)
            self.assertIn("=1+2", data)
            self.assertNotIn("table:formula", data)
