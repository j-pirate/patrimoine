"""Essai facultatif de l'interface tactile, avec Chromium et une vraie base temporaire."""

import json
import os
import tempfile
import time
from pathlib import Path

from mobile import Mobile
from playwright.sync_api import expect, sync_playwright

from patrimoine.rentals import inventory, save_lease

ASSETS = Path(__file__).resolve().parents[1] / "app/src/main/assets"
ORIGIN = "http://localhost:7123/"


def verify(page, phone, backup):
    def send(key, data):
        return json.loads(phone.request(key, data))

    def document(key):
        return json.loads(phone.request(key, "{}", backup))

    def idle():
        deadline = time.monotonic() + 6
        while page.evaluate("busy"):
            if time.monotonic() > deadline:
                raise TimeoutError("Le formulaire ne répond pas.")
            page.wait_for_timeout(20)

    def touch(action, arg=None):
        selector = f'[data-act="{action}"]'
        if arg is not None:
            selector += f'[data-arg="{arg}"]'
        page.locator(selector).last.tap()
        idle()

    def save(**fields):
        for name, value in fields.items():
            page.locator(f'#form [name="{name}"]').fill(value)
        page.locator(".foot button").tap()
        idle()
        assert not page.is_visible(".error")

    # Aucun serveur. Toutes les requêtes de la page sont satisfaites depuis les fichiers embarqués.
    page.route(
        "**/*",
        lambda route: (
            route.fulfill(path=ASSETS / route.request.url.split("/")[-1])
            if route.request.url.startswith(ORIGIN)
            else route.abort()
        ),
    )
    page.expose_function("sendTest", send)
    page.expose_function("fileTest", document)
    page.add_init_script("""
        window.Android = {
            send: (i,k,p) => window.sendTest(k,p).then(x => window.respond(i,x)),
            document: (i,k) => window.fileTest(k).then(x => window.respond(i,x))
        };
    """)
    page.goto(ORIGIN + "index.html")
    touch("demo")
    samples = page.locator("#history .sample")
    assert samples.count() == 12
    assert page.locator(".calendar input").input_value() == page.evaluate("S.today.slice(0,4)")
    touch("shiftYear", -1)
    assert page.evaluate("S.history.year === Number(S.today.slice(0,4)) - 1")
    page.locator(".calendar input").fill("2025")
    page.locator(".calendar input").press("Enter")
    idle()
    touch("period", 5)
    assert samples.count() == 5
    samples.nth(3).tap()
    detail = page.locator(".snapshot").inner_text()
    assert "31 déc. 2024" in detail and "Or" in detail and "%" in detail
    assert "Bitcoin" in detail and "Immobilier" in detail
    assert page.locator(".sample .composition").count() == 5
    touch("period", 10)
    assert samples.count() == 10
    for width in (320, 412, 700):
        page.set_viewport_size(dict(width=width, height=800))
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        # Le centre de chaque bouton doit rester sur la ligne quelle que soit la largeur.
        assert page.evaluate("""() => {
            const chart = document.querySelector(".trend").getBoundingClientRect();
            return [...document.querySelectorAll(".sample i")].every((dot, i) => {
                const r = dot.getBoundingClientRect();
                const expected = chart.bottom - chart.height * S.history.points[i].position;
                return Math.abs((r.top + r.bottom) / 2 - expected) < 1;
            });
        }""")
    page.set_viewport_size(dict(width=360, height=800))
    touch("hide")
    assert not page.locator("#history").count()
    touch("hide")
    assert samples.count() == 10
    touch("nav", "rent")
    touch("lease", "1")
    assert not page.locator('[data-act="removeLease"]').count()
    touch("close")
    touch("switch")
    touch("choose", "person/1")
    touch("nav", "home")
    assert samples.count() == 12
    assert "Bitcoin" not in page.locator(".snapshot").inner_text()
    touch("nav", "rent")
    touch("lease", "2")
    assert page.locator(".month").count() == 12
    touch("close")
    before = page.evaluate("S.journal")
    for key in ["1", "2"]:
        touch("lease", key)
        touch("removeLease")
        touch("close")
        assert page.locator(".month").count() == 12
        touch("removeLease")
        save()
        assert not page.locator(f'[data-act="lease"][data-arg="{key}"]').count()
        assert page.evaluate("S.journal") == before
    assert page.evaluate("S.leases.map(l => l.id)") == [3]
    touch("demo")
    save()
    touch("profile")
    save(name="Lou")
    touch("currency")
    save(code="EUR", name="Euro", symbol="€", rate="1,1")
    touch("entry")
    page.locator('#form [name="day"]').fill("2026-03-02")
    page.locator('#form [name="amount"]').fill("150")
    page.locator("#new-storage").tap()
    save(name="Banque HSBC")
    assert page.locator('#form [name="day"]').input_value() == "2026-03-02"
    assert page.locator('#form [name="amount"]').input_value() == "150"
    bank = page.locator('#form [name="storage_id"]').input_value()
    assert bank
    save()
    touch("entry")
    page.locator('#form [name="storage_id"]').select_option(bank)
    save(day="2026-03-04", amount="200")
    for day, value in [("03", "50"), ("05", "101")]:
        touch("exit")
        touch("exit", "i2")
        save(description="Courses", day="2026-03-" + day, amount=value)
    journal = page.evaluate("S.journal")
    assert journal[0]["amount"] == "101" and "allocations" not in journal[0]
    assert page.get_by_role("region", name="Lieux de stockage").get_by_text("Banque HSBC").count() == 1
    touch("nav", "journal")
    page.locator("#search").fill("Banque HSBC")
    assert page.locator("#rows .row").count() == 4
    assert "Reste" not in page.locator("#rows").inner_text()
    touch("detail", "o2")
    assert "Banque HSBC" in page.locator("#sheet").inner_text()
    assert "Origine de la sortie" not in page.locator("#sheet").inner_text()
    touch("close")
    touch("nav", "rates")
    touch("currency", "EUR")
    save(rate="1,2")
    assert journal == page.evaluate("S.journal")
    touch("files")
    touch("file", "sqlite3")
    touch("nav", "users")
    touch("profile")
    save(name="Bob")
    touch("files")
    touch("import")
    save()
    assert page.evaluate("S.active.name") == "Lou"
    assert journal == page.evaluate("S.journal")
    assert page.evaluate("S.storagePlaces[0][1]") == "Banque HSBC"
    touch("files")
    touch("backups")
    touch("safety", "0")
    save()
    assert page.evaluate("S.active.name") == "Bob"
    for width, height in [(320, 560), (360, 720), (413, 870), (800, 360), (800, 1200)]:
        page.set_viewport_size(dict(width=width, height=height))
        for name in ["journal", "rent", "users", "rates", "home"]:
            touch("nav", name)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    verify_corrections(page, phone, touch, save, idle)


def verify_corrections(page, phone, touch, save, idle):
    book = phone.book
    who = book.save_scope("person", "Essais des correctifs")
    book.remember(who)
    gold = book.save_asset(who, "metal", "2025-01-01", "100,0500", "USD", name="Or", quantity="6", unit="g")
    out = book.save_outflow(who, gold, "2025-02-01", quantity="1")
    location = book.save_storage("Sans lieu")
    book.save_asset(who, "cash", "2025-01-01", "80", "USD", storage_id=location)
    book.save_asset(who, "cash", "2025-01-01", "10", "USD")
    property_id = book.save_asset(
        who, "property", "2025-01-01", "5000", "USD", name="AB", country="France", lots=[("Garage", 1)]
    )
    unit = inventory(book.assets(who), [], "2030-01-01")[0].unit(1)
    save_lease(book, who, [unit], "Mina", "2030-07-01", "150", release="2030-08-01")

    page.set_viewport_size(dict(width=390, height=850))
    page.reload()
    places = page.get_by_role("region", name="Lieux de stockage")
    expect(places.get_by_role("heading", name="Sans lieu", exact=True)).to_be_visible()
    expect(places.get_by_role("heading", name="Sans lieu (lieu enregistré)")).to_be_visible()
    touch("exit")
    expect(page.locator("#sheet").get_by_text("Sans lieu", exact=True)).to_be_visible()
    expect(page.locator("#sheet").get_by_text("Sans lieu (lieu enregistré)", exact=True)).to_be_visible()
    touch("close")

    touch("nav", "journal")
    touch("detail", f"i{gold}")
    touch("editMove", f"i{gold}")
    price = page.locator('#form [name="amount"]')
    expect(price).to_have_value("100,0500")
    page.locator("#new-storage").tap()
    touch("close")
    expect(price).to_have_value("100,0500")
    page.locator("#new-storage").tap()
    save(name="Coffre")
    expect(price).to_have_value("100,0500")
    save()
    row = next(r for r in page.evaluate("S.journal") if r["outflow_id"] == out)
    assert row["amount"] == "16.6750"

    touch("nav", "rent")
    touch("newLease")
    date_start = page.locator('#form [name="start"]')
    date_end = page.locator('#form [name="release"]')
    date_start.fill("2030-06-01")
    date_end.fill("2030-07-01")
    expect(page.locator("#units")).to_contain_text("Disponible")
    unit = page.locator('#units [name="unit"]')
    unit.check()
    date_end.fill("2030-07-02")
    expect(page.locator("#units")).to_contain_text("Déjà loué à Mina")
    expect(unit).to_be_checked()
    expect(page.locator(".foot button")).to_be_disabled()
    date_end.fill("2030-07-01")
    expect(page.locator(".foot button")).to_be_enabled()
    touch("close")

    touch("nav", "journal")
    touch("detail", f"i{property_id}")
    touch("editMove", f"i{property_id}")
    save(day="2030-07-02")
    expect(page.locator("#sheetTitle")).to_have_text("Vérifier la date d’achat")
    expect(page.locator("#sheet")).to_contain_text("Mina")
    assert book.assets(who, property_id)[0]["day"] == "2025-01-01"
    touch("close")
    expect(page.locator('#form [name="day"]')).to_have_value("2030-07-02")
    save()
    save()
    idle()
    assert book.assets(who, property_id)[0]["day"] == "2030-07-02"
    assert page.evaluate("S.leases[0].start") == "2030-07-01"


if __name__ == "__main__":
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as root:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        phone = Mobile(root)
        try:
            view = browser.new_page(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
            view.set_default_timeout(6000)
            verify(view, phone, Path(root) / "export.sqlite3")
            print("Interface mobile vérifiée.")
        finally:
            phone.close()
            browser.close()
