"""Essai facultatif de l'interface tactile, avec Chromium et une vraie base temporaire."""

import json
import os
import tempfile
import time
from pathlib import Path

from mobile import Mobile
from playwright.sync_api import sync_playwright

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
    touch("nav", "rent")
    touch("lease", "1")
    assert not page.locator('[data-act="removeLease"]').count()
    touch("close")
    touch("switch")
    touch("choose", "person/1")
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
    for day, value in [("02", "150"), ("04", "200")]:
        touch("entry")
        save(day="2026-03-" + day, amount=value)
    for day, value in [("03", "50"), ("05", "101")]:
        touch("exit")
        touch("exit", "i2")
        save(description="Courses", day="2026-03-" + day, amount=value)
    journal = page.evaluate("S.journal")
    assert journal[0]["allocations"] == [[1, 1, "100"], [2, 3, "1"]]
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
