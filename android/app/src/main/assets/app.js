"use strict";
const $ = (s) => document.querySelector(s);
const h = (value) =>
    String(value == null ? "" : value).replace(
        /[&<>"']/g,
        (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
const join = (list, fn) => list.map(fn).join("");
const dayText = (s) => (s ? s.split("-").reverse().join("/") : "—");
const titles = { property: "Immobilier", metal: "Métaux et cryptos", cash: "Numéraire" };
const palette = { property: "#11907c", cash: "#5974d9", metal: "#d8922c" };
const paths = {
    home: "M3 10 12 3 21 10V20H15V14H9V20H3Z",
    journal: "M3 7H20L16 3M21 17H4L8 21M20 7L16 11M4 17L8 13",
    rent: "M3 21H21M5 21V4H15V21M15 10H20V21M9 8H11M9 12H11M9 21V16H11V21",
    users: "M15 21V19A6 5 0 0 0 3 19V21M21 21V19Q21 15 17 14M16 4A4 4 0 0 1 16 11M13 7A4 4 0 1 1 5 7A4 4 0 1 1 13 7Z",
    user: "M5 21V19A7 5 0 0 1 19 19V21M16 7A4 4 0 1 1 8 7A4 4 0 1 1 16 7Z",
    rates: "M11 3A8 8 0 1 0 12 16M14 8A7 7 0 1 1 9 15M10 6H8A2 1.7 0 0 0 8 9.5H9A2 1.7 0 0 1 9 13H7M9 5V6M9 13V14M13 16H18M13 18H17",
    cash: "M3 5H20V19H3ZM3 10H21V15H15A2.5 2.5 0 0 1 15 10M16 12.5H16.1",
    metal: "M4 8 12 3 20 8V16L12 21 4 16ZM4 8 12 13 20 8M12 13V21",
    eye: "M2 12Q12 -3 22 12Q12 27 2 12ZM15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12Z",
    hidden: "M3 3 21 21M9 5Q17 3 22 12L19 15M6 7 2 12Q7 21 16 18M10 10Q8 15 14 14",
    files: "M3 6Q3 4 5 4H10L12 7H19Q21 7 21 9V18Q21 20 19 20H5Q3 20 3 18ZM3 10H21",
    down: "M6 9 12 15 18 9",
    next: "M9 6 15 12 9 18",
    prev: "M15 6 9 12 15 18",
    arrow: "M12 3V20M6 14 12 20 18 14",
    plus: "M12 5V19M5 12H19",
    minus: "M5 12H19",
    ok: "M4 12 10 18 20 6",
    close: "M6 6 18 18M18 6 6 18",
    edit: "M4 16 16 4Q18 2 21 6L8 19 3 20ZM14 6 18 10",
    trash: "M4 6H20M9 6V3H15V6M6 6 7 21H17L18 6M10 10V17M14 10V17",
    save: "M12 3V15M7 10 12 15 17 10M4 15V20H20V15",
    upload: "M12 15V3M7 8 12 3 17 8M4 15V20H20V15",
    grid: "M4 4H20V20H4ZM4 10H20M4 15H20M10 10V20",
    info: "M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12ZM12 11V17M12 7V7.3",
    lock: "M5 10H19V21H5ZM8 10V7A4 4 0 0 1 16 7V10M12 14V17",
};
paths.property = paths.rent;
const icon = (name) =>
    name
        ? `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
        : "";
const logo = `<svg viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="18" fill="#103943"/>
<path fill="#8de5cb" d="M7 43 23 19 32 33 25 43Z"/><path fill="#36c19e" d="M20 46 40 14 57 46Z"/>
<path fill="#169880" d="M40 14 57 46H41L33 33Z"/><path fill="#e1fff4" d="M32 27 40 14 48 29 40 24 36 29Z"/></svg>`;
const btn = (act, text, ic = "", cls = "", arg = "") => `<button type="button" class="action ${cls}"
    data-act="${act}" data-arg="${h(arg)}">${icon(ic)}${h(text)}</button>`;
const link = (act, text, arg = "") =>
    `<button type="button" class="link" data-act="${act}" data-arg="${h(arg)}">${h(text)}</button>`;
const ib = (act, ic, label, arg = "") => `<button type="button" class="icon" data-act="${act}"
    aria-label="${h(label)}" data-arg="${h(arg)}">${icon(ic)}</button>`;
const row = (act, ic, title, detail = "", arg = "", selected = false) => `<button type="button"
    class="row ${selected ? "picked" : ""}" data-act="${act}" data-arg="${h(arg)}">
    <span class="badge ${ic === "users" ? "group" : ic}">${icon(ic)}</span>
    <span class="grow"><strong>${h(title)}</strong>${detail ? `<small>${h(detail)}</small>` : ""}</span>
    ${icon(selected ? "ok" : act ? "next" : "")}</button>`;
const field = (name, label, value = "", hint = "", options = "") => `<label>${h(label)}
    <input name="${name}" placeholder="${h(hint)}" value="${h(value)}" ${options}></label>`;
const decimal = (name, label, value = "", hint = "Ex. 250,00", required = true) =>
    field(
        name, label, String(value ?? "").replace(".", ","), hint,
        'inputmode="decimal" ' + (required ? "required" : ""),
    );
const when = (name, label, value, optional = false) =>
    field(
        name,
        label,
        value,
        "",
        'type="date" min="0001-01-01" max="9999-12-31" ' + (optional ? "" : "required"),
    );
const option = (v, text, selected) =>
    `<option value="${h(v)}" ${v === selected ? "selected" : ""}>${h(text)}</option>`;
const currency = (code, label = "Devise") =>
    `<label>${label}<select name="code">${join(Object.values(S.currencies), (c) =>
        option(c.code, c.code + " · " + c.symbol, code || "EUR"),
    )}</select></label>`;
const check = (name, value, label, selected = false) => `<label class="check">
    <input type="checkbox" name="${name}" value="${h(value)}" ${selected ? "checked" : ""}>${h(label)}</label>`;
const kv = (k, v) => `<div class="kv"><span>${h(k)}</span><strong>${h(v)}</strong></div>`;
const hint = (v, warn = false) => `<p class="hint ${warn ? "warning" : ""}">${h(v)}</p>`;
const num = (s) =>
    s == null
        ? ""
        : String(s)
              .replace(".", ",")
              .replace(/(,\d*?)0+$/, "$1")
              .replace(/,$/, "");
const cash = (s, code) => {
    const [int, frac = ""] = num(s).split(",");
    return (
        int.replace(/\B(?=(\d{3})+(?!\d))/g, " ") +
        "," +
        frac.padEnd(2, "0") +
        " " +
        (S.currencies[code]?.symbol || code)
    );
};
const amount = (s, code) => (hidden ? "••••" : cash(s, code));
const mask = (s) => (hidden ? "••••" : s);
const scopesKey = (s) => s.kind + "/" + s.id;
const group = () => S.active?.kind === "group";
const people = () => S.scopes.filter((s) => s.kind === "person");
const owner = (id) => people().find((p) => p.id === id)?.name;
const isActive = (s) => S.active && scopesKey(S.active) === scopesKey(s);
const byScope = (key) => S.scopes.find((s) => scopesKey(s) === key);
const payload = (s) => ({ kind: s.kind, key: s.id });
const actions = {};
let S,
    page = "home",
    hidden = false,
    busy = false,
    closeSheet = null,
    toastTimer,
    serial = 0;
const pending = new Map();

function rpc(action, data = {}, documentPicker = false) {
    return new Promise((resolve, reject) => {
        const id = ++serial;
        pending.set(id, { resolve, reject });
        if (documentPicker) Android.document(id, action);
        else Android.send(id, action, JSON.stringify(data));
    });
}
window.respond = (id, result) => {
    const work = pending.get(id);
    if (!work) return;
    pending.delete(id);
    if (result.ok) work.resolve(result.data);
    else work.reject(Object.assign(new Error(result.error), { purchaseLeases: result.purchaseLeases }));
};

function notify(message) {
    const el = $("#toast");
    clearTimeout(toastTimer);
    el.textContent = message;
    el.hidden = false;
    toastTimer = setTimeout(() => (el.hidden = true), 3200);
}
function report(error) {
    if ($("#problem")) {
        $("#problem").textContent = error.message;
        $("#problem").hidden = false;
    } else notify(error.message);
}
let previousFocus;
function dismiss() {
    $("#shell").removeAttribute("inert");
    $("#shell").removeAttribute("aria-hidden");
    $("#sheet").replaceChildren();
    $("#overlay").hidden = true;
    document.body.classList.remove("locked");
    closeSheet = null;
    if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true });
    previousFocus = null;
}
function sheet(title, body, save = null, label = "Enregistrer", close = dismiss) {
    if (!closeSheet) previousFocus = document.activeElement;
    closeSheet = close;
    $("#sheet").innerHTML =
        `<div class="bar"><h2 id="sheetTitle">${h(title)}</h2>${ib("close", "close", "Fermer")}</div>
        <div class="body">${save ? `<form class="form" autocomplete="off" id="form">${body}</form>` : body}</div>
        <div id="problem" class="error" role="alert" hidden></div>
        ${save ? `<div class="foot"><button class="action" form="form" type="submit">${h(label)}</button></div>` : ""}`;
    $("#overlay").hidden = false;
    document.body.classList.add("locked");
    $("#sheet").focus({ preventScroll: true });
    $("#shell").setAttribute("inert", "");
    $("#shell").setAttribute("aria-hidden", "true");
    if (save)
        $("#form").onsubmit = (e) => {
            e.preventDefault();
            run(() => save(new FormData(e.target)));
        };
}
function confirmAction(title, message, execute, back = dismiss, label = "Supprimer") {
    sheet(title, hint(message, true), execute, label, back);
    if (label === "Supprimer") $(".foot button").classList.add("danger");
}
async function run(fn) {
    if (busy) return;
    busy = true;
    try {
        await fn();
    } catch (e) {
        report(e);
    } finally {
        busy = false;
    }
}
document.addEventListener("click", (e) => {
    const button = e.target.closest("[data-act]");
    if (button && !button.disabled && actions[button.dataset.act])
        run(() => actions[button.dataset.act](button.dataset.arg, button));
});
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") window.goBack();
});
window.goBack = () => {
    if (busy) return true;
    if (closeSheet) {
        run(closeSheet);
        return true;
    }
    if (page !== "home") {
        go("home");
        return true;
    }
    return false;
};
actions.close = () => closeSheet?.();
async function change(action, data, message, next) {
    const result = await rpc(action, data);
    S = result.state;
    dismiss();
    if (next) go(next);
    else render();
    if (message) notify(message);
    return result.id;
}
function go(name) {
    dismiss();
    page = name;
    render();
    window.scrollTo(0, 0);
}
const tabs = { home: "Accueil", journal: "Journal", rent: "Loyers", users: "Profils", rates: "Devises" };
function render() {
    $("#header").innerHTML = `<div class="brand">${logo}Patrimoine</div>
        ${ib("hide", hidden ? "hidden" : "eye", hidden ? "Afficher les montants" : "Masquer les montants")}
        ${ib("files", "files", "Sauvegardes et aide")}`;
    $("#nav").innerHTML = join(
        Object.entries(tabs),
        ([ic, label]) => `<button data-act="nav" data-arg="${ic}"
        ${ic === page ? 'aria-current="page"' : ""}><span>${icon(ic)}</span>${label}</button>`,
    );
    let html = S.demo
        ? `<button class="demo bar" data-act="demo">Exemple fictif<span>Quitter ×</span></button>`
        : "";
    if (S.active && ["home", "journal", "rent"].includes(page)) {
        const profile = S.active;
        html += `<button class="row card" data-act="switch">
            <span class="badge ${group() ? "group" : ""}">${group() ? icon("users") : h(initials(profile.name))}</span>
            <span class="grow"><small>${group() ? "Groupe · Lecture seule" : "Profil actif"}</small>
            <strong>${h(profile.name)}</strong></span>${icon("down")}</button>`;
    }
    const views = { home, journal: journalView, rent: rentView, users: profiles, rates: rates };
    $("#main").innerHTML = html + (!S.active && !["users", "rates"].includes(page) ? welcome() : views[page]());
    if ($("#search")) setupSearch();
    if ($("#history")) drawHistory(S.history);
}
const initials = (name) =>
    name
        .split(" ")
        .slice(0, 2)
        .map((s) => Array.from(s)[0])
        .join("")
        .toUpperCase();
actions.nav = (name) => {
    if (name === "journal") resetSearch();
    go(name);
};
actions.hide = () => {
    hidden = !hidden;
    render();
};

function welcome() {
    return `<section class="hero welcome"><h1>Votre patrimoine<br>en un coup d’œil</h1>
        <p>Suivez vos biens, vos devises et vos loyers au même endroit.</p></section>
        <section class="card stack"><h2>Pour commencer</h2>
        ${btn("profile", "Créer mon profil", "user")}
        ${btn("import", "Importer une sauvegarde", "upload", "white")}
        ${link("demo", "Découvrir l’exemple d’Alice et Bob")}</section>
        <div class="flow muted">${icon("lock")}<small>Vos données restent sur ce téléphone. Aucun compte requis.</small></div>`;
}
function donut(part) {
    const { kind, fraction, usd, share } = part;
    const value = Number(fraction);
    const size = 56 + 44 * Math.sqrt(value);
    const circle = `<div class="ringbox"><svg style="width:${size}%" viewBox="0 0 100 100" aria-hidden="true">
        <circle cx="50" cy="50" r="44" stroke="#e9efef" stroke-width="9" fill="none"/>
        <circle cx="50" cy="50" r="44" fill="none" stroke="${palette[kind]}" stroke-width="9"
        transform="rotate(-90 50 50)" stroke-dasharray="${value * 276.46} 277"/></svg>
        <b>${h(mask(share))}</b></div>`;
    return `<button class="donut" data-act="filter" data-arg="${kind}">${circle}
        <span>${titles[kind]}</span><small>${h(mask(usd))}</small></button>`;
}
function home() {
    const sum = S.summary;
    const total = mask(sum.total || "À calculer");
    return `<section class="hero"><small>Patrimoine total en dollars</small>
        <div class="amount ${total.length > 16 ? "long" : ""}">${h(total)}</div><div class="totals">
        ${join(Object.entries(sum.balances), ([c, n]) => `<div><small>${c}</small>${h(amount(n, c))}</div>`)}
        </div></section>
        ${sum.missing.length ? btn("nav", "Renseigner les taux · " + sum.missing.join(", "), "rates", "white", "rates") : ""}
        ${
            sum.parts.length && sum.total
                ? `<div class="arrow">${icon("arrow")}</div>
        <section class="card"><h2>Répartition</h2><div class="donuts">${join(sum.parts, donut)}</div></section>`
                : ""
        }
        ${group() ? "" : newActions()}
        ${storageSummary()}
        ${!hidden && S.history ? '<section id="history" class="card stack" aria-label="Évolution du patrimoine"></section>' : ""}
        ${
            !S.journal.length
                ? `<div class="card stack tight"><h2>Première opération</h2>
        <p>${group() ? "Choisissez un profil pour saisir une entrée." : "Ajoutez vos devises puis enregistrez une entrée pour voir votre répartition."}</p>
        ${group() ? link("switch", "Choisir un profil") : link("currency", "Ajouter une devise")}</div>`
                : `<div class="bar"><h2>Dernières opérations</h2>${link("nav", "Tout voir", "journal")}</div>
        <div class="panel">${join(S.journal.slice(0, 3), movementRow)}</div>`
        }`;
}
function profileRow(p, edit = false) {
    const info =
        p.kind === "group"
            ? p.members.map(owner).join(" · ")
            : isActive(p)
              ? "Profil actif"
              : "Profil individuel";
    return row(
        edit ? "editProfile" : "choose",
        p.kind === "group" ? "users" : "user",
        p.name,
        info,
        scopesKey(p),
        !edit && isActive(p),
    );
}
function profiles() {
    const groups = S.scopes.filter((s) => s.kind === "group");
    return `<h1>Profils et groupes</h1><p>Touchez un nom pour le gérer ou l’activer.</p>
        ${btn("profile", "Nouveau profil", "plus")}
        ${people().length ? `<div class="panel">${join(people(), (p) => profileRow(p, true))}</div>` : ""}
        <h2>Groupes</h2><p>Un groupe additionne les patrimoines de ses membres en lecture seule.</p>
        ${groups.length ? `<div class="panel">${join(groups, (p) => profileRow(p, true))}</div>` : ""}
        ${people().length >= 2 ? btn("group", "Créer un groupe", "users", "white") : hint("Créez deux profils pour les regrouper.")}`;
}
actions.switch = () =>
    sheet(
        "Changer de profil",
        `<div class="panel">${join(S.scopes, (p) => profileRow(p))}</div>
    ${btn("nav", "Gérer les profils", "users", "ghost", "users")}`,
    );
actions.choose = (key) => {
    resetSearch();
    return change("select", payload(byScope(key)), "", "home");
};
actions.profile = () => profileForm("person");
actions.group = () => profileForm("group");
actions.editProfile = (key) => profileForm(byScope(key).kind, byScope(key));
function profileForm(kind, p = null) {
    const multi = kind === "group",
        title = multi ? "Groupe" : "Profil";
    const key = p ? scopesKey(p) : "";
    sheet(
        title,
        (p && !isActive(p) ? btn("choose", "Activer ce " + title.toLowerCase(), "ok", "ghost", key) : "") +
            field(
                "name",
                multi ? "Nom du groupe" : "Nom du profil",
                p?.name,
                multi ? "Ex. Famille" : "Ex. Alice",
                'required maxlength="48"',
            ) +
            (multi
                ? `<div><h3>Membres</h3>${join(people(), (v) => check("member", v.id, v.name, p?.members.includes(v.id)))}</div>`
                : "") +
            (p ? btn("removeProfile", "Supprimer", "trash", "danger", key) : ""),
        (fd) => {
            resetSearch();
            return change(
                "profile",
                { key: p?.id, kind, name: fd.get("name"), members: fd.getAll("member").map(Number) },
                "Profil actif mis à jour",
                "home",
            );
        },
    );
}
actions.removeProfile = (key) => {
    const p = byScope(key);
    confirmAction(
        "Supprimer " + p.name + " ?",
        p.kind === "group"
            ? "Les profils et leurs opérations sont conservés."
            : "Seul un profil sans opérations, groupe ni historique de locations peut être supprimé.",
        () => change("removeProfile", payload(p), "Suppression effectuée"),
        () => actions.editProfile(key),
    );
};
function storageSummary() {
    if (group() && !S.stored.length) return "";
    return `<section class="card stack tight" aria-label="Lieux de stockage">
        <div class="split"><h2>Lieux de stockage</h2>${group() ? "" : link("storagePlaces", "Gérer les lieux")}</div>
        ${
            S.stored.length
                ? join(
                      S.stored,
                      (place) => `<div class="storage-group stack tight">
                    <h3>${h(place.name)}</h3>
                    ${join(place.assets, (asset) => {
                        const text =
                            asset.name +
                            " · " +
                            asset.code +
                            (asset.unit ? " · " + mask(num(asset.quantity)) + " " + asset.unit : "");
                        return kv(text, amount(asset.amount, asset.code));
                    })}</div>`,
                  )
                : "<p>Ajoutez un lieu à une entrée de numéraire, de métal ou de crypto.</p>"
        }</section>`;
}
actions.storagePlaces = () =>
    sheet(
        "Lieux de stockage",
        btn("editStorage", "Ajouter un lieu", "plus") +
            (S.storagePlaces.length
                ? `<div class="panel">${join(S.storagePlaces, ([id, name]) => row("editStorage", "files", name, "", id))}</div>`
                : "<p>Aucun lieu enregistré.</p>"),
    );
function storageForm(key, after = actions.storagePlaces, back = actions.storagePlaces) {
    const place = S.storagePlaces.find(([id]) => id === key);
    sheet(
        place ? "Modifier le lieu de stockage" : "Nouveau lieu de stockage",
        field("name", "Nom du lieu", place?.[1], "Ex. Coffre-fort maison", 'required maxlength="48"') +
            (place ? btn("removeStorage", "Supprimer le lieu", "trash", "danger", key) : ""),
        async (fd) => {
            const result = await rpc("storage", { key, name: fd.get("name") });
            S = result.state;
            render();
            after(result.id);
        },
        "Enregistrer",
        back,
    );
}
actions.editStorage = (key) => storageForm(key ? Number(key) : null);
actions.removeStorage = (arg) => {
    const key = Number(arg);
    const name = S.storagePlaces.find(([id]) => id === key)[1];
    confirmAction(
        "Supprimer le lieu de stockage ?",
        name,
        async () => {
            await change("removeStorage", { key }, "Lieu supprimé");
            actions.storagePlaces();
        },
        () => storageForm(key),
    );
};

function rates() {
    return `<h1>Devises</h1><p>Le taux indique la valeur en dollars de 1 unité. Il s’applique à tous les profils.</p>
        ${btn("currency", "Ajouter une devise", "plus")}
        <div class="panel">${join(Object.values(S.currencies), (c) =>
            row(
                c.code === "USD" ? "" : "currency",
                "rates",
                c.code + " · " + c.name,
                c.rate ? "1 " + c.code + " = " + num(c.rate) + " USD" : "Taux à renseigner",
                c.code,
            ),
        )}</div>
        ${hint("Un nouveau taux recalcule le total et la répartition en dollars. Vos opérations gardent leurs montants d’origine.")}`;
}
actions.currency = (code) => {
    const c = S.currencies[code];
    sheet(
        c ? "Modifier " + code : "Nouvelle devise",
        field(
            "code",
            "Code",
            code,
            "Ex. EUR",
            'required maxlength="3" autocapitalize="characters" ' + (c ? "readonly" : ""),
        ) +
            field("name", "Nom", c?.name, "Ex. Euro", 'required maxlength="48"') +
            field("symbol", "Symbole facultatif", c?.symbol, "Ex. €", 'maxlength="6"') +
            decimal("rate", "Taux en USD (facultatif)", c?.rate, "Ex. 1,10", false) +
            (c ? btn("removeCurrency", "Supprimer la devise", "trash", "danger", code) : ""),
        (fd) => change("currency", { ...Object.fromEntries(fd), edit: !!c }, "Devise enregistrée"),
    );
};
actions.removeCurrency = (code) =>
    confirmAction(
        "Supprimer " + code + " ?",
        "Une devise utilisée par un actif reste protégée.",
        () => change("removeCurrency", { code }, "Devise supprimée"),
        () => actions.currency(code),
    );

actions.files = () =>
    sheet(
        "Sauvegardes et aide",
        (S.demo ? hint("Les exports contiendront uniquement les données fictives.", true) : "") +
            `<div class="panel">${row("file", "save", "Sauvegarder la base", "Tous les profils · Fichier .sqlite3", "sqlite3")}
    ${row("file", "grid", "Exporter le classeur", "Données et loyers · Fichier .ods", "ods")}
    ${S.active ? row("file", "rent", "Exporter les loyers", S.active.name + " · Fichier .ods", "rents") : ""}
    ${S.demo ? "" : row("import", "upload", "Importer une sauvegarde", "Depuis Linux ou Android · Fichier .sqlite3")}
    ${S.backups.length ? row("backups", "files", "Copies de sécurité", "Données locales avant un import") : ""}</div>
    ${hint("Les fichiers exportés sont complets et non chiffrés, y compris si vous masquez les montants. Conservez-les en lieu sûr.")}
    <div class="panel">${row(
        "demo",
        "users",
        S.demo ? "Quitter l’exemple" : "Découvrir un exemple",
        S.demo ? "Effacer les essais et revenir à vos données" : "Profils fictifs en mémoire",
    )}
    ${row("help", "info", "Mode d’emploi", "Patrimoine pour Android · 1.3.1")}</div>`,
    );
actions.help = () =>
    sheet(
        "Mode d’emploi",
        `<h3>Suivre vos biens</h3>
    <p>Créez un profil et vos devises. Dans Journal, ajoutez des entrées. Pour une sortie, choisissez un bien ou une devise et saisissez une valeur positive.</p>
    <p>Les numéros suivent les dates, puis l’ordre de saisie pour un même jour. Le numéraire est prélevé sur les entrées les plus anciennes. Les biens sont valorisés au prix d’achat.</p>
    <h3>Évolution du patrimoine</h3><p>Dans Accueil, choisissez la durée et l’année de fin. Touchez un point ou un anneau pour voir la répartition à cette date, aux taux actuels.</p>
    <h3>Lieux de stockage</h3><p>Créez un lieu dans le récapitulatif de l’accueil ou pendant la saisie. Pour une sortie de numéraire, choisissez la devise et le lieu.</p>
    <h3>Suivre les loyers</h3><p>Choisissez les biens loués, puis touchez un mois pour le marquer payé. Terminer conserve la fiche dans l’historique. Supprimer la location efface la fiche et ses règlements. Aucun loyer ne crée d’opération.</p>
    <h3>Changer d’appareil</h3><p>Sauvegardez la base, copiez le fichier .sqlite3 puis importez-le sur l’autre appareil. Les bases restent indépendantes. Pensez à exporter avant de désinstaller.</p>
    <p>Les montants des formulaires restent visibles pendant la saisie.</p>`,
        null,
        "",
        actions.files,
    );
actions.demo = () => {
    const apply = () => {
        resetSearch();
        return change("demo", {}, "", "home");
    };
    if (S.demo)
        confirmAction(
            "Quitter l’exemple ?",
            "Vos essais seront effacés. Vous retrouverez vos données personnelles.",
            apply,
            dismiss,
            "Quitter",
        );
    else return apply();
};
actions.file = async (kind) => {
    const data = await rpc(kind, {}, true);
    if (data?.cancelled) return;
    dismiss();
    notify(kind === "sqlite3" ? "Sauvegarde créée" : "Classeur exporté");
};
actions.backups = () =>
    sheet(
        "Copies de sécurité",
        hint("Chaque copie contient la base du téléphone juste avant un import.") +
            `<div class="panel">${join(S.backups, (name, i) =>
                row(
                    "safety",
                    "files",
                    dayText(name.slice(13, 17) + "-" + name.slice(17, 19) + "-" + name.slice(19, 21)) +
                        " à " +
                        name.slice(22, 24) +
                        " h " +
                        name.slice(24, 26) +
                        " min " +
                        name.slice(26, 28) +
                        " s",
                    "Examiner cette copie",
                    i,
                ),
            )}</div>`,
        null,
        "",
        actions.files,
    );
actions.safety = async (i) => preview(await rpc("safety", { index: Number(i) }));
actions.import = async () => preview(await rpc("import", {}, true));
function preview(data) {
    if (data.cancelled) return;
    const labels = [
        "Profils",
        "Groupes",
        "Entrées",
        "Sorties",
        "Devises",
        "Locations",
        "Règlements",
        "Lieux de stockage",
    ];
    sheet(
        "Vérifier l’import",
        hint(
            "Le fichier remplacera toutes les données du téléphone. Une copie de sécurité sera conservée.",
            true,
        ) +
            `<div class="bill stack tight"><b>Sur le téléphone → après import</b>
        ${join(labels, (label, i) => kv(label, data.before[i] + " → " + data.after[i]))}</div>${btn("close", "Annuler", "", "white")}`,
        () => {
            resetSearch();
            return change("restore", {}, "Import terminé", "home");
        },
        "Remplacer les données",
        async () => {
            await rpc("cancel");
            dismiss();
        },
    );
}
// En revenant au premier plan un autre jour, actualiser la date et les occupations.
document.addEventListener("visibilitychange", () => {
    if (document.hidden || !S || busy || closeSheet) return;
    const now = new Date();
    const localDate = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    if (localDate !== S.today) run(() => change("state", {}));
});
window.addEventListener("DOMContentLoaded", async () => {
    try {
        S = (await rpc("state")).state;
        render();
    } catch (e) {
        $("#main").innerHTML = `<h1>Patrimoine</h1>${hint(e.message, true)}
        <p>Fermez et rouvrez l’application. Si le problème persiste, vérifiez l’espace disponible et la version d’Android System WebView.</p>`;
    }
});
