"""Tableur OpenDocument de consultation, produit hors ligne avec la bibliothèque standard."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from .ledger import TITLES, plain, summarize
from .movements import movements
from .rentals import MONTHS, choices, format_serials, inventory, leases
from .storage import storage_label, stored_assets

MIME = "application/vnd.oasis.opendocument.spreadsheet"
# Les largeurs sont exprimées en centimètres.
SHEETS = {
    "Journal": (
        (
            "Profil",
            "N°",
            "Date",
            "Sens",
            "Nom ou descriptif",
            "Montant signé",
            "Devise",
            "Catégorie",
            "Quantité signée",
            "Unité",
            "Pays",
            "N° des entrées utilisées",
            "Lieu de stockage",
        ),
        (4, 2, 3, 3, 6, 5, 2, 5, 5, 2, 4, 4, 6),
    ),
    "Soldes": (
        (
            "Profil",
            "Entrée n°",
            "Date",
            "Nom de l’entrée",
            "Catégorie",
            "Montant initial",
            "Reste",
            "Devise",
            "Quantité restante",
            "Unité",
        ),
        (4, 2, 3, 6, 5, 5, 5, 2, 5, 2),
    ),
    "Origines": (
        (
            "Profil",
            "Sortie n°",
            "Date de sortie",
            "Nom de la sortie",
            "Entrée n°",
            "Date d’entrée",
            "Nom de l’entrée",
            "Montant prélevé",
            "Devise",
            "Quantité prélevée",
            "Unité",
        ),
        (4, 2, 3, 6, 2, 3, 6, 5, 2, 5, 2),
    ),
    "Immobilier": (
        (
            "Profil",
            "N°",
            "Date",
            "Sens",
            "Nom",
            "Pays",
            "Type de bien",
            "Nombre signé",
            "Reste sur l’entrée",
            "Entrée n°",
            "Identifiant du lot",
            "N° des biens conservés",
        ),
        (4, 2, 3, 3, 6, 4, 4, 3, 4, 2, 4, 5),
    ),
    "Totaux": (
        ("Type", "Nom", "Total en USD", "Taux manquants", "Devise", "Solde en devise"),
        (3, 5, 6, 5, 3, 6),
    ),
    "Lieux de stockage": (("Nom du lieu",), (6,)),
    "Patrimoine par lieu": (
        ("Type", "Profil ou groupe", "Lieu", "Actif", "Valeur", "Devise", "Quantité", "Unité"),
        (3, 5, 6, 5, 5, 3, 5, 2),
    ),
    "Profils": (("Profil", "Dernier profil sélectionné"), (6, 6)),
    "Groupes": (("Groupe", "Profil membre", "Dernier groupe sélectionné"), (6, 6, 6)),
    "Devises": (("Code", "Nom", "Symbole", "Valeur d’une unité en USD"), (3, 6, 3, 6)),
    "Locations": (
        (
            "Profil",
            "Location",
            "Locataire",
            "Début",
            "Premier jour libre",
            "Statut",
            "Loyer HT",
            "TVA",
            "Loyer TTC",
            "Devise",
            "Nombre de biens",
        ),
        (4, 3, 5, 3, 4, 3, 4, 4, 4, 2, 3),
    ),
    "Biens loués": (
        (
            "Profil",
            "Location",
            "Locataire",
            "Identifiant du lot",
            "Nom du lot",
            "Pays",
            "Type de bien",
            "N° du bien",
        ),
        (4, 3, 5, 3, 5, 4, 4, 3),
    ),
    "Loyers": (
        (
            "Profil",
            "Location",
            "Locataire",
            "Année",
            "Mois",
            "Payé",
            "Date de paiement",
            "Loyer HT",
            "TVA",
            "Loyer TTC",
            "Devise",
        ),
        (4, 3, 5, 2, 3, 2, 4, 4, 4, 4, 2),
    ),
}


def _transactions(sheets, owner, entries, retained):
    by_id = {entry["id"]: entry for entry in entries}
    for op in movements(entries, ascending=True):
        debit = op["outflow_id"] is not None
        sign = -1 if debit else 1
        day = date.fromisoformat(op["day"])
        num, name, code = op["number"], op["name"], op["code"]
        src = by_id[op["entry_id"]]
        kind, unit = TITLES[op["kind"]], op["unit"]
        quantity = op["quantity"]
        direction = "Sortie" if debit else "Entrée"
        ref = (owner, num, day, direction, name)
        origins = []
        if debit and op["kind"] != "cash":
            origins.append(str(src["number"]))
            sheets["Origines"].append(
                (
                    owner,
                    num,
                    day,
                    name,
                    src["number"],
                    date.fromisoformat(src["day"]),
                    src["name"],
                    op["amount"],
                    code,
                    quantity,
                    unit,
                )
            )
        elif not debit and op["kind"] != "cash":
            balance = src["balance"]
            sheets["Soldes"].append(
                (
                    owner,
                    num,
                    day,
                    name,
                    kind,
                    op["amount"],
                    balance["amount"],
                    code,
                    balance["quantity"],
                    unit,
                )
            )
        sheets["Journal"].append(
            (
                *ref,
                op["amount"] * sign,
                code,
                kind,
                quantity * sign if quantity is not None else None,
                unit,
                op["country"],
                ", ".join(origins),
                storage_label(op["storage_name"]) if op["kind"] != "property" else None,
            )
        )
        for label, count in op["lots"]:
            left = None if debit else dict(src["balance"]["lots"])[label]
            numbers = retained.get((src["id"], label.casefold())) if left else None
            sheets["Immobilier"].append(
                (*ref, op["country"], label, count * sign, left, src["number"], src["id"], numbers)
            )


def workbook(book):
    """Les groupes ont leurs totaux propres. Seuls les profils alimentent le journal."""
    sheets = {name: [] for name in SHEETS}
    codes, scopes, active = book.currencies(), book.scopes(), book.remembered()
    people = {s.id: s.name for s in scopes if s.kind == "person"}
    selections = choices(book)
    sheets["Lieux de stockage"] = [(name,) for name in book.storage_places().values()]
    for code, info in codes.items():
        sheets["Devises"].append((code, info["name"], info["symbol"], info["rate"]))
    for s in scopes:
        selected = "Oui" if s == active else "Non"
        entries = book.assets(s)
        if s.kind == "person":
            sheets["Profils"].append((s.name, selected))
            blocks = inventory(entries, leases(book, s), date.today().isoformat(), selections)
            retained = {b.key: "À vérifier" if b.review else format_serials(b.spans) for b in blocks}
            _transactions(sheets, s.name, entries, retained)
        else:
            for member in s.members:
                sheets["Groupes"].append((s.name, people[member], selected))
        summary = summarize(entries, codes)
        scope_type = "Profil" if s.kind == "person" else "Groupe"
        for place in stored_assets(entries):
            for asset in place["assets"]:
                sheets["Patrimoine par lieu"].append(
                    (scope_type, s.name, place["name"], asset["name"], asset["amount"],
                     asset["code"], asset["quantity"], asset["unit"])
                )
        for i, (code, balance) in enumerate(summary.balances.items()):
            sheets["Totaux"].append(
                (
                    scope_type,
                    s.name,
                    summary.total if i == 0 else None,
                    ", ".join(summary.missing) if i == 0 else "",
                    code,
                    balance,
                )
            )
    sheets.update(rental_workbook(book))
    return sheets


def rental_workbook(book, scope=None):
    """Un versement par location et par mois, même si plusieurs biens sont loués ensemble."""
    sheets = {name: [] for name in ("Locations", "Biens loués", "Loyers")}
    people = dict(book.db.execute("SELECT id,name FROM person"))
    today = date.today()
    for lease in leases(book, scope):
        ref = (people[lease.person], lease.id, lease.tenant)
        rent = (lease.net, lease.tax, lease.total, lease.code)
        release = date.fromisoformat(lease.release) if lease.release else None
        sheets["Locations"].append(
            (
                *ref,
                date.fromisoformat(lease.start),
                release,
                lease.state(today.isoformat()),
                *rent,
                len(lease.units),
            )
        )
        for unit in lease.units:
            sheets["Biens loués"].append(
                (*ref, unit.asset_id, unit.name, unit.country, unit.kind, unit.serial)
            )
        for month in lease.months(today.year):
            day = lease.payments.get(month)
            sheets["Loyers"].append(
                (
                    *ref,
                    int(month[:4]),
                    MONTHS[int(month[-2:]) - 1],
                    "Oui" if month in lease.payments else "Non",
                    date.fromisoformat(day) if day else None,
                    *rent,
                )
            )
    return sheets


def _styles():
    styles = [
        '<number:date-style style:name="jour"><number:day number:style="long"/>'
        '<number:text>/</number:text><number:month number:style="long"/><number:text>/</number:text>'
        '<number:year number:style="long"/></number:date-style>'
    ]
    for digits in range(2, 13):
        styles.append(
            f'<number:number-style style:name="d{digits}"><number:number number:min-integer-digits="1" '
            f'number:decimal-places="{digits}" number:grouping="true"/></number:number-style>'
        )
    for width in range(2, 7):
        styles.append(
            f'<style:style style:name="w{width}" style:family="table-column">'
            f'<style:table-column-properties style:column-width="{width}cm"/></style:style>'
        )
    for role, bg, fg in [
        ("h", "#086858", "#ffffff"),
        ("a", "#ffffff", "#17343c"),
        ("b", "#edf6f5", "#17343c"),
    ]:
        formats = [""] if role == "h" else ["", "jour", *(f"d{n}" for n in range(2, 13))]
        for fmt in formats:
            number = f' style:data-style-name="{fmt}"' if fmt else ""
            weight = "bold" if role == "h" else "normal"
            styles.append(
                f'<style:style style:name="{role}{fmt}" style:family="table-cell"{number}>'
                f'<style:table-cell-properties fo:background-color="{bg}" fo:padding="0.11cm" '
                'fo:wrap-option="wrap" style:vertical-align="middle"/>'
                f'<style:text-properties fo:color="{fg}" fo:font-weight="{weight}" fo:font-size="10pt"/>'
                "</style:style>"
            )
    return "".join(styles)


def _cell(value, style):
    attrs = 'office:value-type="string"'
    if value is None or value == "":
        return f'<table:table-cell table:style-name="{style}"/>'
    if isinstance(value, date):
        attrs = f'office:value-type="date" office:date-value="{value.isoformat()}"'
        style += "jour"
        text = value.strftime("%d/%m/%Y")
    elif isinstance(value, Decimal):
        text = plain(value)
        digits = max(2, len(text.partition(",")[2]))
        # Calc arrondit les valeurs dépassant 15 chiffres significatifs. Conserver alors le texte exact.
        if len(value.as_tuple().digits) <= 15 and digits <= 12:
            style += f"d{digits}"
            attrs = f'office:value-type="float" office:value="{value:f}"'
    elif isinstance(value, int):
        text = str(value)
        attrs = f'office:value-type="float" office:value="{value}"'
    else:
        text = value
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", text):
            raise ValueError("Un texte contient un caractère incompatible avec le format ODS.")
    return (
        f'<table:table-cell table:style-name="{style}" {attrs}>'
        f"<text:p>{escape(text)}</text:p></table:table-cell>"
    )


def _content(sheets):
    namespaces = {
        "office": "office",
        "table": "table",
        "text": "text",
        "style": "style",
        "number": "datastyle",
        "fo": "xsl-fo-compatible",
    }
    ns = " ".join(
        f'xmlns:{key}="urn:oasis:names:tc:opendocument:xmlns:{alias}:1.0"'
        for key, alias in namespaces.items()
    )
    yield f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {ns} office:version="1.2">'
    yield f"<office:automatic-styles>{_styles()}</office:automatic-styles>"
    yield "<office:body><office:spreadsheet>"
    for name, rows in sheets.items():
        labels, widths = SHEETS[name]
        yield f'<table:table table:name="{name}">'
        for width in widths:
            yield f'<table:table-column table:style-name="w{width}"/>'
        yield "<table:table-header-rows><table:table-row>"
        yield "".join(_cell(label, "h") for label in labels)
        yield "</table:table-row></table:table-header-rows>"
        for i, row in enumerate(rows):
            style = "a" if i % 2 == 0 else "b"
            yield "<table:table-row>" + "".join(_cell(v, style) for v in row) + "</table:table-row>"
        yield "</table:table>"
    yield "</office:spreadsheet></office:body></office:document-content>"


def write_ods(book, path, *, rental_scope=None):
    """Créer le tableur complet ou une copie des seuls loyers du profil, sans écrasement."""
    target = Path(path)
    with book.db:
        book.db.execute("BEGIN")
        book.db.execute("SELECT count(*) FROM person").fetchone()
        book.check_view()
        sheets = workbook(book) if rental_scope is None else rental_workbook(book, rental_scope)
    target.touch(mode=0o600, exist_ok=False)
    try:
        with ZipFile(target, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("mimetype", MIME, compress_type=ZIP_STORED)
            archive.writestr(
                "META-INF/manifest.xml",
                '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
                'manifest:version="1.2">'
                f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                "</manifest:manifest>",
            )
            with archive.open("content.xml", "w") as xml:
                for line in _content(sheets):
                    xml.write(line.encode("utf-8"))
        with ZipFile(target) as archive:
            if archive.testzip() is not None:
                raise ValueError("Échec du contrôle du tableur.")
    except Exception:
        target.unlink(missing_ok=True)
        raise
