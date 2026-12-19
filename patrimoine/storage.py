"""Valeurs encore détenues par lieu, dans les devises et unités du journal."""

from decimal import localcontext

from .ledger import TITLES, ZERO
from .movements import available

UNLOCATED = "Sans lieu"


def stored_assets(entries):
    places = {}
    with localcontext() as ctx:
        ctx.prec = 80
        for item in entries:
            kind = item["kind"]
            if kind == "property" or not available(item):
                continue
            key = item["storage_id"]
            place = places.setdefault(key, (item["storage_name"] or UNLOCATED, {}))
            name, code, unit = (
                TITLES["cash"] if kind == "cash" else item["name"],
                item["code"],
                item["unit"],
            )
            balance = place[1].setdefault(
                (kind, name.casefold(), code, unit),
                dict(name=name, code=code, unit=unit, amount=ZERO, quantity=ZERO if unit else None),
            )
            balance["amount"] += item["balance"]["amount"]
            if unit:
                balance["quantity"] += item["balance"]["quantity"]
    return [
        dict(name=name, assets=[balances[key] for key in sorted(balances)])
        for key, (name, balances) in sorted(
            places.items(), key=lambda place: (place[0] is None, place[1][0].casefold())
        )
    ]
