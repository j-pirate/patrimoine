"""Soldes historiques de l’accueil, calculés sur des bases temporaires."""

import unittest
from datetime import date
from decimal import Decimal

from patrimoine.example import example
from patrimoine.history import timeline
from patrimoine.ledger import Ledger, summarize


class History(unittest.TestCase):
    def setUp(self):
        self.book = Ledger()
        self.addCleanup(self.book.close)
        self.alice = self.book.save_scope("person", "Alice")
        self.bob = self.book.save_scope("person", "Bob")
        self.both = self.book.save_scope("group", "Duo", [self.alice.id, self.bob.id])

    def view(self, scope=None, year=None, span=1):
        return timeline(
            self.book.assets(scope or self.alice), self.book.currencies(), year, span, date(2024, 3, 31)
        )

    def test_calendar_leap_day_opening_balance_future_and_year_boundary(self):
        add = self.book.save_asset
        add(self.alice, "cash", "2024-12-31", "40", "USD")
        add(self.alice, "cash", "2025-01-01", "60", "USD")
        add(self.alice, "cash", "2023-12-31", "10", "USD")
        add(self.alice, "cash", "2024-02-29", "15", "USD")
        view = self.view()
        points = view["points"]
        self.assertEqual((view["year"], view["span"], view["selected"]), (2024, 1, 2))
        self.assertEqual(len(points), 12)
        self.assertEqual(points[1]["date"], "2024-02-29")
        self.assertEqual([p["total"] for p in points], [10] + [25] * 10 + [65])
        self.assertEqual([p["projected"] for p in points], [False] * 3 + [True] * 9)
        self.assertEqual(self.view(year=2023)["points"][-1]["total"], 10)

    def test_outflow_split_between_two_entries_is_counted_once(self):
        first = self.book.save_asset(self.alice, "cash", "2023-11-10", "150", "USD")
        self.book.save_outflow(self.alice, first, "2024-01-31", amount="50")
        second = self.book.save_asset(self.alice, "cash", "2024-02-01", "200", "USD")
        self.book.save_outflow(self.alice, second, "2024-03-01", amount="101")
        self.book.save_outflow(self.alice, second, "2024-04-30", amount="199")
        points = self.view()["points"]
        self.assertEqual([p["total"] for p in points[:4]], [100, 300, 199, 0])
        self.assertEqual(points[-1]["parts"], [])
        self.assertEqual(points[-1]["position"], 0)

    def test_group_portfolio_shares_named_metals_and_partial_exits(self):
        add = self.book.save_asset
        add(self.bob, "metal", "2022-01-01", "25", "USD", name="OR", quantity="1", unit="g")
        gold = add(self.alice, "metal", "2020-12-31", "100", "USD", name="Or", quantity="4", unit="g")
        self.book.save_outflow(self.alice, gold, "2023-06-15", quantity="1")
        prop = add(
            self.bob,
            "property",
            "2023-12-31",
            "300",
            "USD",
            name="AB",
            country="France",
            lots=[("Garage", 3)],
        )
        self.book.save_outflow(self.bob, prop, "2024-01-01", lots=[("Garage", 1)])
        add(self.bob, "metal", "2024-03-01", "100", "USD", name="Bitcoin", quantity="1", unit="unité")
        series = self.view(self.both, span=5)
        self.assertEqual(series["range"], "2020 – 2024")
        self.assertEqual([p["total"] for p in series["points"]], [100, 100, 125, 400, 400])
        prior, last = series["points"][-2:]
        self.assertEqual(
            {p["name"]: p["fraction"] for p in prior["parts"]}, {"Immobilier": 0.75, "Or": 0.25}
        )
        self.assertEqual(
            {p["name"]: p["fraction"] for p in last["parts"]},
            {"Immobilier": 0.5, "Or": 0.25, "Bitcoin": 0.25},
        )
        self.assertEqual(self.view()["points"][-1]["total"], 75)
        self.assertEqual(self.view(self.bob)["points"][-1]["total"], 325)
        ten = self.view(self.both, span=10)["points"]
        self.assertEqual(len(ten), 10)
        self.assertEqual([p["total"] for p in ten[-5:]], [100, 100, 125, 400, 400])

    def test_missing_rate_breaks_only_affected_dates_and_rate_updates_are_read_only(self):
        self.book.save_currency("EUR", "Euro", "€")
        self.book.save_asset(self.alice, "cash", "2024-01-25", "15", "USD")
        credit = self.book.save_asset(self.alice, "cash", "2024-02-01", "100", "EUR")
        self.book.save_outflow(self.alice, credit, "2024-03-01", amount="100")
        before = self.book.assets(self.alice)
        a, b, c = self.view()["points"][:3]
        self.assertEqual((a["total"], b["total"], c["total"]), (15, None, 15))
        self.assertEqual((b["parts"], b["position"], b["missing"]), ([], None, ["EUR"]))
        for rate, total in [("1.1", 125), ("1.5", 165)]:
            self.book.save_currency("EUR", "Euro", "€", rate, edit=True)
            self.assertEqual(self.view()["points"][1]["total"], total)
            self.assertEqual(before, self.book.assets(self.alice))

    def test_example_agrees_with_dashboard_without_counting_rent_payments(self):
        book = example(True)
        self.addCleanup(book.close)
        changes = book.db.total_changes
        items = book.assets(book.remembered())
        rates = book.currencies()
        year = timeline(items, rates, 2026, 5, date(2026, 12, 31))
        self.assertEqual([p["total"] for p in year["points"]], [99000, 120000, 133500, 229500, 212450])
        self.assertEqual(year["points"][-1]["total"], summarize(items, rates).total)
        self.assertEqual(book.db.total_changes, changes)

    def test_empty_constant_and_small_amounts(self):
        self.assertTrue(all(p["position"] == 0 for p in self.view()["points"]))
        self.book.save_asset(self.alice, "cash", "2023-12-31", "0.000000000001", "USD")
        for p in self.view()["points"]:
            self.assertEqual(p["total"], Decimal("1e-12"))
            self.assertTrue(0 < p["position"] <= 1)
            self.assertEqual(p["parts"][0]["fraction"], 1)

    def test_invalid_ranges(self):
        for year, span in [(0, 1), (2025, 5), (2024, 2), (4, 5), (2024, True), ("2024", 10)]:
            with self.assertRaises(ValueError):
                self.view(year=year, span=span)
