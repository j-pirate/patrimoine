"""Jeu d’essai facultatif et éphémère, sans accès à la base personnelle."""

from .ledger import Ledger


def example(with_outflows=False):
    book = Ledger()
    alice = book.save_scope("person", "Alice Martin")
    bob = book.save_scope("person", "Bob Martin")
    family = book.save_scope("group", "Famille Martin", [alice.id, bob.id])
    book.save_currency("EUR", "Euro", "€", "1.10")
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
    euros = book.save_asset(alice, "cash", "2025-11-02", "15000", "EUR", name="Épargne")
    book.save_asset(alice, "metal", "2024-06-18", "13500", "USD", name="Or", quantity="200", unit="g")
    book.save_asset(bob, "cash", "2025-11-06", "30000", "USD")
    book.save_asset(
        bob, "metal", "2023-08-03", "21000", "USD", name="Bitcoin", quantity="0.75", unit="unité"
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
    book.remember(family)
    return book
