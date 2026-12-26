"""Biens, périodes, règlements et autonomie du suivi des locations."""

import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from patrimoine.ledger import RENT_TABLES, SCHEMA_VERSION, TABLES, Ledger, PurchaseDateWarning, summarize
from patrimoine.rentals import (
    choices,
    choose_serials,
    delete_lease,
    inventory,
    leases,
    save_lease,
    set_paid,
)
from patrimoine.spreadsheet import rental_workbook, workbook, write_ods
from patrimoine.transfer import counts, read_backup, restore, revision


def journal_data(book):
    return {
        t: [tuple(r) for r in book.db.execute(f"SELECT * FROM {t}")]
        for t in TABLES
        if t not in (*RENT_TABLES, "sqlite_sequence")
    }


class Rentals(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = b = Ledger(self.root / "patrimoine.sqlite3")
        self.addCleanup(b.close)
        self.a = a = b.save_scope("person", "Alice")
        self.b = b.save_scope("person", "Bob")
        self.group = b.save_scope("group", "Famille", [self.a.id, self.b.id])
        self.key = b.save_asset(
            a,
            "property",
            "2024-01-03",
            "72000",
            "USD",
            name="AB",
            country="France",
            lots=[("Garage", 3), ("Studio", 1)],
        )
        self.other = b.save_asset(
            a, "property", "2024-01-04", "30000", "USD", name="AB", country="Italie", lots=[("Garage", 1)]
        )
        self.cash = b.save_asset(a, "cash", "2025-01-27", "12.50", "USD", name="Prime")
        b.save_outflow(a, self.cash, "2025-02-13", amount="2.50")
        self.garage, self.studio, self.italy = self.units()

    def units(self):
        stock = inventory(self.book.assets(self.a), leases(self.book, self.a), "2026-02-12")
        italy, garages, studios = stock
        return garages.unit(3), studios.unit(1), italy.unit(1)

    def create(self, **changes):
        args = dict(
            units=[self.garage],
            tenant="Noé & Cie",
            start="2025-12-13",
            net="101,40",
            tax="20.28",
            code="eur",
        )
        k = save_lease(self.book, self.a, **(args | changes))
        return next(r for r in leases(self.book, self.a) if r.id == k)

    def garages(self, day="2026-03-01", book=None):
        b = book or self.book
        blocks = inventory(b.assets(self.a), leases(b, self.a), day, choices(b))
        return next(x for x in blocks if x.key == (self.key, "garage"))

    def sell(self, count):
        self.book.save_outflow(self.a, self.key, "2026-01-02", lots=[("Garage", count)], amount="10000")

    def test_correcting_an_acquisition_date_reviews_each_affected_lease(self):
        b = self.book
        lease = self.create(tenant="Noé", start="2025-03-01", release="2025-04-01")
        params = dict(
            scope=self.a, kind="property", day="2025-06-01", amount="72000", code="USD",
            name="AB", country="France", lots=[("Garage", 3), ("Studio", 1)], key=self.key,
        )
        with self.assertRaises(PurchaseDateWarning) as warning:
            b.save_asset(**params)
        self.assertEqual(warning.exception.leases, ((lease.id, "Noé", "2025-03-01"),))
        self.assertEqual(b.assets(self.a, self.key)[0]["day"], "2024-01-03")
        reviewed = warning.exception.leases
        other = self.create(tenant="Mina", start="2025-04-01")
        with self.assertRaises(PurchaseDateWarning) as warning:
            b.save_asset(**params, confirmed_leases=reviewed)
        self.assertEqual(warning.exception.leases[-1], (other.id, "Mina", "2025-04-01"))
        b.save_asset(**params, confirmed_leases=warning.exception.leases)
        self.assertEqual(b.assets(self.a, self.key)[0]["day"], "2025-06-01")
        self.assertEqual(leases(b, self.a), [other, lease])
        b.save_asset(**(params | {"amount": "73000"}))
        path = self.root / "dates-confirmees.sqlite3"
        b.backup(path)
        with closing(read_backup(path)) as restored:
            self.assertEqual(leases(restored, self.a), [other, lease])

    def test_delete_lease_only_removes_its_own_units_and_payments(self):
        old = self.create(units=[self.garage, self.studio], release="2026-03-01")
        old = set_paid(self.book, self.a, old, "2026-01", True, "2026-01-03")
        current = self.create(start="2026-03-01")
        current = set_paid(self.book, self.a, current, "2026-03", True)
        before = journal_data(self.book)
        delete_lease(self.book, self.a, old)
        self.assertEqual(leases(self.book, self.group), [current])
        self.assertEqual(journal_data(self.book), before)
        self.assertEqual(counts(self.book)[5:7], (1, 1))
        self.assertEqual(self.book.db.execute("SELECT COUNT(*) FROM lease_unit").fetchone()[0], 1)
        self.assertEqual(self.garages().occupied[3], current)
        self.assertEqual(len(workbook(self.book)["Locations"]), 1)
        path = self.root / "apres.sqlite3"
        self.book.backup(path)
        with closing(read_backup(path)) as restored:
            self.assertEqual(leases(restored), [current])

    def test_delete_lease_refuses_wrong_owner_group_and_stale_record(self):
        original = self.create()
        for scope in (self.b, self.group, None):
            with self.assertRaises(ValueError):
                delete_lease(self.book, scope, original)
        changed = set_paid(self.book, self.a, original, "2025-12", True)
        with self.assertRaises(ValueError):
            delete_lease(self.book, self.a, original)
        self.assertEqual(leases(self.book), [changed])
        delete_lease(self.book, self.a, changed)
        with self.assertRaises(ValueError):
            delete_lease(self.book, self.a, changed)
        self.assertFalse(self.garages().occupied)
        self.assertEqual(self.create().units, original.units)

    def test_delete_preserves_retained_numbers_after_partial_sale(self):
        lease = self.create()
        self.sell(1)
        self.assertEqual(list(self.garages().serials()), [1, 3])
        delete_lease(self.book, self.a, lease)
        self.assertEqual(list(self.garages().serials()), [1, 3])
        self.assertFalse(self.garages().occupied)

    def test_last_rental_can_be_removed_even_after_deleting_property(self):
        person = self.book.save_scope("person", "Lou")
        asset = self.book.save_asset(
            person, "property", "2020-01-01", "100", "USD", name="AB", country="France", lots=[("Box", 1)]
        )
        unit = inventory(self.book.assets(person), [], "2020-01-02")[0].unit(1)
        save_lease(self.book, person, [unit], "Léa", "2020-01-02", "20", release="2021-01-01")
        self.book.delete_asset(person, asset)
        with self.assertRaisesRegex(ValueError, "Loyers"):
            self.book.delete_scope(person)
        delete_lease(self.book, person, leases(self.book, person)[0])
        self.book.delete_scope(person)
        self.assertNotIn(person, self.book.scopes())

    def test_partial_sale_does_not_renumber_a_vacated_garage(self):
        old = self.create(release="2026-03-01")
        self.sell(1)
        for day in ("2026-02-28", "2026-03-01"):
            self.assertEqual(list(self.garages(day).serials()), [1, 3])
        self.assertNotIn(3, self.garages().occupied)
        new = self.create(start="2026-03-01", tenant="Jean")
        self.assertEqual(new.units, old.units)
        self.assertEqual(leases(self.book), [new, old])

    def test_partial_sale_protects_future_booking_and_checks_extensions(self):
        self.create(start="2027-01-01")
        self.sell(2)
        block = self.garages()
        self.assertEqual(list(block.serials()), [3])
        with self.assertRaises(ValueError):
            self.create(start="2026-12-16", units=[block.unit(1)])
        with self.assertRaises(ValueError):
            self.create(start="2026-12-16", units=[block.unit(3)])
        before = self.create(start="2026-12-16", release="2027-01-01")
        with self.assertRaises(ValueError):
            self.create(previous=before, start=before.start, release="2027-01-02")
        self.assertEqual(len(leases(self.book)), 2)

    def test_renamed_type_cannot_be_let_twice(self):
        old = self.create(units=[self.italy], release="2026-03-01")
        self.book.save_asset(
            self.a, "property", "2024-01-04", "30000", "USD", name="AB", country="Italie",
            lots=[("Garage privé", 1)], key=self.other,
        )
        renamed = replace(self.italy, kind="Garage privé")
        with self.assertRaisesRegex(ValueError, "type"):
            self.create(start="2026-02-28", units=[renamed])
        self.create(start=old.release, units=[renamed])
        self.assertEqual(leases(self.book)[1], old)

    def test_choose_serials_survives_restore_and_does_not_change_the_journal(self):
        self.sell(1)
        block = self.garages()
        before = journal_data(self.book)
        for text in ("", "2-1", "3,3", "0, 1", "1, 4", "1", "1-3"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                choose_serials(self.book, self.a, block, text)
        for who in (self.b, self.group):
            with self.assertRaises(ValueError):
                choose_serials(self.book, who, block, "2, 3")
        choose_serials(self.book, self.a, block, "3, 2")
        self.assertEqual(journal_data(self.book), before)
        self.assertEqual(list(self.garages().serials()), [2, 3])
        self.create()
        with self.assertRaises(ValueError):
            choose_serials(self.book, self.a, self.garages(), "1-2")
        path = self.root / "lot.sqlite3"
        self.book.backup(path)
        with closing(read_backup(path)) as copy, closing(Ledger(self.root / "restaure.sqlite3")) as target:
            restore(target, copy, revision(target))
            self.assertEqual(journal_data(target), before)
            self.assertEqual(list(self.garages(book=target).serials()), [2, 3])
            self.assertEqual(leases(target), leases(self.book))
            row = next(r for r in workbook(target)["Immobilier"] if r[10] == self.key and r[6] == "Garage")
            self.assertEqual(row[11], "2-3")
        self.sell(1)
        self.assertTrue(self.garages().review)
        choose_serials(self.book, self.a, self.garages(), "3")
        self.assertFalse(self.garages().review)

    def test_identical_lots_keep_a_common_id_in_the_spreadsheet(self):
        b = self.book
        other = b.save_asset(
            self.a, "property", "2024-01-02", "100", "USD", name="AB", country="France", lots=[("Garage", 1)]
        )
        other_unit = replace(self.garage, asset_id=other, serial=1)
        self.create(units=[replace(self.garage, serial=1)], tenant="A")
        self.create(units=[other_unit], tenant="B")
        for _ in range(2):
            data = workbook(b)
            links = {r[10]: r[1] for r in data["Immobilier"] if r[3] == "Entrée"}
            self.assertEqual({r[2]: r[3] for r in data["Biens loués"]}, {"A": self.key, "B": other})
            self.assertLess(links[other], links[self.key])
            b.save_asset(self.a, "cash", "2023-01-01", "30", "USD")

    def test_v5_import_and_upgrade_keep_rental_history_and_numbers(self):
        r = self.create(release="2026-03-01")
        set_paid(self.book, self.a, r, "2026-01", True, "2026-01-07")
        self.sell(1)
        path = self.root / "0.1.5.sqlite3"
        self.book.backup(path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("DROP TABLE lease_choice")
            db.execute("ALTER TABLE asset DROP COLUMN storage_id")
            db.execute("DROP TABLE storage")
            db.execute("PRAGMA user_version=5")
        before = path.read_bytes()
        with closing(read_backup(path)) as staged:
            self.assertEqual(leases(staged), leases(self.book))
            self.assertEqual(list(self.garages(book=staged).serials()), [1, 3])
        self.assertEqual(path.read_bytes(), before)
        with closing(Ledger(path)) as live:
            self.assertEqual(workbook(live), workbook(self.book))
            self.assertEqual(choices(live), {})

    def test_multiple_units_one_rent_and_no_ledger_changes(self):
        b = self.book
        before = journal_data(b)
        total = summarize(b.assets(self.group), b.currencies())
        r = self.create(units=[self.garage, self.studio, self.italy])
        self.assertEqual(len(r.units), 3)
        self.assertEqual(r.total, Decimal("121.68"))
        self.assertEqual(r.code, "EUR")
        r = set_paid(b, self.a, r, "2026-01", True, "2026-02-05")
        self.assertEqual(leases(b, self.b), [])
        self.assertEqual(leases(b, self.group), [r])
        self.assertEqual(before, journal_data(b))
        self.assertEqual(total, summarize(b.assets(self.group), b.currencies()))
        self.assertEqual(list(b.currencies()), ["USD"])
        with closing(Ledger(b.path)) as after:
            self.assertEqual(leases(after, self.a), [r])
            self.assertEqual(journal_data(after), before)
            after.save_asset(self.a, "cash", "2026-02-06", "20", "USD")
            self.assertEqual(after.assets(self.a)[0]["number"], 5)

    def test_relet_same_day_and_keep_history(self):
        old = self.create(release="2026-02-01")
        old = set_paid(self.book, self.a, old, "2026-01", True, "2026-03-01")
        self.assertFalse(old.includes("2025-11"))
        self.assertFalse(old.includes("2026-02"))
        self.assertEqual(old.state("2026-01-31"), "En cours")
        self.assertEqual(old.state("2026-02-01"), "Terminée")
        with self.assertRaises(ValueError):
            self.create(start="2026-01-31", units=[self.studio, self.garage])
        current = self.create(start="2026-02-01", tenant="Luc")
        self.assertEqual(current.state("2026-01-28"), "À venir")
        self.assertEqual(leases(self.book), [current, old])
        self.assertEqual(current.payments, {})
        with self.assertRaises(ValueError):
            self.create(previous=old, release=None)
        with self.assertRaises(ValueError):
            self.create(previous=old, release="2026-01-01")
        self.assertEqual(leases(self.book)[1], old)

    def test_reject_invalid_booking_and_other_profiles(self):
        for args in (
            {"units": []},
            {"units": [self.garage, self.garage]},
            {"tenant": " "},
            {"code": "abcd"},
            {"start": "2024-01-02"},
            {"tax": "-2"},
            {"net": "0.1234567890123"},
            {"release": "2025-12-13"},
            {"units": [replace(self.garage, serial=4)]},
            {"units": [replace(self.garage, asset_id=self.cash)]},
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.create(**args)
        for profile in (self.b, self.group):
            with self.assertRaises(ValueError):
                save_lease(self.book, profile, [self.garage], "Léo", "2025-03-01", "900")
        self.assertFalse(leases(self.book))

    def test_optional_date_advance_arrears_and_correction(self):
        r = self.create(release="2027-01-20")

        def mark(month, paid=True, day=None):
            return set_paid(self.book, self.a, r, month, paid, day)

        r = mark("2026-01")
        self.assertIn("2026-01", r.payments)
        self.assertIsNone(r.payments["2026-01"])
        r = mark("2026-01", day="2025-12-21")
        r = mark("2027-01", day="2027-02-01")
        r = mark("2026-01", day="2026-01-05")
        self.assertEqual(r.payments, {"2026-01": "2026-01-05", "2027-01": "2027-02-01"})
        for month in ["2025-11", "2027-02", "2026-00", "2026-13", "2026-2"]:
            with self.assertRaises(ValueError):
                mark(month)
        with self.assertRaises(ValueError):
            mark("2026-02", day="2026-02-29")
        for profile in (self.b, self.group):
            with self.assertRaises(ValueError):
                set_paid(self.book, profile, r, "2026-02", True)
        r = mark("2026-01", False)
        self.assertEqual(leases(self.book)[0].payments, {"2027-01": "2027-02-01"})

    def test_withdrawal_or_deletion_does_not_remove_history_or_block_sales(self):
        r = self.create()
        self.book.save_outflow(self.a, self.key, "2026-01-12", lots=[("Garage", 1)], amount="10000")
        blocks = inventory(self.book.assets(self.a), leases(self.book), "2026-02-12")
        self.assertEqual(list(blocks[1].serials()), [1, 3])
        self.assertEqual(blocks[1].occupied[3], r)
        self.book.save_outflow(self.a, self.key, "2026-03-01", lots=[("Garage", 2), ("Studio", 1)])
        self.assertEqual(leases(self.book), [r])
        with self.assertRaises(ValueError):
            self.create(units=[self.studio])
        closed = self.create(previous=r, release="2026-03-01")
        other = self.create(units=[self.italy], release="2026-04-01")
        self.book.delete_asset(self.a, self.other)
        self.assertEqual(leases(self.book), [other, closed])
        dest = self.root / "after.sqlite3"
        self.book.backup(dest)
        with closing(read_backup(dest)) as staged:
            self.assertEqual(leases(staged), [other, closed])

    def test_stale_modification_and_double_booking_prevented(self):
        with closing(Ledger(self.book.path)) as second:
            r = self.create()
            with self.assertRaises(ValueError):
                save_lease(second, self.a, [self.garage], "Jean", "2026-01-02", "150")
            changed = set_paid(second, self.a, r, "2026-02", True)
            with self.assertRaises(ValueError):
                self.create(previous=r, release="2026-01-05")
            with self.assertRaises(ValueError):
                set_paid(self.book, self.a, r, "2026-02", False)
            self.assertEqual(leases(self.book), [changed])

    def test_export_and_restore_months_once_for_a_grouped_rental(self):
        r = self.create(units=[self.garage, self.studio], release="2026-03-01")
        r = set_paid(self.book, self.a, r, "2025-12", True)
        r = set_paid(self.book, self.a, r, "2026-01", True, "2026-01-07")
        self.create(units=[self.italy], start="2026-04-01")
        data = workbook(self.book)
        months = [m for m in data["Loyers"] if m[1] == r.id]
        self.assertEqual(len(data["Biens loués"]), 3)
        self.assertEqual(len(data["Locations"]), 2)
        self.assertEqual(
            [x[3:7] for x in months],
            [
                (2025, "Décembre", "Oui", None),
                (2026, "Janvier", "Oui", date(2026, 1, 7)),
                (2026, "Février", "Non", None),
            ],
        )
        self.assertEqual(months[0][-2], r.total)
        self.assertEqual(counts(self.book)[5:7], (2, 2))
        dest = self.root / "copie.sqlite3"
        self.book.backup(dest)
        with closing(read_backup(dest)) as staged, closing(Ledger(self.root / "live.sqlite3")) as target:
            undo = restore(target, staged, revision(target))
            self.assertEqual(leases(target), leases(self.book))
            self.assertEqual(workbook(target), data)
            write_ods(target, self.root / "suivi.ods")
            with ZipFile(self.root / "suivi.ods") as ods:
                xml = ods.read("content.xml").decode()
                for s in ("Noé &amp; Cie", "2026-01-07", "Biens loués", "Loyers", "121.68"):
                    self.assertIn(s, xml)
            with closing(read_backup(undo)) as original:
                restore(target, original, revision(target))
                self.assertEqual(leases(target), [])

    def test_only_selected_rents_exported_without_patrimonial_data(self):
        self.create(release="2026-03-10")
        self.create(start="2026-03-10")
        self.book.save_asset(
            self.b,
            "property",
            "2024-01-03",
            "69210",
            "USD",
            name="Lot de Bob",
            country="France",
            lots=[("Local", 1)],
        )
        unit = inventory(self.book.assets(self.b), [], "2026-01-01")[0].unit(1)
        save_lease(self.book, self.b, [unit], "Autre locataire", "2026-01-01", "30")
        dest = self.root / "loyers.ods"
        write_ods(self.book, dest, rental_scope=self.a)
        with ZipFile(dest) as ods:
            xml = ods.read("content.xml").decode()
            self.assertEqual(xml.count("<table:table table:name="), 3)
            for value in ("Noé &amp; Cie", "Terminée", "Biens loués", "Loyers", "Locations"):
                self.assertIn(value, xml)
            for value in ("Bob", "Autre locataire", "Prime", "Journal", "72000", "69210"):
                self.assertNotIn(value, xml)
        self.assertEqual(len(rental_workbook(self.book, self.group)["Locations"]), 3)

    def test_import_rejects_broken_rental_data(self):
        r = self.create(release="2026-03-10")
        self.create(start="2026-03-10")
        set_paid(self.book, self.a, r, "2026-01", True, "2026-01-07")
        for i, sql in enumerate(
            (
                "UPDATE lease SET tax='NaN'",
                "UPDATE lease SET tenant=''",
                "UPDATE lease SET release=NULL",
                "DELETE FROM lease_unit",
                "UPDATE lease_unit SET serial=-1",
                "UPDATE rent_payment SET month='2025-01'",
                "UPDATE rent_payment SET paid_on='2026-02-29'",
                "UPDATE lease SET person=2",
            )
        ):
            copy = self.root / f"faux{i}.sqlite3"
            self.book.backup(copy)
            with closing(sqlite3.connect(copy)) as db, db:
                db.execute(sql)
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                read_backup(copy)

    def test_v4_upgrade_and_restore_preserve_same_day_order(self):
        self.book.save_asset(self.a, "cash", "2025-02-13", "13", "USD")
        original = journal_data(self.book)
        expected = self.book.assets(self.a)
        path = self.root / "0.1.4.sqlite3"
        self.book.backup(path)
        with closing(sqlite3.connect(path)) as db, db:
            for name in reversed(RENT_TABLES):
                db.execute("DROP TABLE " + name)
            db.execute("ALTER TABLE asset DROP COLUMN storage_id")
            db.execute("DROP TABLE storage")
            db.execute("PRAGMA user_version=4")
        with closing(read_backup(path)) as staged:
            self.assertEqual(journal_data(staged), original)
            self.assertEqual(staged.assets(self.a), expected)
            self.assertFalse(leases(staged))
        with closing(Ledger(path)) as upgraded:
            self.assertEqual(journal_data(upgraded), original)
            self.assertEqual(upgraded.assets(self.a), expected)
            self.assertEqual(upgraded.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertFalse(leases(upgraded))
