"""Registre local, validations et calculs indépendants de Qt."""

import json
import os
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

TITLES = {
    "property": "Immobilier",
    "cash": "Numéraire",
    "metal": "Métaux / Cryptomonnaies",
}
UNITS = ("g", "kg", "unité")
ZERO = Decimal(0)
CENT = Decimal("0.01")


def data_path():
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return root / "patrimoine" / "patrimoine.sqlite3"


def clean(value, label, limit=80):
    value = " ".join(value.split())
    if not value or len(value) > limit:
        raise ValueError(f"{label} doit contenir entre 1 et {limit} caractères.")
    return value


def number(raw, label="Le montant", *, zero=False, places=12):
    s = str(raw).strip().replace(",", ".")
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+)(?:\.[0-9]+)?", s):
        raise ValueError(f"{label} doit être un nombre positif, par exemple 12,50.")
    s = re.sub(r"\s", "", s)
    whole, _, decimals = s.partition(".")
    if len(whole) > 15 or len(decimals) > places:
        raise ValueError(f"{label} accepte 15 chiffres avant la virgule et {places} après.")
    n = Decimal(s)
    if not zero and not n:
        raise ValueError(f"{label} doit être supérieur à zéro.")
    return n


def plain(value):
    s = format(value, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return (s or "0").replace(".", ",")


def money(amount, symbol="$", *, converted=False):
    """Conserver les décimales saisies. Arrondir les conversions à l'affichage."""
    with localcontext() as ctx:
        ctx.prec = 80
        if converted:
            if 0 < amount < CENT:
                return f"< 0,01 {symbol}"
            amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
        whole, _, decimals = plain(amount).partition(",")
        integer = f"{int(whole):,}".replace(",", " ")
        return f"{integer},{decimals.ljust(2, '0')} {symbol}"


def percentage(fraction):
    if 0 < fraction < Decimal("0.001"):
        return "< 0,1 %"
    if Decimal("0.999") < fraction < 1:
        return "> 99,9 %"
    return plain((fraction * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + " %"


@dataclass(frozen=True)
class Scope:
    kind: str
    id: int
    name: str
    members: tuple


@dataclass(frozen=True)
class Summary:
    balances: dict
    by_kind: dict
    missing: tuple
    total: Decimal | None
    dollars: dict

    def share(self, kind):
        if self.total is None:
            return None
        return self.dollars[kind] / self.total if self.total else ZERO


def summarize(assets, currencies):
    """Un prix par fiche, un seul arrondi à l'affichage. Aucun total partiel."""
    balances = dict.fromkeys(currencies, ZERO)
    by_kind = {}
    usd = defaultdict(Decimal)
    with localcontext() as ctx:
        ctx.prec = 80
        for item in assets:
            code, kind, value = item["code"], item["kind"], item["amount"]
            balances[code] += value
            by_kind.setdefault(kind, defaultdict(Decimal))[code] += value
            rate = currencies[code]["rate"]
            if rate is not None:
                usd[kind] += value * rate
            else:
                usd[kind] += ZERO
        missing = tuple(k for k, v in balances.items() if v and currencies[k]["rate"] is None)
        if missing:
            return Summary(balances, by_kind, missing, None, {})
        return Summary(balances, by_kind, (), sum(usd.values(), ZERO), dict(usd))


SCHEMA = """
CREATE TABLE IF NOT EXISTS person(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, folded TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS household(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, folded TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS member(
    household INTEGER NOT NULL REFERENCES household ON DELETE CASCADE,
    person INTEGER NOT NULL REFERENCES person ON DELETE RESTRICT,
    PRIMARY KEY(household, person));
CREATE TABLE IF NOT EXISTS currency(
    code TEXT PRIMARY KEY, name TEXT NOT NULL, symbol TEXT NOT NULL, rate TEXT);
INSERT OR IGNORE INTO currency VALUES ('USD', 'Dollar américain', '$', '1');
CREATE TABLE IF NOT EXISTS asset(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person INTEGER NOT NULL REFERENCES person ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK(kind IN ('property','cash','metal')),
    name TEXT NOT NULL, day TEXT NOT NULL, amount TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES currency ON DELETE RESTRICT,
    quantity TEXT, unit TEXT, country TEXT, lots TEXT);
CREATE INDEX IF NOT EXISTS owner ON asset(person, day);
CREATE TABLE IF NOT EXISTS preference(key TEXT PRIMARY KEY, value TEXT NOT NULL);
PRAGMA user_version=1;
"""


class Ledger:
    def __init__(self, path=":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            path = Path(path)
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600, exist_ok=True)
            path.chmod(0o600)
        self.db = sqlite3.connect(self.path, timeout=3)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] > 1:
            self.db.close()
            raise ValueError("Cette base nécessite une version plus récente de Patrimoine.")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def backup(self, path):
        target = Path(path)
        target.touch(mode=0o600, exist_ok=False)
        try:
            copy = sqlite3.connect(target)
            try:
                self.db.backup(copy)
            finally:
                copy.close()
        except Exception:
            target.unlink(missing_ok=True)
            raise

    def scopes(self):
        users = [
            Scope("person", r["id"], r["name"], (r["id"],))
            for r in self.db.execute("SELECT * FROM person ORDER BY folded")
        ]
        groups = []
        for r in self.db.execute("SELECT * FROM household ORDER BY folded"):
            members = self.db.execute(
                "SELECT person FROM member WHERE household=? ORDER BY person", (r["id"],)
            )
            groups.append(Scope("group", r["id"], r["name"], tuple(m[0] for m in members)))
        return users + groups

    def remember(self, scope):
        if scope is not None:
            with self.db:
                self.db.execute(
                    "INSERT OR REPLACE INTO preference VALUES ('scope',?)", (f"{scope.kind}/{scope.id}",)
                )

    def remembered(self):
        row = self.db.execute("SELECT value FROM preference WHERE key='scope'").fetchone()
        options = self.scopes()
        return next(
            (s for s in options if row and row[0] == f"{s.kind}/{s.id}"), options[0] if options else None
        )

    def save_scope(self, kind, name, members=(), key=None):
        table = {"person": "person", "group": "household"}[kind]
        name = clean(name, "Le nom", 48)
        members = sorted(set(members))
        if kind == "group":
            if len(members) < 2:
                raise ValueError("Sélectionnez au moins deux profils différents.")
            ids = {r[0] for r in self.db.execute("SELECT id FROM person")}
            if not set(members) <= ids:
                raise ValueError("Un des profils n’existe plus.")
        with self.db:
            if self.db.execute(
                f"SELECT 1 FROM {table} WHERE folded=? AND id<>?", (name.casefold(), key or -1)
            ).fetchone():
                raise ValueError("Ce nom est déjà utilisé.")
            if key is None:
                key = self.db.execute(
                    f"INSERT INTO {table}(name,folded) VALUES (?,?)", (name, name.casefold())
                ).lastrowid
            elif not self.db.execute(
                f"UPDATE {table} SET name=?, folded=? WHERE id=?", (name, name.casefold(), key)
            ).rowcount:
                raise ValueError("Ce profil ou groupe n’existe plus.")
            if kind == "group":
                self.db.execute("DELETE FROM member WHERE household=?", (key,))
                self.db.executemany("INSERT INTO member VALUES (?,?)", [(key, m) for m in members])
        return Scope(kind, key, name, tuple(members) if kind == "group" else (key,))

    def delete_scope(self, scope):
        with self.db:
            if scope.kind == "group":
                self.db.execute("DELETE FROM household WHERE id=?", (scope.id,))
            else:
                try:
                    self.db.execute("DELETE FROM person WHERE id=?", (scope.id,))
                except sqlite3.IntegrityError:
                    raise ValueError(
                        "Ce profil possède des actifs ou appartient à un groupe. "
                        "Retirez ces liens avant de le supprimer."
                    ) from None

    def currencies(self):
        result = {}
        for r in self.db.execute("SELECT * FROM currency ORDER BY code='USD', code"):
            result[r["code"]] = dict(r, rate=Decimal(r["rate"]) if r["rate"] else None)
        return result

    def save_currency(self, code, name, symbol="", rate="", *, edit=False):
        code = code.strip().upper()
        if not re.fullmatch("[A-Z]{3}", code):
            raise ValueError("Saisissez un code de trois lettres, par exemple EUR.")
        if code == "USD":
            raise ValueError("Le dollar américain est la devise de référence.")
        name = clean(name, "Le nom", 48)
        symbol = clean(symbol.strip() or code, "Le symbole", 6)
        price = str(number(rate, "Le taux")) if str(rate).strip() else None
        with self.db:
            if edit:
                if not self.db.execute(
                    "UPDATE currency SET name=?,symbol=?,rate=? WHERE code=?", (name, symbol, price, code)
                ).rowcount:
                    raise ValueError("Devise introuvable.")
            else:
                try:
                    self.db.execute("INSERT INTO currency VALUES (?,?,?,?)", (code, name, symbol, price))
                except sqlite3.IntegrityError:
                    raise ValueError("Cette devise existe déjà.") from None
        return code

    def delete_currency(self, code):
        if code == "USD":
            raise ValueError("Impossible de supprimer la devise de référence.")
        with self.db:
            try:
                self.db.execute("DELETE FROM currency WHERE code=?", (code,))
            except sqlite3.IntegrityError:
                raise ValueError("Cette devise est utilisée par un actif.") from None

    def assets(self, scope):
        if scope is None:
            return []
        if scope.kind == "group":
            where = "p.id IN (SELECT person FROM member WHERE household=?)"
        else:
            where = "p.id=?"
        rows = self.db.execute(
            f"""SELECT a.*, p.name AS owner, c.name AS currency_name
                               FROM asset a JOIN person p ON p.id=a.person
                               JOIN currency c ON c.code=a.code WHERE {where}
                               ORDER BY day DESC, a.id DESC""",
            (scope.id,),
        )
        return [
            dict(
                r,
                amount=Decimal(r["amount"]),
                quantity=Decimal(r["quantity"]) if r["quantity"] else None,
                lots=json.loads(r["lots"]) if r["lots"] else [],
            )
            for r in rows
        ]

    @staticmethod
    def _owner(scope):
        if not scope or scope.kind != "person":
            raise ValueError("Sélectionnez un profil individuel pour modifier ses actifs.")
        return scope.id

    def save_asset(
        self,
        scope,
        kind,
        day,
        amount,
        code,
        *,
        name="",
        quantity="",
        unit="",
        country="",
        lots=(),
        key=None,
    ):
        owner = self._owner(scope)
        if kind not in TITLES or code not in self.currencies():
            raise ValueError("Vérifiez la catégorie et la devise.")
        try:
            day = date.fromisoformat(day).isoformat()
        except ValueError:
            raise ValueError("Date incorrecte.") from None
        value = number(amount, "Le montant", zero=True)
        name = "" if kind == "cash" else clean(name, "Le nom")
        qty = measure = place = parts = None
        if kind == "metal":
            qty = str(number(quantity, "La quantité"))
            if unit not in UNITS:
                raise ValueError("Unité incorrecte.")
            measure = unit
        if kind == "property":
            place = clean(country, "Le pays")
            if not lots:
                raise ValueError("Ajoutez au moins un type de bien.")
            items = {}
            for label, count in lots:
                label = clean(label, "Le type de bien", 48)
                if type(count) is not int or count < 1:
                    raise ValueError("Chaque nombre de biens doit être un entier positif.")
                k = label.casefold()
                items[k] = (label, items.get(k, ("", 0))[1] + count)
                if items[k][1] > 999999:
                    raise ValueError("Le nombre de biens par type est limité à 999 999.")
            parts = json.dumps(list(items.values()), ensure_ascii=False)
        args = (kind, name, day, str(value), code, qty, measure, place, parts, owner)
        with self.db:
            if key is None:
                return self.db.execute(
                    """INSERT INTO asset(kind,name,day,amount,code,quantity,
                    unit,country,lots,person) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    args,
                ).lastrowid
            if not self.db.execute(
                """UPDATE asset SET kind=?,name=?,day=?,amount=?,code=?,
                    quantity=?,unit=?,country=?,lots=? WHERE person=? AND id=?""",
                args + (key,),
            ).rowcount:
                raise ValueError("Cet actif n’appartient pas au profil sélectionné.")
            return key

    def delete_asset(self, scope, key):
        with self.db:
            if not self.db.execute(
                "DELETE FROM asset WHERE person=? AND id=?", (self._owner(scope), key)
            ).rowcount:
                raise ValueError("Actif introuvable pour ce profil.")
