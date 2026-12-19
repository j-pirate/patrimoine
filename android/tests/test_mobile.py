"""Contrôles du contrat entre Android et le même registre que sur Linux."""

import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from mobile import Mobile

from patrimoine.example import example
from patrimoine.ledger import check_copy
from patrimoine.movements import movements
from patrimoine.transfer import counts, read_backup


class MobileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.phone = Mobile(self.root)
        self.addCleanup(self.phone.close)

    def send(self, action, *, ok=True, file=None, **data):
        result = json.loads(self.phone.request(action, json.dumps(data), file))
        self.assertEqual(result["ok"], ok, result.get("error"))
        return result["data"] if ok else result["error"]

    def profile(self, name="Alice"):
        return self.send("profile", kind="person", name=name)["state"]["active"]["id"]

    def cash(self, day, value, code="USD", name=""):
        return self.send("entry", kind="cash", day="2026-02-" + day, amount=value, code=code, name=name)[
            "id"
        ]

    def test_history_is_limited_to_the_selected_profile_or_group(self):
        self.assertIsNone(self.send("state")["state"]["history"])
        family = self.send("demo")["state"]
        self.assertEqual(family["history"]["year"], int(family["today"][:4]))
        self.assertEqual(len(family["history"]["points"]), 12)
        data = self.send("history", year=2025, span=5)
        self.assertEqual(data["range"], "2021 – 2025")
        self.assertEqual(data["points"][-1]["usd"], "229 500,00 $")
        self.assertEqual(self.send("state")["state"], family)
        self.send("select", kind="person", key=1)
        data = self.send("history", year=2025, span=10)
        self.assertEqual(len(data["points"]), 10)
        self.assertEqual(data["points"][-1]["usd"], "178 500,00 $")
        self.send("history", year=2025, span=2, ok=False)

    def test_fifo_numbers_and_correction(self):
        self.profile()
        first = self.cash("02", "150", name="Épargne")
        self.send("exit", entry=first, day="2026-02-04", amount="50")
        second = self.cash("05", "200")
        params = dict(entry=second, day="2026-02-06", amount="101")
        self.assertEqual(self.send("limit", **params), {"amount": "300"})
        result = self.send("exit", **params, description="Courses")
        self.assertNotIn("allocations", result["state"]["journal"][0])
        self.send("exit", key=result["id"], entry=first, day="2026-02-06", amount="305", ok=False)
        self.cash("01", "30")
        journal = self.phone.state()["journal"]
        self.assertEqual([x["number"] for x in journal], [5, 4, 3, 2, 1])
        self.assertEqual(journal[0]["description"], "Courses")
        self.assertNotIn("balance", journal[1])
        book = self.phone.book
        rows = movements(book.assets(book.remembered()))
        self.assertEqual(rows[0]["allocations"], ((first, 2, 101),))
        self.assertEqual(rows[1]["balance"]["amount"], 200)

    def test_currency_keeps_originals(self):
        self.profile()
        self.cash("01", "0,123456789012")
        currency = dict(code="EUR", name="Euro", symbol="€")
        self.send("currency", **currency, edit=False, rate="")
        key = self.cash("02", "100", "EUR")
        before = self.send("exit", entry=key, amount="1", day="2026-02-02")["state"]
        self.assertIsNone(before["summary"]["total"])
        for rate, total in [("1,1", "109,02 $"), ("1.20", "118,92 $")]:
            after = self.send("currency", **currency, edit=True, rate=rate)["state"]
            self.assertEqual(after["summary"]["total"], total)
            self.assertEqual(before["journal"], after["journal"])
            self.assertEqual(before["summary"]["balances"], after["summary"]["balances"])

    def test_storage_picker_and_limit_share_the_same_pool(self):
        self.profile()
        bank = self.send("storage", name="Banque HSBC")["id"]
        safe = self.send("storage", name="Coffre-fort maison")["id"]
        entry = dict(kind="cash", day="2026-02-01", code="USD")
        key = self.send("entry", **entry, amount="10", storage_id=bank)["id"]
        self.send("entry", **entry, amount="900", storage_id=safe)
        self.assertEqual(self.send("limit", entry=key, day="2026-02-02"), {"amount": "10"})
        self.send("exit", entry=key, day="2026-02-02", amount="11", ok=False)
        self.send("exit", entry=key, day="2026-02-02", amount="8")
        places = self.send("storage", key=bank, name="Compte commun")["state"]["stored"]
        self.assertEqual([(s["name"], s["assets"][0]["amount"]) for s in places],
                         [("Coffre-fort maison", "900"), ("Compte commun", "2")])
        self.send("removeStorage", key=bank, ok=False)

    def test_group_and_example_are_isolated(self):
        alice = self.profile()
        self.cash("02", "100")
        bob = self.profile("Bob")
        self.cash("03", "300")
        before = self.send("profile", name="Groupe", kind="group", members=[alice, bob])["state"]
        self.assertEqual([x["number"] for x in before["journal"]], [1, 1])
        self.assertEqual(before["summary"]["total"], "400,00 $")
        self.send("entry", kind="cash", amount="50", day="2026-02-15", code="USD", ok=False)
        self.send("demo")
        self.profile("Essai")
        self.assertEqual(self.send("demo")["state"], before)

    def test_property_and_rent_history(self):
        self.profile()
        key = self.send(
            "entry",
            kind="property",
            name="AB",
            country="France",
            amount="180000",
            lots=[["Garage", 4], ["Appartement", 3]],
            day="2025-01-01",
            code="USD",
        )["id"]
        params = dict(entry=key, day="2025-04-04", amount="10000")
        self.send("exit", **params, lots=[["Garage", 5]], ok=False)
        self.send("exit", **params, lots=[["Garage", 1]])
        journal = self.send("serials", block=0, selected="2-4")["state"]["journal"]
        lease = dict(tenant="Camille", start="2025-05-01", net="870", tax="20", code="EUR")
        units = [[0, 2], [1, 2]]
        i = self.send("lease", units=units, **lease)["id"]
        self.send("lease", units=units, **lease, ok=False)
        self.send("pay", key=i, month="2025-06", date="2025-07-14", paid=True)
        self.send("lease", key=i, **lease, release="2025-06-01", ok=False)
        after = self.send("lease", key=i, **lease, release="2025-07-01")["state"]
        self.assertEqual(after["leases"][0]["payments"], {"2025-06": "2025-07-14"})
        self.assertEqual(after["leases"][0]["last"], "2025-06")
        self.assertEqual(journal, after["journal"])
        self.assertEqual(after["blocks"][0]["selected"], "2-4")

    def test_last_lease_then_profile(self):
        person = self.profile()
        asset = self.send(
            "entry",
            kind="property",
            name="AB",
            country="France",
            lots=[["Garage", 1]],
            amount="10000",
            code="USD",
            day="2023-01-01",
        )["id"]
        lease = self.send(
            "lease",
            units=[[0, 1]],
            tenant="Léa",
            code="USD",
            net="100",
            tax="",
            start="2024-01-01",
            release="2024-02-01",
        )["id"]
        self.send("pay", key=lease, month="2024-01", paid=True, date="2024-01-06")
        self.send("removeEntry", key=asset)
        self.send("removeProfile", kind="person", key=person, ok=False)
        self.assertEqual(self.send("removeLease", key=lease)["state"]["leases"], [])
        state = self.send("removeProfile", kind="person", key=person)["state"]
        self.assertIsNone(state["active"])
        self.assertEqual(state["scopes"], [])

    def test_desktop_round_trip(self):
        self.profile("Avant")
        self.cash("03", "42")
        original = self.phone.state()
        source, copy = self.root / "linux.sqlite3", self.root / "android.sqlite3"
        with closing(example(True)) as linux:
            linux.backup(source)
            preview = self.send("import", file=source)
            self.assertEqual(preview["after"], list(counts(linux)))
            self.assertEqual(original, self.phone.state())
            self.send("restore")
            self.send("sqlite3", file=copy)
            with closing(read_backup(copy)) as restored:
                check_copy(linux.db, restored.db)
            self.send("safety", index=0)
            self.send("restore")
            after = self.phone.state()
            self.assertEqual(original["journal"], after["journal"])
            self.assertEqual(original["scopes"], after["scopes"])

    def test_reject_invalid_or_cancelled_import(self):
        self.profile()
        original = self.phone.state()
        path = self.root / "test.sqlite3"
        path.write_text("pas une base")
        self.send("import", file=path, ok=False)
        path.unlink()
        with closing(example(True)) as linux:
            linux.backup(path)
        self.send("import", file=path)
        self.send("cancel")
        self.send("restore", ok=False)
        self.assertEqual(original, self.phone.state())

    def test_ods_and_rent_export(self):
        self.send("demo")
        for kind in ("ods", "rents"):
            path = self.root / (kind + ".ods")
            self.send(kind, file=path)
            with ZipFile(path) as ods:
                xml = ods.read("content.xml").decode()
                self.assertIn("Camille Durand", xml)
                self.assertEqual("Vacances" in xml, kind == "ods")
