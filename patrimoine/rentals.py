"""Locations et règlements. Les biens du registre sont consultés en lecture seule."""

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from .ledger import clean, number, valid_day

MONTHS = (
    "Janvier",
    "Février",
    "Mars",
    "Avril",
    "Mai",
    "Juin",
    "Juillet",
    "Août",
    "Septembre",
    "Octobre",
    "Novembre",
    "Décembre",
)


@dataclass(frozen=True)
class Unit:
    asset_id: int
    kind: str
    serial: int
    name: str
    country: str

    @property
    def key(self):
        return self.asset_id, self.kind.casefold(), self.serial

    @property
    def title(self):
        return f"{self.name} · {self.kind} {self.serial}"


@dataclass(frozen=True)
class Lease:
    id: int
    person: int
    tenant: str
    start: str
    release: str | None
    net: Decimal
    tax: Decimal
    code: str
    units: tuple
    payments: dict

    @property
    def total(self):
        return self.net + self.tax

    @property
    def last_month(self):
        if self.release:
            return (date.fromisoformat(self.release) - timedelta(days=1)).isoformat()[:7]
        return None

    def includes(self, month):
        return self.start[:7] <= month and (not self.release or month <= self.last_month)

    def state(self, day):
        if day < self.start:
            return "À venir"
        if self.release and day >= self.release:
            return "Terminée"
        return "En cours"

    def months(self, year):
        """Échéances de l'export, y compris les années de loyers payés d'avance."""
        last = self.last_month
        if not last:
            through = max(str(year), self.start[:4], *(m[:4] for m in self.payments))
            last = through + "-12"
        for y in range(int(self.start[:4]), int(last[:4]) + 1):
            for m in range(1, 13):
                month = f"{y:04d}-{m:02d}"
                if self.includes(month):
                    yield month


def leases(book, scope=None):
    """Lire les fiches par propriétaire, indépendamment de la présence actuelle des biens."""
    params = ()
    where = ""
    if scope is not None:
        if scope.kind == "group":
            where = " WHERE person IN (SELECT person FROM member WHERE household=?)"
        else:
            where = " WHERE person=?"
        params = (scope.id,)
    units = defaultdict(list)
    paid = defaultdict(dict)
    for r in book.db.execute(
        "SELECT u.* FROM lease_unit u JOIN lease l ON l.id=u.lease_id" + where + " ORDER BY u.rowid", params
    ):
        units[r["lease_id"]].append(Unit(r["asset_id"], r["kind"], r["serial"], r["name"], r["country"]))
    for r in book.db.execute(
        "SELECT p.* FROM rent_payment p JOIN lease l ON l.id=p.lease_id" + where, params
    ):
        paid[r["lease_id"]][r["month"]] = r["paid_on"]
    return [
        Lease(
            r["id"],
            r["person"],
            r["tenant"],
            r["start"],
            r["release"],
            Decimal(r["net"]),
            Decimal(r["tax"]),
            r["code"],
            tuple(units[r["id"]]),
            paid[r["id"]],
        )
        for r in book.db.execute("SELECT * FROM lease" + where + " ORDER BY start DESC, id DESC", params)
    ]


@dataclass(frozen=True)
class Stock:
    """Une ligne de lot. Les grands lots sont parcourus à la demande."""

    asset: dict
    kind: str
    count: int
    occupied: dict

    @property
    def key(self):
        return self.asset["id"], self.kind.casefold()

    def unit(self, serial):
        return Unit(self.asset["id"], self.kind, serial, self.asset["name"], self.asset["country"])

    def serials(self):
        # Une sortie du registre ne désigne pas le numéro du bien. Conserver en priorité
        # les numéros loués et compléter avec les premiers numéros libres.
        if len(self.occupied) >= self.count:
            yield from sorted(self.occupied)[: self.count]
            return
        free = self.count - len(self.occupied)
        reserved = iter(sorted(self.occupied))
        taken = next(reserved, None)
        for k in range(1, self.count + 1):
            if k == taken:
                yield k
                taken = next(reserved, None)
            elif free:
                yield k
                free -= 1
            else:
                break
        if taken:
            yield taken
            yield from reserved


def inventory(entries, records, day):
    busy = defaultdict(dict)
    for lease in records:
        if lease.state(day) == "En cours":
            for u in lease.units:
                busy[u.key[:2]][u.serial] = lease
    return [
        Stock(a, kind, n, busy[a["id"], kind.casefold()])
        for a in entries
        if a["kind"] == "property"
        for kind, n in a["balance"]["lots"]
        if n
    ]


def _period(start, release):
    if valid_day(start) != start or (
        release is not None and (valid_day(release) != release or release <= start)
    ):
        raise ValueError("Le premier jour libre doit être postérieur au début de la location.")


def _values(tenant, start, release, net, tax, code):
    _period(start, release)
    code = code.strip().upper()
    if not re.fullmatch("[A-Z]{3}", code):
        raise ValueError("Indiquez une devise sur trois lettres, par exemple EUR.")
    return (
        clean(tenant, "Le nom du locataire", 100),
        start,
        release,
        number(net, "Le loyer HT", zero=True),
        number(tax or "0", "La TVA", zero=True),
        code,
    )


def _check_booking(records, units, start, release, excluding=None):
    chosen = {u.key for u in units}
    if not units or len(chosen) != len(units):
        raise ValueError("Sélectionnez au moins un bien, une seule fois chacun.")
    for other in records:
        if (
            other.id == excluding
            or (other.release and other.release <= start)
            or (release and release <= other.start)
        ):
            continue
        for u in other.units:
            if u.key in chosen:
                raise ValueError(f"{u.title} est déjà loué sur cette période. Vérifiez les dates.")


def _current(records, previous):
    found = next((x for x in records if x.id == previous.id), None)
    if found != previous:
        raise ValueError("Cette location a changé. Rouvrez sa fiche.")


def save_lease(book, scope, units, tenant, start, net, tax="", code="EUR", release=None, previous=None):
    """Revérifier le profil, les dates et les biens sous verrou avant d'inscrire une location."""
    owner = book._owner(scope)
    values = _values(tenant, start, release, net, tax, code)
    args = (*values[:3], str(values[3]), str(values[4]), values[5])
    units = tuple(units)
    with book.db:
        book.db.execute("BEGIN IMMEDIATE")
        records = leases(book, scope)
        if previous is not None:
            _current(records, previous)
            if units != previous.units:
                raise ValueError("Les biens d’une location enregistrée sont fixes.")
            if start != previous.start:
                purchased = {a["id"]: a["day"] for a in book.assets(scope) if a["kind"] == "property"}
                if any(start < purchased.get(u.asset_id, start) for u in units):
                    raise ValueError("La location ne peut pas commencer avant l’achat du bien.")
            if any(m < start[:7] or (release and m + "-01" >= release) for m in previous.payments):
                raise ValueError(
                    "Ces dates excluent un mois payé. Vérifiez ses règlements avant de continuer."
                )
            _check_booking(records, units, start, release, previous.id)
            book.db.execute(
                "UPDATE lease SET tenant=?, start=?, release=?, net=?, tax=?, code=? WHERE id=? AND person=?",
                (*args, previous.id, owner),
            )
            return previous.id
        _check_booking(records, units, start, release)
        stock = {block.key: block for block in inventory(book.assets(scope), records, start)}
        for u in units:
            block = stock.get(u.key[:2])
            if (
                not block
                or u != block.unit(u.serial)
                or type(u.serial) is not int
                or u.serial not in block.serials()
            ):
                raise ValueError("Ce bien n’est plus disponible pour ce profil. Rouvrez la liste.")
            if start < block.asset["day"]:
                raise ValueError(f"{u.title} n’était pas encore acquis à la date de début.")
        key = book.db.execute(
            "INSERT INTO lease(person,tenant,start,release,net,tax,code) VALUES (?,?,?,?,?,?,?)",
            (owner, *args),
        ).lastrowid
        book.db.executemany(
            "INSERT INTO lease_unit(lease_id,asset_id,kind,serial,name,country) VALUES(?,?,?,?,?,?)",
            ((key, u.asset_id, u.kind, u.serial, u.name, u.country) for u in units),
        )
        return key


def set_paid(book, scope, lease, month, paid, paid_on=None):
    """Une ligne par mois payé. La date de règlement reste facultative et indépendante du mois."""
    book._owner(scope)
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or not lease.includes(month):
        raise ValueError("Ce mois se situe hors de la location.")
    if paid_on is not None:
        paid_on = valid_day(paid_on)
    with book.db:
        book.db.execute("BEGIN IMMEDIATE")
        _current(leases(book, scope), lease)
        if paid:
            book.db.execute(
                """INSERT INTO rent_payment(lease_id,month,paid_on) VALUES(?,?,?)
                ON CONFLICT(lease_id,month) DO UPDATE SET paid_on=excluded.paid_on""",
                (lease.id, month, paid_on),
            )
        else:
            book.db.execute("DELETE FROM rent_payment WHERE lease_id=? AND month=?", (lease.id, month))
    updated = dict(lease.payments)
    if paid:
        updated[month] = paid_on
    else:
        updated.pop(month, None)
    return replace(lease, payments=updated)


def validate_rentals(book):
    """Contrôler aussi les locations passées dont le lot a pu quitter le patrimoine."""

    def require(ok):
        if not ok:
            raise ValueError("La sauvegarde contient une location incohérente.")

    assets = dict(book.db.execute("SELECT id,person FROM asset"))
    for net, tax in book.db.execute("SELECT net,tax FROM lease"):
        for amount in (net, tax):
            require(isinstance(amount, str) and 0 < len(amount) <= 40)
            value = Decimal(amount)
            require(
                value.is_finite()
                and value >= 0
                and value.as_tuple().exponent >= -12
                and value.adjusted() < 15
            )
    next_start = {}
    for lease in leases(book):
        require(
            lease.id > 0
            and lease.tenant == clean(lease.tenant, "Le locataire", 100)
            and re.fullmatch("[A-Z]{3}", lease.code)
        )
        _period(lease.start, lease.release)
        require(lease.units)
        for u in lease.units:
            require(
                type(u.asset_id) is int
                and u.asset_id > 0
                and assets.get(u.asset_id, lease.person) == lease.person
            )
            require(type(u.serial) is int and 1 <= u.serial <= 999999)
            require(
                u.kind == clean(u.kind, "Le type", 48)
                and u.name == clean(u.name, "Le nom")
                and u.country == clean(u.country, "Le pays")
            )
            if u.key in next_start:
                require(lease.release and lease.release <= next_start[u.key])
            next_start[u.key] = lease.start
        for month, day in lease.payments.items():
            require(re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) and lease.includes(month))
            require(day is None or valid_day(day) == day)
