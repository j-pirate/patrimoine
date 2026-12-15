"""Soldes d'une entrée et ordre du journal. Les valeurs sont exprimées au coût d'achat."""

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


def movements(entries, ascending=False):
    """Une ligne par opération. À date égale, ordre stable par origine puis par sortie."""
    rows = []
    for item in entries:
        base = dict(item, entry_id=item["id"], outflow_id=None)
        rows.append(base)
        for out in item["outflows"]:
            rows.append(dict(base, **out, outflow_id=out["id"]))
    return sorted(
        rows, key=lambda r: (r["day"], r["entry_id"], r["outflow_id"] or 0), reverse=not ascending
    )
