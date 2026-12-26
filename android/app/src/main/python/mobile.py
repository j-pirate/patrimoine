"""Adaptateur pour l'interface Android. Le registre est utilisé sur un seul fil."""

import json
import sqlite3
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from patrimoine.example import example
from patrimoine.history import timeline
from patrimoine.ledger import Ledger, PurchaseDateWarning, money, percentage, summarize, valid_day
from patrimoine.movements import available, cash_bucket, cash_limit, movements, remaining
from patrimoine.rentals import (
    choices,
    choose_serials,
    delete_lease,
    format_serials,
    inventory,
    leases,
    save_lease,
    set_paid,
    unavailable_units,
    validate_period,
)
from patrimoine.spreadsheet import write_ods
from patrimoine.storage import storage_label, stored_assets
from patrimoine.transfer import counts, read_backup, restore, revision


def encode(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(type(value).__name__)


def find(values, key):
    for value in values:
        if value.id == key:
            return value
    raise ValueError("Élément introuvable. Rouvrez la liste.")


def summary_data(items, currencies):
    info = summarize(items, currencies)
    parts = []
    for kind, amounts in info.by_kind.items():
        share = info.share(kind)
        parts.append(
            dict(
                kind=kind,
                amounts=amounts,
                fraction=share,
                share=percentage(share) if share is not None else None,
                usd=money(info.dollars[kind], converted=True) if share is not None else None,
            )
        )
    return dict(
        balances=info.balances,
        missing=info.missing,
        total=money(info.total, converted=True) if info.total is not None else None,
        parts=sorted(parts, key=lambda x: x["fraction"] or 0, reverse=True),
    )


def journal(items):
    for row in movements(items):
        row["linked"] = bool(row.pop("outflows"))
        row["storage_label"] = storage_label(row["storage_name"]) if row["kind"] != "property" else None
        if row["outflow_id"]:
            row.pop("balance")
            row.pop("allocations", None)
        else:
            row["available"] = available(row)
            if row["kind"] == "cash":
                row.pop("balance")
        yield row


class Mobile:
    def __init__(self, directory):
        self.home = Path(directory)
        self.personal = self.book = Ledger(self.home / "patrimoine.sqlite3")
        self.staged = None

    def cancel(self):
        if self.staged:
            self.staged.close()
            self.staged = None

    def close(self):
        self.cancel()
        if self.book is not self.personal:
            self.book.close()
        self.personal.close()

    def stock(self, scope, today):
        items = self.book.assets(scope)
        records = leases(self.book, scope) if scope else []
        blocks = inventory(items, records, today, choices(self.book))
        return items, records, blocks

    def backups(self):
        return sorted((self.home / "sauvegardes").glob("avant-import-*.sqlite3"), reverse=True)

    def state(self):
        book = self.book
        scope = book.remembered()
        today = date.today().isoformat()
        items, records, blocks = self.stock(scope, today)
        currencies = book.currencies()
        return dict(
            demo=book is not self.personal,
            today=today,
            scopes=[asdict(s) for s in book.scopes()],
            active=asdict(scope) if scope else None,
            currencies=currencies,
            storagePlaces=[(key, name, storage_label(name)) for key, name in book.storage_places().items()],
            unlocated=storage_label(None),
            stored=stored_assets(items),
            summary=summary_data(items, currencies),
            history=timeline(items, currencies, today=date.fromisoformat(today)) if items else None,
            journal=list(journal(items)),
            leases=[
                dict(asdict(r), total=r.total, state=r.state(today), last=r.last_month) for r in records
            ],
            blocks=[
                dict(
                    asset=b.asset["id"],
                    kind=b.kind,
                    count=b.count,
                    initial=b.initial,
                    spans=b.spans,
                    selected=format_serials(b.spans),
                    review=b.review,
                    busy={n: r.id for n, r in b.occupied.items() if b.contains(n)},
                )
                for b in blocks
            ],
            backups=[p.name for p in self.backups()] if book is self.personal else [],
        )

    def scope(self, p):
        options = [s for s in self.book.scopes() if s.kind == p["kind"]]
        return find(options, p["key"])

    def limit(self, scope, p):
        entries = self.book.assets(scope)
        item = next((x for x in entries if x["id"] == p["entry"]), None)
        if not item or not scope or scope.kind != "person":
            raise ValueError("Sélectionnez une entrée du profil.")
        key = p.get("key")
        if item["kind"] != "cash":
            return remaining(item, key)
        day = valid_day(p["day"])
        credits = [x for x in entries if x["kind"] == "cash" and cash_bucket(x) == cash_bucket(item)]
        return dict(amount=cash_limit(credits, day, key))

    def lease_availability(self, scope, p):
        self.book._owner(scope)
        start, release = p["start"], p.get("release") or None
        validate_period(start, release)
        _, records, blocks = self.stock(scope, date.today().isoformat())
        requested = {}
        for index, serial in p["units"]:
            if type(index) is not int or not 0 <= index < len(blocks) or type(serial) is not int:
                raise ValueError("Ce lot a changé. Rouvrez la liste des biens.")
            requested.setdefault(index, set()).add(serial)
        return {
            f"{index}/{serial}": issue
            for index, serials in requested.items()
            for serial, issue in unavailable_units(blocks[index], records, start, release, serials).items()
        }

    def change(self, action, p):
        book = self.book
        scope = book.remembered()
        key = p.get("key")
        if action == "demo":
            if book is self.personal:
                self.book = example(True)
            else:
                book.close()
                self.book = self.personal
        elif action == "select":
            book.remember(self.scope(p))
        elif action == "profile":
            book.remember(book.save_scope(p["kind"], p["name"], p.get("members", ()), key))
        elif action == "removeProfile":
            book.delete_scope(self.scope(p))
        elif action == "currency":
            book.save_currency(p["code"], p["name"], p["symbol"], p["rate"], edit=p["edit"])
        elif action == "removeCurrency":
            book.delete_currency(p["code"])
        elif not scope or scope.kind != "person":
            raise ValueError("Sélectionnez un profil individuel.")
        elif action == "storage":
            return book.save_storage(p["name"], key)
        elif action == "removeStorage":
            book.delete_storage(key)
        elif action == "entry":
            return book.save_asset(
                scope,
                p["kind"],
                p["day"],
                p["amount"],
                p["code"],
                key=key,
                name=p.get("name", ""),
                unit=p.get("unit", ""),
                quantity=p.get("quantity", ""),
                country=p.get("country", ""),
                lots=p.get("lots", ()),
                storage_id=p.get("storage_id"),
                confirmed_leases=p.get("confirmed_leases", ()),
            )
        elif action == "exit":
            return book.save_outflow(
                scope,
                p["entry"],
                p["day"],
                key=key,
                amount=p.get("amount", ""),
                quantity=p.get("quantity", ""),
                lots=p.get("lots", ()),
                description=p.get("description", ""),
            )
        elif action == "removeEntry":
            book.delete_asset(scope, key)
        elif action == "removeExit":
            book.delete_outflow(scope, p["entry"], key)
        elif action == "removeLease":
            delete_lease(book, scope, find(leases(book, scope), key))
        elif action == "pay":
            lease = find(leases(book, scope), key)
            set_paid(book, scope, lease, p["month"], p["paid"], p.get("date") or None)
        elif action in ("lease", "serials"):
            _, records, blocks = self.stock(scope, date.today().isoformat())
            if action == "serials":
                choose_serials(book, scope, blocks[p["block"]], p["selected"])
                return
            previous = find(records, key) if key else None
            units = previous.units if previous else [blocks[b].unit(n) for b, n in p["units"]]
            return save_lease(
                book,
                scope,
                units,
                p["tenant"],
                p["start"],
                p["net"],
                p["tax"],
                p["code"],
                p.get("release") or None,
                previous,
            )
        else:
            raise ValueError("Commande inconnue.")

    def export(self, kind, path):
        # Le chemin temporaire vient uniquement de l'activité Android.
        if kind == "sqlite3":
            self.book.backup(path)
        elif kind == "ods":
            write_ods(self.book, path)
        elif kind == "rents" and self.book.remembered():
            write_ods(self.book, path, rental_scope=self.book.remembered())
        else:
            raise ValueError("Choisissez une sauvegarde ou un classeur.")

    def preview(self, path):
        if self.book is not self.personal:
            raise ValueError("Quittez l’exemple pour importer.")
        self.cancel()
        self.expected = revision(self.book)
        self.staged = read_backup(path, self.book)
        return dict(before=counts(self.book), after=counts(self.staged))

    def dispatch(self, action, p):
        if action == "history":
            scope = self.book.remembered()
            return timeline(self.book.assets(scope), self.book.currencies(), p["year"], p["span"])
        if action == "limit":
            return self.limit(self.book.remembered(), p)
        if action == "leaseAvailability":
            return self.lease_availability(self.book.remembered(), p)
        if action == "safety":
            return self.preview(self.backups()[p["index"]])
        if action == "cancel":
            self.cancel()
            return
        if action == "restore":
            if not self.staged or self.book is not self.personal:
                raise ValueError("Sélectionnez à nouveau la sauvegarde.")
            restore(self.book, self.staged, self.expected)
            self.cancel()
        elif action != "state":
            if self.staged:
                raise ValueError("Confirmez ou annulez l’import en cours.")
            result = self.change(action, p)
            return dict(state=self.state(), id=result)
        return dict(state=self.state())

    def request(self, action, payload, path=None):
        """Le troisième argument est réservé au sélecteur de documents natif."""
        try:
            if path is not None:
                data = self.preview(path) if action == "import" else self.export(action, path)
            else:
                data = self.dispatch(action, json.loads(payload))
            return json.dumps(dict(ok=True, data=data), default=encode, separators=(",", ":"))
        except PurchaseDateWarning as exc:
            return json.dumps(dict(ok=False, error=str(exc), purchaseLeases=exc.leases))
        except (ValueError, KeyError, TypeError, IndexError, sqlite3.Error, OSError) as exc:
            message = (
                str(exc)
                if isinstance(exc, ValueError)
                else ("Opération impossible. Vérifiez le fichier, les champs et l’espace disponible.")
            )
            return json.dumps(dict(ok=False, error=message))
