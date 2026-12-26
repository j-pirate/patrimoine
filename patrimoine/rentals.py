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


def parse_serials(text):
    """Lire des intervalles inclusifs sans matérialiser jusqu’à 999 999 numéros."""
    spans = []
    for part in text.split(","):
        match = re.fullmatch(r"([0-9]{1,6})(?: *- *([0-9]{1,6}))?", part.strip())
        if not match:
            raise ValueError("Indiquez les numéros séparés par des virgules, par exemple 1, 3-5.")
        first, last = match.groups()
        spans.append((int(first), int(last or first)))
    result = []
    for lo, hi in sorted(spans):
        if not 1 <= lo <= hi or (result and lo <= result[-1][1]):
            raise ValueError("Vérifiez les numéros et les intervalles. Chaque bien doit figurer une seule fois.")
        if result and lo == result[-1][1] + 1:
            result[-1] = (result[-1][0], hi)
        else:
            result.append((lo, hi))
    return tuple(result)


def format_serials(spans):
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in spans)


def _default_spans(count, preferred):
    """Garder les numéros connus des baux, puis compléter par ordre croissant."""
    prefix = count - len(preferred)
    spans = []
    for n in sorted(preferred):
        if n <= prefix + 1:
            prefix += 1
        elif spans and spans[-1][1] + 1 == n:
            spans[-1] = (spans[-1][0], n)
        else:
            spans.append((n, n))
    if prefix:
        spans.insert(0, (1, prefix))
    return tuple(spans)


@dataclass(frozen=True)
class Stock:
    asset: dict
    kind: str
    count: int
    occupied: dict
    spans: tuple
    review: bool = False

    @property
    def key(self):
        return self.asset["id"], self.kind.casefold()

    @property
    def initial(self):
        return dict(self.asset["lots"])[self.kind]

    def unit(self, serial):
        return Unit(self.asset["id"], self.kind, serial, self.asset["name"], self.asset["country"])

    def contains(self, n):
        return any(lo <= n <= hi for lo, hi in self.spans)

    def serials(self):
        for lo, hi in self.spans:
            yield from range(lo, hi + 1)


def choices(book):
    return {(r[0], r[1]): r[2] for r in book.db.execute("SELECT asset_id,kind,serials FROM lease_choice")}


def _fits(spans, count, initial):
    return spans[-1][1] <= initial and sum(b - a + 1 for a, b in spans) == count


def inventory(entries, records, day, selections=None):
    """La date de consultation agit sur l’occupation, jamais sur l’identité d’un bien."""
    busy = defaultdict(dict)
    history = defaultdict(dict)
    for lease in records:
        for unit in lease.units:
            key = unit.key[:2]
            history[key].setdefault(unit.serial, lease)
            if lease.state(day) == "En cours":
                busy[key][unit.serial] = lease
    result = []
    for asset in entries:
        if asset["kind"] != "property":
            continue
        initial = dict(asset["lots"])
        for kind, count in asset["balance"]["lots"]:
            if not count:
                continue
            key = asset["id"], kind.casefold()
            saved = (selections or {}).get(key)
            spans = parse_serials(saved) if saved and count < initial[kind] else ()
            review = bool(spans and not _fits(spans, count, initial[kind]))
            if not spans or review:
                # Favoriser les engagements en cours à la sortie du bien ou pris pour plus tard.
                last = max((out["day"] for out in asset["outflows"] if kind in dict(out["lots"])),
                           default=asset["day"])
                known = {n: r for n, r in history[key].items() if n <= initial[kind]}
                priority = sorted(known, key=lambda n: (bool(known[n].release and known[n].release <= last), n))
                spans = _default_spans(count, priority[:count])
            result.append(Stock(asset, kind, count, busy[key], spans, review))
    return result


def choose_serials(book, scope, block, text):
    """Lever une ambiguïté dans Loyers sans réécrire la vente ou les baux."""
    book._owner(scope)
    spans = parse_serials(text)
    with book.writing():
        records = leases(book, scope)
        blocks = inventory(book.assets(scope), records, date.today().isoformat(), choices(book))
        current = next((b for b in blocks if b.key == block.key), None)
        if not current or current.asset != block.asset or current.spans != block.spans:
            raise ValueError("Ce lot a changé. Rouvrez la liste des biens.")
        if not _fits(spans, current.count, current.initial):
            raise ValueError(f"Indiquez exactement {current.count} numéro(s) compris entre 1 et {current.initial}.")
        candidate = replace(current, spans=spans, review=False)
        today = date.today().isoformat()
        for lease in records:
            if lease.release and lease.release <= today:
                continue
            for unit in lease.units:
                if unit.key[:2] == block.key and not candidate.contains(unit.serial):
                    raise ValueError(f"{unit.title} est encore loué ou réservé. Vérifiez la fin de sa location.")
        book.db.execute(
            """INSERT INTO lease_choice(asset_id,kind,serials) VALUES (?,?,?)
               ON CONFLICT(asset_id,kind) DO UPDATE SET serials=excluded.serials""",
            (*block.key, format_serials(spans)),
        )


def overlaps(lease, start, release):
    return (not lease.release or lease.release > start) and (not release or lease.start < release)


def booking_issue(block, records, start, release, excluding=None):
    """Un bail devenu ambigu après correction du lot ne doit pas libérer un bien fictif."""
    if block.review:
        return "Vérifiez les numéros conservés dans Biens."
    types = {name.casefold() for name, _ in block.asset["lots"]}
    for lease in records:
        if lease.id == excluding or not overlaps(lease, start, release):
            continue
        for unit in lease.units:
            if unit.asset_id != block.asset["id"]:
                continue
            if unit.kind.casefold() not in types:
                return f"Le type « {unit.kind} » loué à {lease.tenant} a changé. Vérifiez le lot et les dates."
            if unit.key[:2] == block.key and not block.contains(unit.serial):
                return f"{unit.title} est encore loué à {lease.tenant} sur cette période. Vérifiez les numéros."
    return ""


def validate_period(start, release):
    if valid_day(start) != start or (
        release is not None and (valid_day(release) != release or release <= start)
    ):
        raise ValueError("Le premier jour libre doit être postérieur au début de la location.")


def _values(tenant, start, release, net, tax, code):
    validate_period(start, release)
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


def unavailable_units(block, records, start, release, serials):
    """Prévisualiser la disponibilité d’un lot sur la période du formulaire."""
    reserved = {
        unit.serial: lease.tenant
        for lease in records
        if overlaps(lease, start, release)
        for unit in lease.units
        if unit.key[:2] == block.key
    }
    block_issue = booking_issue(block, records, start, release)
    issues = {}
    for serial in serials:
        if not block.contains(serial):
            issues[serial] = "Ce numéro ne fait plus partie du lot."
        elif start < block.asset["day"]:
            day = date.fromisoformat(block.asset["day"]).strftime("%d/%m/%Y")
            issues[serial] = f"Acquis le {day}"
        elif serial in reserved:
            issues[serial] = f"Déjà loué à {reserved[serial]} sur cette période"
        elif block_issue:
            issues[serial] = block_issue
    return issues


def _check_booking(records, units, start, release, excluding=None):
    chosen = {u.key for u in units}
    if not units or len(chosen) != len(units):
        raise ValueError("Sélectionnez au moins un bien, une seule fois chacun.")
    for other in records:
        if other.id == excluding or not overlaps(other, start, release):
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
    with book.writing():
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
        excluded = previous.id if previous else None
        _check_booking(records, units, start, release, excluded)
        # Raccourcir un bail ou corriger son montant reste possible même après une vente.
        extending = not previous or start < previous.start or (
            previous.release and (not release or release > previous.release)
        )
        if extending:
            blocks = inventory(book.assets(scope), records, start, choices(book))
            stock = {block.key: block for block in blocks}
            for u in units:
                block = stock.get(u.key[:2])
                if (
                    not block
                    or (not previous and u != block.unit(u.serial))
                    or type(u.serial) is not int
                    or not block.contains(u.serial)
                ):
                    raise ValueError("Ce bien n’est plus disponible pour ce profil. Rouvrez la liste.")
                if start < block.asset["day"]:
                    raise ValueError(f"{u.title} n’était pas encore acquis à la date de début.")
                issue = booking_issue(block, records, start, release, excluded)
                if issue:
                    raise ValueError(issue)
        if previous:
            book.db.execute(
                """UPDATE lease SET tenant=?, start=?, release=?, net=?, tax=?, code=? WHERE id=? AND person=?""",
                (*args, previous.id, owner),
            )
            return previous.id
        key = book.db.execute(
            "INSERT INTO lease(person,tenant,start,release,net,tax,code) VALUES (?,?,?,?,?,?,?)",
            (owner, *args),
        ).lastrowid
        book.db.executemany(
            "INSERT INTO lease_unit(lease_id,asset_id,kind,serial,name,country) VALUES(?,?,?,?,?,?)",
            ((key, u.asset_id, u.kind, u.serial, u.name, u.country) for u in units),
        )
        return key


def delete_lease(book, scope, lease):
    """Supprimer une fiche et ses règlements sans toucher au journal ni aux autres baux."""
    owner = book._owner(scope)
    with book.writing():
        records = leases(book, scope)
        _current(records, lease)
        # Après une vente partielle, le bail peut être le seul repère du numéro conservé.
        affected = {unit.key[:2] for unit in lease.units}
        saved = choices(book)
        today = date.today().isoformat()
        items = book.assets(scope)
        before = {
            b.key: b.spans
            for b in inventory(items, records, today, saved)
            if b.key in affected and b.key not in saved and b.count < b.initial
        }
        # Les lignes lease_unit et rent_payment de cette seule fiche suivent par cascade.
        book.db.execute("DELETE FROM lease WHERE id=? AND person=?", (lease.id, owner))
        if before:
            remaining = [r for r in records if r.id != lease.id]
            for block in inventory(items, remaining, today, saved):
                if block.key in before and block.spans != before[block.key]:
                    book.db.execute(
                        "INSERT INTO lease_choice(asset_id,kind,serials) VALUES (?,?,?)",
                        (*block.key, format_serials(before[block.key])),
                    )


def set_paid(book, scope, lease, month, paid, paid_on=None):
    """Une ligne par mois payé. La date de règlement reste facultative et indépendante du mois."""
    book._owner(scope)
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or not lease.includes(month):
        raise ValueError("Ce mois se situe hors de la location.")
    if paid_on is not None:
        paid_on = valid_day(paid_on)
    with book.writing():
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

    for asset_id, kind, serials in book.db.execute("SELECT asset_id,kind,serials FROM lease_choice"):
        require(type(asset_id) is int and asset_id > 0)
        require(isinstance(kind, str) and kind == clean(kind, "Le type", 144).casefold())
        require(isinstance(serials, str) and format_serials(parse_serials(serials)) == serials)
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
        validate_period(lease.start, lease.release)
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
