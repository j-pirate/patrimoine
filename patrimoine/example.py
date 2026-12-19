"""Jeu d’essai facultatif et éphémère, sans accès à la base personnelle."""

from .ledger import Ledger
from .rentals import inventory, leases, save_lease, set_paid


def example(with_outflows=False):
    book = Ledger()
    alice = book.save_scope("person", "Alice Martin")
    bob = book.save_scope("person", "Bob Martin")
    family = book.save_scope("group", "Famille Martin", [alice.id, bob.id])
    book.save_currency("EUR", "Euro", "€", "1.10")
    bank = book.save_storage("Banque HSBC")
    safe = book.save_storage("Coffre-fort maison")
    wallet = book.save_storage("Portefeuille crypto")
    book.save_asset(
        alice,
        "property",
        "2022-04-15",
        "90000",
        "EUR",
        name="Résidence du Parc",
        country="France",
        lots=[("Garage", 4), ("Appartement", 3)],
    )
    euros = book.save_asset(alice, "cash", "2025-11-02", "15000", "EUR", name="Épargne", storage_id=bank)
    book.save_asset(alice, "metal", "2024-06-18", "13500", "USD", name="Or", quantity="200", unit="g", storage_id=safe)
    book.save_asset(bob, "cash", "2025-11-06", "30000", "USD", storage_id=bank)
    book.save_asset(
        bob, "metal", "2023-08-03", "21000", "USD", name="Bitcoin", quantity="0.75", unit="unité", storage_id=wallet
    )
    if with_outflows:
        garages = book.save_asset(
            alice,
            "property",
            "2025-08-03",
            "45000",
            "EUR",
            name="AB",
            country="France",
            lots=[("Garage", 3)],
        )
        book.save_outflow(alice, garages, "2026-03-22", lots=[("Garage", 1)])
        book.save_outflow(alice, euros, "2026-05-07", amount="500", description="Vacances")
        blocks = inventory(book.assets(alice), [], "2026-12-16")
        garage = next(b.unit(1) for b in blocks if b.asset["id"] == garages)
        flat = [b.unit(2) for b in blocks if b.asset["id"] != garages]
        save_lease(book, alice, flat, "Noé Leroy", "2025-11-01", "820", release="2026-03-01")
        save_lease(book, alice, flat, "Camille Durand", "2026-03-01", "850")
        save_lease(book, alice, [garage], "Atelier Rivage", "2026-09-10", "100", "20")
        for lease in leases(book, alice):
            for month in lease.months(2026):
                if month == "2026-12" and lease.units == (garage,):
                    continue
                day = "-12" if lease.units == (garage,) else "-05"
                lease = set_paid(book, alice, lease, month, True, month + day)
    book.remember(family)
    return book
