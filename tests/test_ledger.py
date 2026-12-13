import unittest
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory

from patrimoine.example import example
from patrimoine.ledger import Ledger, money, number, percentage, summarize


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.book = example()
        self.alice, self.bob, self.family = self.book.scopes()
        self.addCleanup(self.book.close)

    def totals(self, scope):
        return summarize(self.book.assets(scope), self.book.currencies())

    def test_group_sum(self):
        combined = self.totals(self.family)
        self.assertEqual(self.totals(self.alice).total, 129000)
        self.assertEqual(self.totals(self.bob).total, 51000)
        self.assertEqual(combined.total, 180000)
        self.assertEqual(combined.balances, {"EUR": 105000, "USD": 64500})
        self.assertEqual(combined.dollars, {"property": 99000, "cash": 46500, "metal": 34500})
        self.assertEqual(combined.share("property"), D("0.55"))
        self.assertEqual(percentage(combined.share("metal")), "19,2 %")

    def test_group_lifecycle_preserves_all_records(self):
        before = [self.book.assets(x) for x in [self.alice, self.bob]]
        other = self.book.save_scope("person", "Lou")
        group = self.book.save_scope("group", "Duo", (self.alice.id, other.id, self.alice.id))
        self.assertEqual(self.totals(group).total, self.totals(self.alice).total)
        group = self.book.save_scope("group", "Nouveau duo", (self.bob.id, other.id), group.id)
        self.assertEqual(self.totals(group).total, self.totals(self.bob).total)
        self.book.delete_scope(group)
        self.book.delete_scope(self.family)
        self.assertEqual(before, [self.book.assets(x) for x in [self.alice, self.bob]])

    def test_no_group_writes_or_cross_profile_edits(self):
        key = self.book.assets(self.alice)[0]["id"]
        for invalid in [self.family, self.bob, None]:
            with self.assertRaises(ValueError):
                self.book.delete_asset(invalid, key)
            with self.assertRaises(ValueError):
                self.book.save_asset(invalid, "cash", "2024-01-02", "9", "USD", key=key)
        with self.assertRaises(ValueError):
            self.book.save_scope("group", "Seul", [1, 1])
        with self.assertRaises(ValueError):
            self.book.delete_scope(self.alice)
        with self.assertRaises(ValueError):
            self.book.save_scope("person", "alice Martin")

    def test_grouped_property(self):
        key = self.book.save_asset(
            self.bob,
            "property",
            "2024-02-29",
            "12 345,67",
            "USD",
            name="Lot",
            country="France",
            lots=[("Garage", 1), ("garage", 3), ("Appartement", 3)],
        )
        item = next(a for a in self.book.assets(self.bob) if a["id"] == key)
        self.assertEqual(item["lots"], [["garage", 4], ["Appartement", 3]])
        self.assertEqual(self.totals(self.family).dollars["property"], D("111345.67"))
        self.book.delete_asset(self.bob, key)
        self.assertEqual(self.totals(self.family).total, 180000)

    def test_rates(self):
        self.book.save_currency("gbp", "Livre sterling", "£")
        self.assertEqual(self.totals(self.family).missing, ())
        self.book.save_asset(self.bob, "cash", "2020-03-15", "0,05", "GBP")
        preview = self.totals(self.family)
        self.assertIsNone(preview.total)
        self.assertEqual(preview.dollars, {})
        self.assertEqual(preview.missing, ("GBP",))
        self.book.save_currency("GBP", "Livre sterling", "£", "1,3", edit=True)
        self.assertEqual(self.totals(self.family).total, D("180000.065"))
        self.assertEqual(money(self.totals(self.family).total, converted=True), "180 000,07 $")
        for code in ["GBP", "USD"]:
            with self.assertRaises(ValueError):
                self.book.delete_currency(code)

    def test_decimals_and_display(self):
        self.assertEqual(number("0,00000001"), D("0.00000001"))
        self.assertEqual(money(D("0.00000001"), "BTC"), "0,00000001 BTC")
        self.assertEqual(percentage(D("0.00001")), "< 0,1 %")
        self.assertEqual(percentage(D("0.99999")), "> 99,9 %")
        for value in ("-10", "0", "1.1.1", "NaN", "1 2", "inf", "1e9", "0,0000000000001"):
            with self.assertRaises(ValueError):
                number(value)

    def test_empty_and_zero(self):
        person = self.book.save_scope("person", "A")
        self.assertEqual(self.totals(person).total, 0)
        self.book.save_asset(person, "cash", "2025-01-01", "0", "USD")
        self.assertEqual(self.totals(person).share("cash"), 0)

    def test_validation(self):
        for kind, attrs in [
            ("metal", {"unit": "kg", "quantity": "0"}),
            ("metal", {"unit": "oz", "quantity": "1"}),
            ("property", {"country": "France", "lots": []}),
            ("property", {"country": "France", "lots": [("Garage", 0)]}),
        ]:
            with self.assertRaises(ValueError):
                self.book.save_asset(self.alice, kind, "2024-01-01", "1", "USD", name="A", **attrs)
        with self.assertRaises(ValueError):
            self.book.save_asset(self.bob, "cash", "2025-02-29", "10", "USD")

    def test_disk_roundtrip_and_backup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "db.sqlite3"
            self.book.backup(path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                self.book.backup(path)
            restored = Ledger(path)
            self.assertEqual(restored.remembered(), self.family)
            self.assertEqual(restored.assets(self.family), self.book.assets(self.family))
            restored.close()


if __name__ == "__main__":
    unittest.main()
