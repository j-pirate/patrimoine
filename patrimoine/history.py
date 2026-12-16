"""Soldes du journal aux fins de mois ou d’année, sans écriture ni données de marché."""

from bisect import bisect_left
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal, localcontext

from .ledger import TITLES, ZERO, money, percentage, plain

MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
METALS = ("#dc8829", "#9062bf", "#cc577e", "#3895ae", "#859332", "#b3694b", "#58678f")
PERIODS = (1, 5, 10)


def _categories(entries):
    # Couleurs constantes sur toutes les dates d'un même portefeuille.
    labels = {"property": (TITLES["property"], "#118a79"), "cash": (TITLES["cash"], "#5670d8")}
    names = {e["name"].casefold(): e["name"] for e in entries if e["kind"] == "metal"}
    for i, key in enumerate(sorted(names, key=lambda k: (k != "or", k))):
        name = names[key]
        if key in ("numéraire", "immobilier"):
            name += " (métal ou crypto)"
        labels["metal/" + key] = (name, METALS[i % len(METALS)])
    return labels


def _axis_label(value):
    if not value:
        return "0"
    exponent = value.adjusted()
    if exponent < -2 or exponent >= 12:
        return f"{plain(value.scaleb(-exponent))}e{exponent}"
    scale = max(0, exponent // 3)
    return plain(value.scaleb(-3 * scale)) + ("", " k", " M", " Md")[scale]


def _axis(points):
    """Les arrondis graphiques ne changent ni les montants ni les pourcentages."""
    values = [p["total"] for p in points if p["total"] is not None]
    high = max(values, default=ZERO)
    low = min(values, default=ZERO)
    if not high:
        for p in points:
            p["position"] = None if p["total"] is None else 0.0
        return [dict(label="0", position=0.0)] if values else []
    # Garder des graduations lisibles pour un solde constant ou des variations infimes.
    if high - low < high / 1000:
        low = max(ZERO, high - high / 100) if low != high else ZERO
    unit = Decimal(1).scaleb(((high - low) / 3).adjusted())
    step = next(unit * n for n in (1, 2, Decimal("2.5"), 5, 10) if unit * n * 3 >= high - low)
    base = low // step * step
    count = int((high - base) // step)
    if base + count * step < high:
        count += 1
    for p in points:
        p["position"] = None if p["total"] is None else float((p["total"] - base) / (step * count))
    return [dict(label=_axis_label(base + i * step), position=i / count) for i in range(count + 1)]


def _snapshot(end, monthly, today, balances, labels, currencies):
    dollars = defaultdict(Decimal)
    missing = set()
    for (category, code), value in balances.items():
        if not value:
            continue
        rate = currencies[code]["rate"]
        if rate is None:
            missing.add(code)
        else:
            dollars[category] += value * rate
    total = None if missing else sum(dollars.values(), ZERO)
    parts = []
    if total:
        for key, (name, color) in labels.items():
            value = dollars.get(key)
            if value:
                share = value / total
                parts.append(dict(name=name, color=color, fraction=float(share), pct=percentage(share)))
    month = MONTHS[end.month - 1]
    return dict(
        date=end.isoformat(),
        label=month if monthly else str(end.year),
        title=f"{end.day} {month} {end.year}",
        projected=end > today,
        total=total,
        usd=money(total, converted=True) if total is not None else "Taux manquant",
        missing=sorted(missing),
        parts=parts,
    )


def timeline(entries, currencies, year=None, span=1, today=None):
    """Un passage par opération. Les soldes d'ouverture incluent tout le passé du profil."""
    today = today or date.today()
    if year is None:
        year = today.year
    if (
        type(span) is not int
        or span not in PERIODS
        or type(year) is not int
        or not span <= year <= today.year
    ):
        raise ValueError("Choisissez une année et une durée valides.")
    if span == 1:
        ends = [date(year, m, monthrange(year, m)[1]) for m in range(1, 13)]
    else:
        ends = [date(y, 12, 31) for y in range(year - span + 1, year + 1)]
    cutoffs = [end.isoformat() for end in ends]
    labels = _categories(entries)
    changes = [defaultdict(Decimal) for _ in ends]

    with localcontext() as ctx:
        ctx.prec = 80
        for item in entries:
            index = bisect_left(cutoffs, item["day"])
            if index == len(ends):
                continue
            category = item["kind"]
            if category == "metal":
                category += "/" + item["name"].casefold()
            key = (category, item["code"])
            changes[index][key] += item["amount"]
            for out in item["outflows"]:
                index = bisect_left(cutoffs, out["day"])
                if index < len(ends):
                    # Chaque entrée porte uniquement sa part d'une dépense multientrée.
                    changes[index][key] -= out["amount"]
        balances = defaultdict(Decimal)
        points = []
        for end, delta in zip(ends, changes, strict=True):
            for key, amount in delta.items():
                balances[key] += amount
            points.append(_snapshot(end, span == 1, today, balances, labels, currencies))
        ticks = _axis(points)

    selected = today.month - 1 if span == 1 and year == today.year else len(points) - 1
    return dict(
        span=span,
        year=year,
        selected=selected,
        points=points,
        ticks=ticks,
        range=str(year) if span == 1 else f"{ends[0].year} – {year}",
        missing=sorted({code for p in points for code in p["missing"]}),
    )
