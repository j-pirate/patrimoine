"""Soldes d'une entrée et ordre du journal. Les valeurs sont exprimées au coût d'achat."""

from collections import defaultdict, deque
from decimal import ROUND_HALF_UP, Decimal, localcontext


def _units(entry, movement):
    if entry["kind"] == "metal":
        return movement["quantity"]
    return sum(count for _, count in movement["lots"])


def mixed(entry):
    return entry["kind"] == "property" and len(entry["lots"]) > 1


def _allocated(price, units, total):
    """Arrondir le coût cumulé, jamais chaque fraction indépendamment."""
    if units == total:
        return price
    with localcontext() as ctx:
        ctx.prec = 80
        precision = Decimal(1).scaleb(min(-2, price.as_tuple().exponent))
        return (price * units / total).quantize(precision, rounding=ROUND_HALF_UP)


def remaining(entry, excluding=None):
    """Exclure la sortie en cours de correction du calcul des plafonds."""
    amount = entry["amount"]
    quantity = entry["quantity"]
    counts = dict(entry["lots"])
    for out in entry["outflows"]:
        if out["id"] == excluding:
            continue
        amount -= out["amount"]
        if quantity is not None:
            quantity -= out["quantity"]
        for name, count in out["lots"]:
            counts[name] -= count
    return {"amount": amount, "quantity": quantity, "lots": list(counts.items())}


def available(entry):
    balance = entry["balance"]
    return balance["amount"] > 0 if entry["kind"] == "cash" else _units(entry, balance) > 0


def reconcile(entry, outflows):
    """Rejouer les sorties datées, contrôler les limites et calculer la valeur encore détenue."""
    entry = dict(entry, outflows=[])
    kind = entry["kind"]
    counts = dict(entry["lots"])
    total_units = _units(entry, entry) if kind != "cash" else None
    used = Decimal(0)
    cost = Decimal(0)
    for row in sorted(outflows, key=lambda x: (x["day"], x["id"])):
        out = dict(row)
        if out["day"] < entry["day"]:
            raise ValueError("La sortie ne peut pas précéder la date de l’entrée.")
        if kind == "cash":
            if out["amount"] <= 0:
                raise ValueError("Le montant de la sortie doit être positif.")
        else:
            if kind == "metal" and out["quantity"] <= 0:
                raise ValueError("La quantité à retirer doit être positive.")
            if kind == "property":
                if not out["lots"]:
                    raise ValueError("Choisissez au moins un bien à retirer.")
                for name, count in out["lots"]:
                    if name not in counts:
                        raise ValueError("Ce type de bien ne figure pas dans cette entrée.")
                    if type(count) is not int or count < 1:
                        raise ValueError("Le nombre de biens doit être un entier positif.")
                    counts[name] -= count
                    if counts[name] < 0:
                        raise ValueError(f"Le nombre demandé dépasse le disponible pour « {name} ».")
            used += _units(entry, out)
            if used > total_units:
                raise ValueError("La quantité dépasse le solde de cette entrée.")
            if not mixed(entry):
                out["amount"] = _allocated(entry["amount"], used, total_units) - cost
            elif out["amount"] is None or out["amount"] < 0:
                raise ValueError("Précisez la part du prix d’achat des biens retirés.")
        cost += out["amount"]
        if cost > entry["amount"]:
            raise ValueError("Le montant dépasse le solde de cette entrée.")
        entry["outflows"].append(out)
    if kind != "cash" and used == total_units and cost != entry["amount"]:
        raise ValueError("Le retrait du dernier bien doit solder la valeur de l’entrée.")
    entry["balance"] = remaining(entry)
    return entry


def allocate_cash(credits, debits):
    """Répartir chaque sortie entre les entrées de la même personne et de la même devise."""
    queue = deque(
        [x, x["amount"]] for x in sorted(credits, key=lambda x: (x["day"], x["id"])) if x["amount"]
    )
    allocations = {}
    for debit in sorted(debits, key=lambda x: (x["day"], x["id"])):
        left = debit["amount"]
        if left <= 0:
            raise ValueError("Le montant de la sortie doit être positif.")
        parts = []
        while left > 0:
            if not queue or queue[0][0]["day"] > debit["day"]:
                when = "/".join(reversed(debit["day"].split("-")))
                raise ValueError(f"Solde insuffisant pour couvrir les sorties au {when}.")
            credit, balance = queue[0]
            used = min(left, balance)
            parts.append((credit["id"], credit["number"], used))
            left -= used
            if used == balance:
                queue.popleft()
            else:
                queue[0][1] -= used
        allocations[debit["id"]] = tuple(parts)
    return allocations


def number_movements(entries, exits):
    """Numéroter par profil avant de répartir les sorties ou de filtrer le journal."""
    by_owner = defaultdict(list)
    for entry in entries.values():
        rows = by_owner[entry["person"]]
        rows.append(entry)
        rows.extend(exits.get(entry["id"], ()))
    for rows in by_owner.values():
        rows.sort(key=lambda row: (row["day"], row["sequence"]))
        for number, row in enumerate(rows, start=1):
            row["number"] = number


def reconcile_portfolio(entries, exits):
    """Une seule sortie enregistrée, une part imputée à chaque entrée concernée."""
    number_movements(entries, exits)
    pools = defaultdict(list)
    for entry in entries.values():
        if entry["kind"] == "cash":
            pools[entry["person"], entry["code"]].append(entry)
    for credits in pools.values():
        debits = [out for item in credits for out in exits.pop(item["id"], [])]
        shares = allocate_cash(credits, debits)
        for out in debits:
            parts = shares[out["id"]]
            for source, _, amount in parts:
                exits[source].append(dict(out, amount=amount, total=out["amount"], allocations=parts))
    return [reconcile(item, exits[key]) for key, item in entries.items()]


def cash_history(credits, excluding=None):
    """Reconstituer les débits entiers à partir des parts, sans compter deux fois une sortie."""
    return [
        dict(out, amount=out["total"])
        for item in credits
        for out in item["outflows"]
        if out["id"] != excluding and out["allocations"][0][0] == item["id"]
    ]


def cash_limit(credits, day, excluding=None):
    """Maximum à la date choisie, en réservant aussi les débits postérieurs déjà engagés."""
    with localcontext() as ctx:
        ctx.prec = 80
        daily = defaultdict(Decimal)
        daily[day] = Decimal(0)
        for item in credits:
            daily[item["day"]] += item["amount"]
        for out in cash_history(credits, excluding):
            daily[out["day"]] -= out["amount"]
        running = Decimal(0)
        ceiling = None
        for when in sorted(daily):
            running += daily[when]
            if when >= day:
                ceiling = running if ceiling is None else min(ceiling, running)
        return ceiling


def preview_cash(credits, day, amount, key=None):
    history = cash_history(credits)
    if key is not None:
        original = next((out for out in history if out["id"] == key), None)
        if original is None:
            raise ValueError("Cette sortie a changé. Rouvrez le journal.")
        history.remove(original)
        if original["day"] != day:
            # Une sortie déplacée fait varier d’un rang les entrées qu’elle franchit.
            before = (original["day"], original["sequence"])
            after = (day, original["sequence"])
            adjusted = []
            for entry in credits:
                position = (entry["day"], entry["sequence"])
                serial = entry["number"] - (before < position) + (after < position)
                adjusted.append(dict(entry, number=serial))
            credits = adjusted
    candidate = key if key is not None else max((out["id"] for out in history), default=0) + 1
    history.append(dict(day=day, amount=amount, id=candidate))
    return allocate_cash(credits, history)[candidate]


def movements(entries, ascending=False):
    """Une ligne par opération, même si plusieurs entrées financent la sortie."""
    rows = []
    for item in entries:
        base = dict(item, entry_id=item["id"], outflow_id=None)
        rows.append(base)
        for out in item["outflows"]:
            if item["kind"] == "cash":
                if out["allocations"][0][0] != item["id"]:
                    continue
                out = dict(out, amount=out["total"], name=out["description"])
            rows.append(dict(base, **out, outflow_id=out["id"]))
    return sorted(rows, key=lambda row: (row["day"], row["number"], row["person"]), reverse=not ascending)
