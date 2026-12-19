"""Restaurer une copie vérifiée, sans exécuter son schéma ni remplacer le fichier ouvert."""

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from decimal import Decimal, DecimalException
from pathlib import Path

from .ledger import (
    RENT_TABLES,
    SCHEMA_VERSION,
    TABLES,
    UNITS,
    Ledger,
    check_copy,
    check_integrity,
    clean,
    optional_name,
    summarize,
    valid_day,
)
from .rentals import validate_rentals

INVALID = "Ce fichier n’est pas une sauvegarde complète de Patrimoine."


def counts(book):
    return tuple(
        book.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in ("person", "household", "asset", "outflow", "currency", "lease", "rent_payment", "storage")
    )


def _columns(db, table):
    return [field["name"] for field in db.execute(f'PRAGMA table_xinfo("{table}")')]


def _layout(source, dest, version):
    """N’accepter que les tables et colonnes des versions effectivement distribuées."""
    layout = {name: _columns(dest, name) for name in TABLES}
    if version < 7:
        del layout["storage"]
        layout["asset"].remove("storage_id")
    if version < 5:
        for name in RENT_TABLES:
            del layout[name]
    elif version == 5:
        del layout["lease_choice"]
    if version < 4:
        layout["outflow"].remove("sequence")
        layout["asset"].remove("sequence")
        if version == 3:
            layout["asset"].append("number")
        else:
            del layout["counter"]
            layout["outflow"].remove("description")
        if version == 1:
            del layout["outflow"]
    objects = source.execute(
        "SELECT type,name,sql FROM sqlite_master WHERE type!='index' AND name NOT LIKE 'sqlite_stat%'"
    ).fetchall()
    if {r["name"] for r in objects} != set(layout):
        raise ValueError(INVALID)
    for row in objects:
        table = row["name"]
        if row["type"] != "table" or not row["sql"].upper().startswith("CREATE TABLE "):
            raise ValueError(INVALID)
        if _columns(source, table) != layout[table]:
            raise ValueError(INVALID)
    return layout


def _copy_rows(source, dest, version):
    """Copier uniquement des valeurs dans le schéma de l’application, en ordre de dépendance."""
    layout = _layout(source, dest, version)
    check_integrity(source)
    for table in reversed(TABLES):
        dest.execute(f'DELETE FROM "{table}"')
    for table, names in layout.items():
        if table == "sqlite_sequence":
            # SQLite a mis à jour ces compteurs pendant les insertions précédentes.
            dest.execute("DELETE FROM sqlite_sequence")
        cols = ",".join("sequence" if name == "number" else name for name in names)
        markers = ",".join("?" for _ in names)
        rows = source.execute(f'SELECT {",".join(names)} FROM "{table}" ORDER BY rowid')
        dest.executemany(f'INSERT INTO "{table}" ({cols}) VALUES ({markers})', rows)
    if version < 3:
        dest.execute("UPDATE asset SET sequence=id")


def _require(ok):
    if not ok:
        raise ValueError("La sauvegarde contient des données incohérentes.")


def _decimal(value, *, zero=False):
    # Le registre conserve notamment les petites quantités sous forme « 1E-8 ».
    _require(isinstance(value, str) and 0 < len(value) <= 40)
    d = Decimal(value)
    _require(d.is_finite() and d.as_tuple().exponent >= -12 and d.adjusted() < 15)
    _require(d >= 0 if zero else d > 0)


def _lots(raw):
    parts = json.loads(raw)
    _require(isinstance(parts, list) and parts)
    seen = set()
    for part in parts:
        _require(isinstance(part, list) and len(part) == 2)
        name, count = part
        _require(clean(name, "Le type", 48) == name and name.casefold() not in seen)
        _require(type(count) is int and 1 <= count <= 999999)
        seen.add(name.casefold())


def _validate(book):
    """Vérifier les valeurs avant toute conversion, puis rejouer les soldes de tous les profils."""
    db = book.db
    check_integrity(db)
    for table in ("person", "household", "storage"):
        for r in db.execute(f"SELECT * FROM {table}"):
            _require(r["id"] > 0 and clean(r["name"], "Le nom", 48) == r["name"])
            _require(r["name"].casefold() == r["folded"])
    for r in db.execute("SELECT * FROM currency"):
        _require(re.fullmatch("[A-Z]{3}", r["code"]))
        clean(r["name"], "La devise", 48)
        clean(r["symbol"], "Le symbole", 6)
        if r["rate"] is not None:
            _decimal(r["rate"])
    codes = book.currencies()
    _require("USD" in codes and codes["USD"]["rate"] == 1)
    limits = dict(db.execute("SELECT person,last_number FROM counter"))
    _require(all(type(n) is int and n >= 0 for n in limits.values()))
    for r in db.execute("SELECT name,seq FROM sqlite_sequence"):
        _require(r["name"] in ("asset", "outflow", "person", "household", "lease", "storage"))
        _require(type(r["seq"]) is int and r["seq"] >= 0)
    used = set()
    for debit, query in (
        (False, "SELECT * FROM asset"),
        (
            True,
            """SELECT o.*,a.person,a.kind,a.lots AS original_lots FROM outflow o
                   JOIN asset a ON a.id=o.asset_id""",
        ),
    ):
        for row in db.execute(query):
            person, seq = row["person"], row["sequence"]
            _require(row["id"] > 0 and type(seq) is int and 0 < seq <= limits.get(person, 0))
            _require((person, seq) not in used)
            used.add((person, seq))
            _require(valid_day(row["day"]) == row["day"])
            kind = row["kind"]
            if debit:
                optional_name(row["description"])
            elif kind == "cash":
                optional_name(row["name"])
            else:
                clean(row["name"], "Le nom")
            if kind == "property":
                _lots(row["lots"])
                if not debit:
                    clean(row["country"], "Le pays")
            else:
                _require(row["lots"] is None)
            if kind == "metal":
                _decimal(row["quantity"])
                if not debit:
                    _require(row["unit"] in UNITS)
            else:
                _require(row["quantity"] is None)
            manual = debit and kind == "property" and len(json.loads(row["original_lots"])) > 1
            if not debit or kind == "cash" or manual:
                _decimal(row["amount"], zero=not debit or manual)
            else:
                _require(row["amount"] is None)
    for scope in book.scopes():
        if scope.kind == "person":
            summarize(book.assets(scope), codes)
        else:
            _require(len(scope.members) >= 2)
    validate_rentals(book)
    book.remembered()


def read_backup(path, current=None):
    """Préparer en mémoire la copie qui sera prévisualisée puis restaurée, sans toucher à l’original."""
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError(INVALID)
    if current and current.path != ":memory:" and path.samefile(current.path):
        raise ValueError("Choisissez une sauvegarde distincte de la base en cours.")
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
        raise ValueError("Choisissez un export terminé, hors utilisation.")
    with path.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise ValueError("Sélectionnez le fichier .sqlite3 créé par Patrimoine.")
    staged = Ledger()
    try:
        uri = path.as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as src, staged.db:
            src.row_factory = sqlite3.Row
            src.execute("PRAGMA trusted_schema=OFF")
            src.execute("PRAGMA query_only=ON")
            version = src.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise ValueError("Cette sauvegarde nécessite une version plus récente de Patrimoine.")
            if version < 1:
                raise ValueError(INVALID)
            _copy_rows(src, staged.db, version)
            if version < 4:
                staged.complete_history(version)
            if version == SCHEMA_VERSION:
                check_copy(src, staged.db)
            _validate(staged)
        return staged
    except Exception as exc:
        staged.close()
        if isinstance(
            exc,
            (
                sqlite3.Error,
                TypeError,
                KeyError,
                AttributeError,
                IndexError,
                DecimalException,
                OverflowError,
                RecursionError,
                UnicodeError,
            ),
        ):
            raise ValueError(INVALID) from exc
        raise


def revision(book):
    return book.data_version(), book.db.total_changes


def restore(book, staged, expected, safety_folder=None):
    """Sauvegarder l’état actuel, puis tout remplacer ou tout annuler dans la même transaction."""
    if book is staged or book.db.in_transaction or revision(book) != expected:
        raise ValueError("Les données ont changé. Relancez l’import.")
    folder = Path(safety_folder) if safety_folder else Path(book.path).parent / "sauvegardes"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    safety = folder / datetime.now().strftime("avant-import-%Y%m%d-%H%M%S-%f.sqlite3")
    book.backup(safety)
    with book.db:
        book.db.execute("BEGIN IMMEDIATE")
        if revision(book) != expected:
            raise ValueError("Les données ont changé. Relancez l’import.")
        _copy_rows(staged.db, book.db, SCHEMA_VERSION)
        check_copy(staged.db, book.db)
        _validate(book)
    return safety
