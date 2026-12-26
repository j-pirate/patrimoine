"""Registre local, validations et calculs indépendants de Qt."""

import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from itertools import zip_longest
from pathlib import Path

from .movements import available, mixed, reconcile, reconcile_portfolio, remaining

TITLES = {
    "property": "Immobilier",
    "cash": "Numéraire",
    "metal": "Métaux / Cryptomonnaies",
}
UNITS = ("g", "kg", "unité")
ZERO = Decimal(0)
CENT = Decimal("0.01")
MAX_WHOLE = 15
SCHEMA_VERSION = 7
RENT_TABLES = ("lease", "lease_unit", "rent_payment", "lease_choice")
TABLES = ("person", "household", "member", "currency", "storage", "asset", "outflow", "preference", "counter",
          *RENT_TABLES, "sqlite_sequence")


def check_integrity(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("La base SQLite est endommagée.")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Des données liées sont manquantes.")


def check_copy(source, target):
    """Comparer toutes les colonnes, y compris les compteurs SQLite, sans charger toute la base."""
    check_integrity(target)
    if target.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
        raise ValueError("La version de la copie est incorrecte.")
    for table in TABLES:
        sql = f'SELECT * FROM "{table}" ORDER BY rowid'
        if any(a != b for a, b in zip_longest(source.execute(sql), target.execute(sql))):
            raise ValueError(f"Copie incomplète dans la table {table}.")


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
    if len(whole) > MAX_WHOLE or len(decimals) > places:
        raise ValueError(f"{label} accepte {MAX_WHOLE} chiffres avant la virgule et {places} après.")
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


class PurchaseDateWarning(ValueError):
    def __init__(self, leases):
        super().__init__("Le début des locations ci-dessous précède la nouvelle date d’achat.")
        self.leases = leases


def summarize(assets, currencies):
    """Valoriser les soldes au coût d’achat. Aucun total partiel."""
    balances = dict.fromkeys(currencies, ZERO)
    by_kind = {}
    usd = defaultdict(Decimal)
    with localcontext() as ctx:
        ctx.prec = 80
        for item in assets:
            if item.get("outflows") and not available(item):
                continue
            code, kind, value = item["code"], item["kind"], item.get("balance", item)["amount"]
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


def valid_day(day):
    try:
        return date.fromisoformat(day).isoformat()
    except (ValueError, TypeError):
        raise ValueError("Date incorrecte.") from None


def optional_name(raw):
    return clean(raw, "Le descriptif", 100) if raw.strip() else ""


def prepare_outflow(item, day, *, amount="", quantity="", lots=(), key=None):
    """Même simulation pour le formulaire et pour l’enregistrement transactionnel."""
    others = [o for o in item["outflows"] if o["id"] != key]
    if key is not None and len(others) == len(item["outflows"]):
        raise ValueError("Cette sortie n’appartient pas à l’entrée choisie.")
    proposed_id = key if key is not None else max((o["id"] for o in others), default=0) + 1
    out = dict(id=proposed_id, day=valid_day(day), amount=None, quantity=None, lots=[])
    if item["kind"] == "cash":
        raise ValueError("Le numéraire est réparti entre les entrées de la devise.")
    if item["kind"] == "metal":
        out["quantity"] = number(quantity, "La quantité")
    else:
        counts = {}
        for label, count in lots:
            if label in counts or type(count) is not int or count < 1:
                raise ValueError("Indiquez un seul nombre positif par type de bien.")
            counts[label] = count
        out["lots"] = [[name, n] for name, n in counts.items()]
        if mixed(item):
            balance = remaining(item, key)
            if all(counts.get(name, 0) == n for name, n in balance["lots"]):
                out["amount"] = balance["amount"]
            elif counts:
                out["amount"] = number(amount, "La part du prix d’achat", zero=True)
    updated = reconcile(item, [*others, out])
    return next(o for o in updated["outflows"] if o["id"] == proposed_id)


SCHEMA = """
BEGIN IMMEDIATE;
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
CREATE TABLE IF NOT EXISTS storage(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, folded TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS asset(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person INTEGER NOT NULL REFERENCES person ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK(kind IN ('property','cash','metal')),
    name TEXT NOT NULL, day TEXT NOT NULL, amount TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES currency ON DELETE RESTRICT,
    quantity TEXT, unit TEXT, country TEXT, lots TEXT);
CREATE INDEX IF NOT EXISTS owner ON asset(person, day);
CREATE TABLE IF NOT EXISTS preference(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outflow(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL REFERENCES asset ON DELETE RESTRICT,
    day TEXT NOT NULL, amount TEXT, quantity TEXT, lots TEXT);
CREATE INDEX IF NOT EXISTS outflow_source ON outflow(asset_id, day);
CREATE TABLE IF NOT EXISTS counter(
    person INTEGER PRIMARY KEY REFERENCES person ON DELETE CASCADE,
    last_number INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS lease(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person INTEGER NOT NULL REFERENCES person ON DELETE RESTRICT,
    tenant TEXT NOT NULL, start TEXT NOT NULL, release TEXT,
    net TEXT NOT NULL, tax TEXT NOT NULL, code TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS lease_owner ON lease(person, start);
-- Conserver le bien tel qu'il a été loué, même après sa sortie du patrimoine.
CREATE TABLE IF NOT EXISTS lease_unit(
    lease_id INTEGER NOT NULL REFERENCES lease ON DELETE CASCADE,
    asset_id INTEGER NOT NULL, kind TEXT NOT NULL, serial INTEGER NOT NULL,
    name TEXT NOT NULL, country TEXT NOT NULL,
    PRIMARY KEY(lease_id, asset_id, kind, serial));
CREATE TABLE IF NOT EXISTS rent_payment(
    lease_id INTEGER NOT NULL REFERENCES lease ON DELETE CASCADE,
    month TEXT NOT NULL, paid_on TEXT,
    PRIMARY KEY(lease_id, month));
-- Seul le choix des numéros encore détenus dépend de la présence du lot.
CREATE TABLE IF NOT EXISTS lease_choice(
    asset_id INTEGER NOT NULL REFERENCES asset ON DELETE CASCADE,
    kind TEXT NOT NULL, serials TEXT NOT NULL,
    PRIMARY KEY(asset_id, kind));
"""


class Ledger:
    def __init__(self, path=":memory:"):
        self.view_version = None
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
        try:
            with self.db:
                self.db.executescript(SCHEMA)
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                if version > SCHEMA_VERSION:
                    raise ValueError("Cette base nécessite une version plus récente de Patrimoine.")
                if version < 4:
                    self._upgrade()
                if version < 7:
                    self.db.execute(
                        """ALTER TABLE asset ADD COLUMN storage_id INTEGER REFERENCES storage ON DELETE RESTRICT
                           CHECK(storage_id IS NULL OR kind IN ('cash', 'metal'))"""
                    )
                if version < 4:
                    self.complete_history(version)
                if version < SCHEMA_VERSION:
                    self.db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        except Exception:
            self.db.close()
            raise

    def _upgrade(self):
        """Migrer dans la transaction ouverte avec le schéma, y compris les anciens journaux."""
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(asset)")}
        if "number" in columns:
            self.db.execute("ALTER TABLE asset RENAME COLUMN number TO sequence")
        elif "sequence" not in columns:
            self.db.execute("ALTER TABLE asset ADD COLUMN sequence INTEGER")
            self.db.execute("UPDATE asset SET sequence=id")
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS by_person ON asset(person,sequence)")
        if "description" not in {r["name"] for r in self.db.execute("PRAGMA table_info(outflow)")}:
            self.db.execute("ALTER TABLE outflow ADD COLUMN description TEXT NOT NULL DEFAULT ''")
        self.db.execute("ALTER TABLE outflow ADD COLUMN sequence INTEGER")

    def complete_history(self, version):
        """Compléter les anciennes données avec les mêmes règles à l’ouverture et à l’import."""
        self.db.execute("""INSERT OR IGNORE INTO counter(person,last_number)
                           SELECT person,max(sequence) FROM asset GROUP BY person""")
        # Avant la 0.1.3, aucun ordre commun aux deux sens n’était enregistré.
        # À date égale, les anciennes entrées précèdent les anciennes sorties.
        old = self.db.execute(
            "SELECT o.id, a.person FROM outflow o JOIN asset a ON a.id=o.asset_id ORDER BY o.id"
        ).fetchall()
        for row in old:
            self.db.execute(
                "UPDATE outflow SET sequence=? WHERE id=?", (self._next_sequence(row["person"]), row["id"])
            )
        if version < 3:
            for profile in self.scopes():
                if profile.kind == "person":
                    self._sync_cash(profile)

    def _next_sequence(self, owner):
        """Ordre de saisie interne et immuable, utilisé uniquement pour départager les dates égales."""
        return self.db.execute(
            """INSERT INTO counter(person,last_number) VALUES (?,1)
               ON CONFLICT(person) DO UPDATE SET last_number=last_number+1
               RETURNING last_number""",
            (owner,),
        ).fetchone()[0]

    def close(self):
        self.db.close()

    def data_version(self):
        """SQLite incrémente cette valeur uniquement pour les autres connexions."""
        return self.db.execute("PRAGMA data_version").fetchone()[0]

    def check_view(self):
        if self.view_version is not None and self.view_version != self.data_version():
            raise ValueError("La base a changé depuis l’affichage. Fermez la fiche et rouvrez la page.")

    @contextmanager
    def writing(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.check_view()
            yield

    def backup(self, path):
        """Créer une copie privée et la rouvrir pour contrôler son contenu avant d’annoncer le succès."""
        if self.db.in_transaction:
            raise ValueError("Terminez l’opération en cours avant de sauvegarder.")
        target = Path(path)
        target.touch(mode=0o600, exist_ok=False)
        try:
            with self.db:
                self.db.execute("BEGIN")
                self.db.execute("SELECT count(*) FROM person").fetchone()  # Figer la vue des données.
                self.check_view()
                with closing(sqlite3.connect(target)) as copy:
                    self.db.backup(copy)
                with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as copy:
                    copy.row_factory = sqlite3.Row
                    check_copy(self.db, copy)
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
            with self.writing():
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
        with self.writing():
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
        with self.writing():
            if scope.kind == "group":
                self.db.execute("DELETE FROM household WHERE id=?", (scope.id,))
            else:
                try:
                    self.db.execute("DELETE FROM person WHERE id=?", (scope.id,))
                except sqlite3.IntegrityError:
                    if self.db.execute("SELECT 1 FROM lease WHERE person=?", (scope.id,)).fetchone():
                        raise ValueError(
                            "Ce profil a encore des locations. Sélectionnez-le puis ouvrez Loyers, "
                            "y compris l’historique. Dans chaque fiche, choisissez « Supprimer la location »."
                        ) from None
                    raise ValueError(
                        "Ce profil a encore des opérations ou appartient à un groupe."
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
        with self.writing():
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
        with self.writing():
            try:
                self.db.execute("DELETE FROM currency WHERE code=?", (code,))
            except sqlite3.IntegrityError:
                raise ValueError("Cette devise est utilisée par un actif.") from None

    def storage_places(self):
        return dict(self.db.execute("SELECT id,name FROM storage ORDER BY folded"))

    def save_storage(self, name, key=None):
        name = clean(name, "Le nom du lieu", 48)
        with self.writing():
            try:
                if key is None:
                    return self.db.execute(
                        "INSERT INTO storage(name,folded) VALUES (?,?)", (name, name.casefold())
                    ).lastrowid
                if not self.db.execute(
                    "UPDATE storage SET name=?,folded=? WHERE id=?", (name, name.casefold(), key)
                ).rowcount:
                    raise ValueError("Lieu de stockage introuvable.")
            except sqlite3.IntegrityError:
                raise ValueError("Un lieu porte déjà ce nom.") from None
        return key

    def delete_storage(self, key):
        with self.writing():
            try:
                self.db.execute("DELETE FROM storage WHERE id=?", (key,))
            except sqlite3.IntegrityError:
                raise ValueError("Ce lieu est utilisé par une entrée du journal.") from None

    def assets(self, scope, key=None):
        """Lire les entrées et leurs sorties dans une même vue cohérente de la base."""
        if scope is None:
            return []
        params = [scope.id]
        if scope.kind == "group":
            where = "p.id IN (SELECT person FROM member WHERE household=?)"
        else:
            where = "p.id=?"
        # Le solde d’une entrée numéraire dépend des autres entrées de sa devise et de son lieu.
        target = key
        rows = self.db.execute(
            f"""SELECT a.*, p.name AS owner, c.name AS currency_name, s.name AS storage_name,
                    o.id AS exit_id, o.sequence AS exit_sequence, o.day AS exit_day, o.amount AS exit_amount,
                    o.quantity AS exit_quantity, o.lots AS exit_lots, o.description AS exit_description
                FROM asset a JOIN person p ON p.id=a.person
                JOIN currency c ON c.code=a.code LEFT JOIN storage s ON s.id=a.storage_id
                LEFT JOIN outflow o ON o.asset_id=a.id
                WHERE {where} ORDER BY a.day DESC, a.id DESC, o.day, o.id""",
            params,
        )
        entries = {}
        exits = defaultdict(list)
        for r in rows:
            key = r["id"]
            if key not in entries:
                item = {field: r[field] for field in r.keys() if not field.startswith("exit_")}
                entries[key] = dict(
                    item,
                    amount=Decimal(r["amount"]),
                    quantity=Decimal(r["quantity"]) if r["quantity"] else None,
                    lots=json.loads(r["lots"]) if r["lots"] else [],
                )
            if r["exit_id"] is not None:
                exits[key].append(
                    dict(
                        id=r["exit_id"],
                        sequence=r["exit_sequence"],
                        anchor=r["id"],
                        description=r["exit_description"],
                        day=r["exit_day"],
                        amount=Decimal(r["exit_amount"]) if r["exit_amount"] is not None else None,
                        quantity=Decimal(r["exit_quantity"]) if r["exit_quantity"] else None,
                        lots=json.loads(r["exit_lots"]) if r["exit_lots"] else [],
                    )
                )
        result = reconcile_portfolio(entries, exits)
        return result if target is None else [x for x in result if x["id"] == target]

    def _sync_cash(self, scope):
        """Valider les soldes datés et conserver comme ancre la première entrée utilisée."""
        for item in self.assets(scope):
            if item["kind"] != "cash":
                continue
            for out in item["outflows"]:
                first = out["allocations"][0][0]
                if first == item["id"] and first != out["anchor"]:
                    self.db.execute("UPDATE outflow SET asset_id=? WHERE id=?", (first, out["id"]))

    def _entry(self, scope, key):
        self._owner(scope)
        if key is None or not (items := self.assets(scope, key)):
            raise ValueError("Entrée introuvable pour ce profil.")
        return items[0]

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
        storage_id=None,
        key=None,
        confirmed_leases=(),
    ):
        owner = self._owner(scope)
        if kind not in TITLES or code not in self.currencies():
            raise ValueError("Vérifiez la catégorie et la devise.")
        day = valid_day(day)
        value = number(amount, "Le montant", zero=True)
        name = optional_name(name) if kind == "cash" else clean(name, "Le nom")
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
        args = (kind, name, day, str(value), code, qty, measure, place, parts, storage_id, owner)
        with self.writing():
            if storage_id is not None and (
                kind == "property" or type(storage_id) is not int or storage_id not in self.storage_places()
            ):
                raise ValueError("Sélectionnez un lieu de stockage valide.")
            if key is None:
                serial = self._next_sequence(owner)
                new_id = self.db.execute(
                    """INSERT INTO asset(kind,name,day,amount,code,quantity,
                    unit,country,lots,storage_id,person,sequence) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    args + (serial,),
                ).lastrowid
                if kind == "cash":
                    self._sync_cash(scope)
                return new_id
            original = self._entry(scope, key)
            if original["outflows"]:
                identity = ("kind", "name", "code", "unit", "country")
                original_name = original["name"] if kind == "cash" else name
                labels = [t for t, _ in json.loads(parts or "[]")]
                if tuple(original[k] for k in identity) != (kind, original_name, code, measure, place) or labels != [
                    t for t, _ in original["lots"]
                ]:
                    raise ValueError("Les sorties liées imposent de conserver l’identité de l’entrée.")
            if (
                original["kind"] == "cash"
                and original["storage_id"] != storage_id
                and any(len(out["allocations"]) > 1 for out in original["outflows"])
            ):
                raise ValueError(
                    "Une sortie utilise plusieurs entrées de ce lieu. "
                    "Pour déplacer le solde, enregistrez une sortie puis une entrée dans le nouveau lieu."
                )
            if kind == original["kind"] == "property" and day > original["day"]:
                affected_leases = tuple(
                    tuple(lease)
                    for lease in self.db.execute(
                        """SELECT DISTINCT l.id, l.tenant, l.start
                           FROM lease l JOIN lease_unit u ON l.id=u.lease_id
                           WHERE l.person=? AND u.asset_id=? AND l.start<?
                           ORDER BY l.start, l.id""",
                        (owner, key, day),
                    )
                )
                if affected_leases and affected_leases != tuple(tuple(lease) for lease in confirmed_leases):
                    raise PurchaseDateWarning(affected_leases)
            if not self.db.execute(
                """UPDATE asset SET kind=?,name=?,day=?,amount=?,code=?,
                    quantity=?,unit=?,country=?,lots=?,storage_id=? WHERE person=? AND id=?""",
                args + (key,),
            ).rowcount:
                raise ValueError("Cet actif n’appartient pas au profil sélectionné.")
            if kind == "cash" or original["kind"] == "cash":
                self._sync_cash(scope)
            else:
                self._entry(scope, key)  # Annuler les corrections incompatibles avec une sortie.
            return key

    def delete_asset(self, scope, key):
        with self.writing():
            if self._entry(scope, key)["outflows"]:
                raise ValueError("Supprimez d’abord les sorties liées à cette entrée.")
            self.db.execute("DELETE FROM asset WHERE person=? AND id=?", (scope.id, key))

    def save_outflow(self, scope, entry_id, day, *, amount="", quantity="", lots=(), key=None, description=""):
        """Revalider le solde sous verrou, même si deux fenêtres ont été ouvertes."""
        with self.writing():
            item = self._entry(scope, entry_id)
            if item["kind"] == "cash":
                values = (valid_day(day), str(number(amount)), optional_name(description), entry_id)
                if key is None:
                    key = self.db.execute(
                        """INSERT INTO outflow(day,amount,description,asset_id,sequence)
                           VALUES (?,?,?,?,?)""",
                        values + (self._next_sequence(scope.id),),
                    ).lastrowid
                elif not self.db.execute("""UPDATE outflow SET day=?,amount=?,description=?
                        WHERE asset_id=? AND id=?""", values + (key,)).rowcount:
                    raise ValueError("Cette sortie ne correspond plus à l’entrée. Rouvrez le journal.")
                self._sync_cash(scope)
                return key
            out = prepare_outflow(item, day, amount=amount, quantity=quantity, lots=lots, key=key)
            manual = mixed(item)
            args = (
                out["day"],
                str(out["amount"]) if manual else None,
                str(out["quantity"]) if out["quantity"] is not None else None,
                json.dumps(out["lots"], ensure_ascii=False) if out["lots"] else None,
                entry_id,
            )
            if key is None:
                return self.db.execute(
                    """INSERT INTO outflow(day,amount,quantity,lots,asset_id,sequence)
                    VALUES (?,?,?,?,?,?)""",
                    args + (self._next_sequence(scope.id),),
                ).lastrowid
            self.db.execute(
                """UPDATE outflow SET day=?, amount=?, quantity=?, lots=?
                            WHERE asset_id=? AND id=?""",
                args + (key,),
            )
            return key

    def delete_outflow(self, scope, entry_id, key):
        with self.writing():
            item = self._entry(scope, entry_id)
            if not self.db.execute(
                "DELETE FROM outflow WHERE asset_id=? AND id=?", (entry_id, key)
            ).rowcount:
                raise ValueError("Cette sortie n’appartient pas à l’entrée choisie.")
            if item["kind"] == "cash":
                self._sync_cash(scope)
