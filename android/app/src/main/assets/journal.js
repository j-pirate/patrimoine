"use strict";
const entries = () => S.journal.filter((r) => !r.outflow_id);
const entryById = (id) => S.journal.find((r) => !r.outflow_id && r.id === id);
const keyOf = (r) => (r.outflow_id ? "o" : "i") + r.id;
const movement = (key) => S.journal.find((r) => keyOf(r) === key);
const labelOf = (r) => r.name || r.currency_name;
const lotsText = (lots) =>
    lots
        .filter((x) => x[1])
        .map(([kind, n]) => n + " × " + kind)
        .join(" · ");
const itemsText = (r) => (r.lots.length ? lotsText(r.lots) : r.quantity ? num(r.quantity) + " " + r.unit : "");
function newActions() {
    return `<div class="pair">${btn("entry", "Entrée", "plus")}${btn("exit", "Sortie", "minus", "white")}</div>`;
}
function movementRow(r) {
    const out = !!r.outflow_id;
    const sub = ["N° " + r.number, dayText(r.day), group() ? r.owner : null].filter(Boolean).join(" · ");
    return `<button type="button" class="row" data-act="detail" data-arg="${keyOf(r)}">
        <span class="badge ${r.kind}">${icon(r.kind)}</span>
        <span class="grow"><strong>${h(labelOf(r))}</strong><small>${h(sub)}</small>
        ${r.kind !== "cash" ? `<small>${h(mask(itemsText(r)))}</small>` : ""}
        ${r.storage_name ? `<small>${h(r.storage_label)}</small>` : ""}</span>
        <span class="end money"><strong class="${out ? "negative" : "positive"}">${out ? "−" : "+"}${h(amount(r.amount, r.code))}</strong>
        <small>${out ? "Sortie" : r.kind !== "cash" && r.linked ? "Reste " + h(amount(r.balance.amount, r.code)) : "Entrée"}</small></span></button>`;
}
let search;
function resetSearch() {
    search = { q: "", kind: "", direction: "", desc: false, page: 0 };
}
resetSearch();
function journalView() {
    return `<h1>Entrées et Sorties</h1>${group() ? "" : newActions()}
        <input id="search" type="search" placeholder="Nom, devise, lieu ou n°…" aria-label="Rechercher" value="${h(search.q)}">
        <div class="pair"><select id="category" aria-label="Catégorie">${option("", "Tout", search.kind)}
            ${join(Object.keys(titles), (k) => option(k, titles[k], search.kind))}</select>
        <select id="order" aria-label="Tri par date">${option("asc", "Date ↑", search.desc ? "" : "asc")}
            ${option("desc", "Date ↓", search.desc ? "desc" : "")}</select></div>
        <div class="chips">${join(
            [
                ["", "Toutes"],
                ["in", "Entrées"],
                ["out", "Sorties"],
            ],
            ([k, t]) =>
                `<button data-act="direction" data-arg="${k}" class="${search.direction === k ? "picked" : ""}">${t}</button>`,
        )}</div>
        <div id="rows" class="stack"></div>`;
}
function setupSearch() {
    $("#category").onchange = (e) => {
        search.kind = e.target.value;
        showRows(true);
    };
    $("#order").onchange = (e) => {
        search.desc = e.target.value === "desc";
        showRows(true);
    };
    $("#search").oninput = (e) => {
        search.q = e.target.value;
        showRows(true);
    };
    showRows();
}
function matches(r, q) {
    if (search.kind && r.kind !== search.kind) return false;
    if (search.direction && !!r.outflow_id !== (search.direction === "out")) return false;
    if (!q) return true;
    const m = /^(origine\s*)?n[°ºo]?\s*(\d+)$/.exec(q);
    if (m)
        return m[1]
            ? r.outflow_id && r.kind !== "cash" && entryById(r.entry_id).number === Number(m[2])
            : r.number === Number(m[2]);
    return [
        labelOf(r),
        r.owner,
        r.country,
        r.storage_label,
        titles[r.kind],
        itemsText(r),
        r.code,
        r.day,
        dayText(r.day),
        r.currency_name,
        "n° " + r.number,
    ]
        .join(" ")
        .toLowerCase()
        .includes(q);
}
function showRows(reset = false) {
    if (reset) search.page = 0;
    const q = search.q.trim().toLowerCase();
    const rows = S.journal.filter((r) => matches(r, q));
    if (!search.desc) rows.reverse();
    const pages = Math.ceil(rows.length / 24);
    search.page = Math.max(0, Math.min(search.page, pages - 1));
    const at = search.page * 24;
    $("#rows").innerHTML = rows.length
        ? `<div class="panel">${join(rows.slice(at, at + 24), movementRow)}</div>
        ${
            pages > 1
                ? `<div class="bar">${ib("jump", "prev", "Page précédente", -1)}<span>Page ${search.page + 1} sur ${pages}</span>
            ${ib("jump", "next", "Page suivante", 1)}</div>`
                : ""
        }`
        : hint(S.journal.length ? "Aucun résultat pour ces critères." : "Aucune opération enregistrée.");
}
actions.jump = (v) => {
    search.page += Number(v);
    showRows();
    window.scrollTo(0, 0);
};
actions.direction = (v) => {
    search.direction = v;
    search.page = 0;
    render();
};
actions.filter = (k) => {
    resetSearch();
    search.kind = k;
    go("journal");
};
actions.detail = (key) => {
    const r = movement(key),
        out = !!r.outflow_id,
        balance = r.balance;
    const source = out && r.kind !== "cash" ? entryById(r.entry_id) : null;
    const remaining =
        !out && r.kind !== "cash"
            ? `<div class="bill stack tight">${kv("Reste", amount(balance.amount, r.code))}
        ${kv("Quantité", mask(itemsText({ ...balance, unit: r.unit }) || "0"))}</div>`
            : "";
    sheet(
        (out ? "Sortie" : "Entrée") + " n° " + r.number,
        `<h2>${h(labelOf(r))}</h2><div class="bill stack">
        ${kv("Profil", r.owner)}${kv("Date", dayText(r.day))}${kv("Catégorie", titles[r.kind])}
        ${kv("Devise", r.code)}${r.country ? kv("Pays", r.country) : ""}
        ${r.storage_label ? kv("Lieu de stockage", r.storage_label) : ""}
        ${r.kind !== "cash" ? kv("Détail", mask(itemsText(r))) : ""}
        ${kv(out ? "Déduction" : "Valeur", amount(r.amount, r.code))}</div>${remaining}
        ${
            source
                ? `<h3>Origine de la sortie</h3><div class="panel">${row(
                      "detail",
                      r.kind,
                      "N° " + source.number + " · " + labelOf(source),
                      amount(r.amount, r.code),
                      "i" + source.id,
                  )}</div>`
                : ""
        }
        ${
            group()
                ? ""
                : `${!out && r.available ? btn("exit", "Sortir", "minus", "ghost", key) : ""}
        <div class="pair">${btn("editMove", "Modifier", "edit", "white", key)}
        ${btn("deleteMove", "Supprimer", "trash", "danger", key)}</div>`
        }`,
    );
};
actions.deleteMove = (key) => {
    const r = movement(key);
    confirmAction(
        "Supprimer l’opération n° " + r.number + " ?",
        "Les soldes et les numéros du journal seront recalculés.",
        () =>
            change(
                r.outflow_id ? "removeExit" : "removeEntry",
                { entry: r.entry_id, key: r.id },
                "Opération supprimée",
            ),
        () => actions.detail(key),
    );
};
actions.editMove = (key) => {
    const r = movement(key);
    return r.outflow_id ? exitForm(entryById(r.entry_id), r) : entryForm(r.kind, r);
};
function lotRow([name, n] = ["", ""]) {
    return `<div class="lot">${field("type", "Type", name, "Ex. Garage", 'required maxlength="48"')}
        ${field("count", "Nombre", n, "Ex. 3", 'required type="number" step="1" min="1" max="999999" inputmode="numeric"')}
        ${ib("removeLot", "close", "Retirer ce type")}</div>`;
}
actions.removeLot = (_, b) => {
    if (document.querySelectorAll(".lot").length > 1) b.closest(".lot").remove();
};
actions.addLot = () => $("#lots").insertAdjacentHTML("beforeend", lotRow());
actions.entry = () => entryForm("cash");
function entryForm(kind, original = null, draft = {}) {
    const data = { ...original, ...draft },
        editing = !!original;
    let selected = kind;
    function storage(selectedId) {
        return `<div class="pair"><label>Lieu de stockage (facultatif)
            <select name="storage_id">
                ${option("", S.unlocated, selectedId ? null : "")}
                ${join(S.storagePlaces, ([id, , label]) => option(id, label, Number(selectedId)))}
            </select></label>
            <button type="button" class="link" id="new-storage">Ajouter un lieu</button></div>`;
    }
    function fields(k) {
        const r = data.kind === k ? data : {};
        if (k === "cash")
            return (
                field("name", "Nom ou descriptif (facultatif)", r.name, "Ex. Salaire", 'maxlength="100"') +
                storage(r.storage_id)
            );
        const name = field(
            "name",
            "Nom",
            r.name,
            k === "metal" ? "Ex. Or" : "Ex. Résidence du Parc",
            'required maxlength="80"',
        );
        if (k === "metal")
            return (
                name +
                `<div class="pair">${decimal("quantity", "Quantité", r.quantity, "Ex. 12,5")}
            <label>Unité<select name="unit">${join(["g", "kg", "unité"], (u) => option(u, u, r.unit))}</select></label></div>` +
                storage(r.storage_id)
            );
        return (
            name +
            field("country", "Pays", r.country, "Ex. France", 'required maxlength="80"') +
            `<div id="lots" class="stack tight">${r.lots ? join(r.lots, lotRow) : lotRow()}</div>
            ${btn("addLot", "Ajouter un type de bien", "plus", "ghost")}`
        );
    }
    const picker = `<div class="grid three" id="kinds">${join(
        ["cash", "metal", "property"],
        (k) =>
            `<button type="button" data-kind="${k}" class="tile ${k} ${k === kind ? "picked" : ""}">
        <span class="badge">${icon(k)}</span>${titles[k]}</button>`,
    )}</div>`;
    sheet(
        editing ? "Modifier l’entrée n° " + data.number : "Nouvelle entrée",
        (data.linked
            ? hint("Cette entrée finance des sorties. Conservez son identité et sa devise.")
            : picker) +
            `<div id="specific" class="stack">${fields(kind)}</div>
        ${when("day", "Date", data.day || S.today)}
        <div class="pair">${decimal("amount", kind === "cash" ? "Montant" : "Prix d’achat total", data.amount)}
        ${currency(data.code)}</div>`,
        async (fd) => {
            const p = Object.fromEntries(fd);
            p.storage_id = p.storage_id ? Number(p.storage_id) : null;
            const counts = fd.getAll("count");
            p.lots = fd.getAll("type").map((label, i) => [label, Number(counts[i])]);
            await saveEntry({ ...p, kind: selected, key: data.id });
        },
    );
    async function saveEntry(values) {
        try {
            await change("entry", values, "Entrée enregistrée");
        } catch (error) {
            if (!error.purchaseLeases) throw error;
            sheet(
                "Vérifier la date d’achat",
                hint(error.message, true) +
                    `<p>Date d’achat proposée · ${h(dayText(values.day))}</p><div class="bill stack tight">
                    ${join(error.purchaseLeases, ([, tenant, start]) => kv(tenant, dayText(start)))}</div>
                    ${btn("close", "Revenir à la fiche", "", "white")}`,
                () => saveEntry({ ...values, confirmed_leases: error.purchaseLeases }),
                "Confirmer la date",
                () => entryForm(values.kind, original, values),
            );
        }
    }
    function bindStorage() {
        const add = $("#new-storage");
        if (add)
            add.onclick = () => {
                const values = { ...Object.fromEntries(new FormData($("#form"))), kind: selected };
                const back = () => entryForm(selected, original, values);
                storageForm(null, (id) => entryForm(selected, original, { ...values, storage_id: id }), back);
            };
    }
    bindStorage();
    if ($("#kinds"))
        $("#kinds").onclick = (e) => {
            const tile = e.target.closest("[data-kind]");
            if (!tile || selected === tile.dataset.kind) return;
            $("#kinds .picked").classList.remove("picked");
            tile.classList.add("picked");
            selected = tile.dataset.kind;
            $("#specific").innerHTML = fields(selected);
            bindStorage();
            $('#form [name="amount"]').parentElement.firstChild.textContent =
                selected === "cash" ? "Montant" : "Prix d’achat total";
        };
}
actions.exit = (key) => {
    if (key) return exitForm(movement(key));
    const seen = new Set(),
        list = entries().filter((r) => {
            if (!r.available) return false;
            if (r.kind !== "cash") return true;
            const bucket = [r.code, r.storage_id].join("/");
            if (seen.has(bucket)) return false;
            seen.add(bucket);
            return true;
        });
    sheet(
        "Nouvelle sortie",
        list.length
            ? `<p>Choisissez la devise et le lieu, ou le lot à utiliser.</p><div class="panel">
        ${join(list, (r) =>
            r.kind === "cash"
                ? row("exit", "cash", r.code + " · " + r.currency_name, r.storage_label, keyOf(r))
                : row(
                      "exit",
                      r.kind,
                      "N° " + r.number + " · " + r.name,
                      [r.storage_label || r.country, mask(itemsText({ ...r.balance, unit: r.unit }))]
                          .filter(Boolean)
                          .join(" · "),
                      keyOf(r),
                  ),
        )}</div>`
            : hint("Aucune entrée disponible pour ce profil. Ajoutez une entrée ou vérifiez les sorties."),
    );
};
async function exitForm(r, out = null) {
    const money = r.kind === "cash",
        metal = r.kind === "metal";
    const p = { entry: r.id, key: out?.id, day: out?.day || S.today };
    let limit = await rpc("limit", p);
    const old = new Map(out?.lots || []);
    const controls = money
        ? field(
              "description",
              "Nom ou descriptif (facultatif)",
              out?.description,
              "Ex. Courses",
              'maxlength="100"',
          ) + decimal("amount", "Montant en " + r.code, out?.amount)
        : metal
          ? decimal("quantity", "Quantité en " + r.unit, out?.quantity, "Ex. 2,5")
          : join(limit.lots, ([name, n], i) =>
                n
                    ? field(
                          "lot" + i,
                          name + " · " + n + " disponible(s)",
                          old.get(name) || "",
                          "0",
                          'type="number" inputmode="numeric" min="0" max="' + n + '" step="1"',
                      )
                    : "",
            ) +
            (r.lots.length > 1
                ? decimal("amount", "Part du prix d’achat en " + r.code, out?.amount, "Ex. 12 000", false) +
                  hint(
                      "Pour une sortie partielle, précisez le coût des biens retirés. Le dernier retrait solde le lot.",
                  )
                : "");
    sheet(
        out ? "Modifier la sortie n° " + out.number : "Nouvelle sortie",
        `<strong>${h(money ? r.code + " · " + r.currency_name : "N° " + r.number + " · " + r.name + (r.country ? " · " + r.country : ""))}</strong>
        ${r.storage_label ? `<p>${h(r.storage_label)}</p>` : ""}
        ${when("day", "Date de sortie", p.day)}<div class="bar">
        <strong id="limit"></strong>${link("all", "Tout retirer")}</div>
        ${controls}`,
        (fd) => {
            const lots = (limit.lots || [])
                .map(([name], i) => [name, Number(fd.get("lot" + i))])
                .filter((x) => x[1] > 0);
            return change("exit", { ...p, ...Object.fromEntries(fd), lots }, "Sortie enregistrée");
        },
    );
    const form = $("#form"),
        f = form.elements;
    let seq = 0;
    function display() {
        $("#limit").textContent =
            "Disponible · " + (metal ? num(limit.quantity) + " " + r.unit : cash(limit.amount, r.code));
    }
    async function refresh() {
        const t = ++seq;
        if (!f.day.value) return;
        try {
            const next = await rpc("limit", { ...p, day: f.day.value });
            if (t !== seq || !form.isConnected) return;
            limit = next;
            display();
        } catch (e) {
            if (t === seq && form.isConnected) report(e);
        }
    }
    display();
    if (money) {
        f.day.onchange = refresh;
    }
    actions.all = async () => {
        if (money) {
            await refresh();
            f.amount.value = num(limit.amount);
        } else if (metal) f.quantity.value = num(limit.quantity);
        else {
            limit.lots.forEach(([, n], i) => {
                if (n) f["lot" + i].value = n;
            });
            if (f.amount) f.amount.value = num(limit.amount);
        }
    };
}
