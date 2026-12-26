"use strict";
const months = [
    "Janvier",
    "Février",
    "Mars",
    "Avril",
    "Mai",
    "Juin",
    "Juillet",
    "Août",
    "Septembre",
    "Octobre",
    "Novembre",
    "Décembre",
];
const leaseById = (id) => S.leases.find((l) => l.id === Number(id));
const unitText = (u) => u.name + " · " + u.kind + " " + u.serial + " · " + u.country;
const unitsText = (l) => l.units.map(unitText).join(" / ");
const statusTag = (l) =>
    `<span class="tag ${l.state === "Terminée" ? "old" : l.state === "À venir" ? "future" : ""}">${l.state}</span>`;
const blockName = (b) => {
    const a = entryById(b.asset);
    return (
        "N° " +
        a.number +
        " · " +
        a.name +
        " · " +
        b.kind +
        " (" +
        a.country +
        ")" +
        (group() ? " · " + a.owner : "")
    );
};
function rentView() {
    const current = S.leases.filter((l) => l.state !== "Terminée");
    const past = S.leases.filter((l) => l.state === "Terminée");
    const count = S.blocks.reduce((sum, b) => sum + b.count, 0);
    const busyCount = S.blocks.reduce((sum, b) => sum + Object.keys(b.busy).length, 0);
    const list = (records) =>
        `<div class="stack tight">${join(
            records,
            (l) =>
                `<button class="card stack tight" data-act="lease" data-arg="${l.id}">
        <div class="split"><strong>${h(l.tenant)}</strong>${statusTag(l)}</div>
        <small>${h(unitsText(l))}</small><div class="split"><small>${group() ? h(owner(l.person)) + " · " : ""}${dayText(l.start)}</small>
        <strong class="positive">${h(amount(l.total, l.code))} TTC</strong></div></button>`,
        )}</div>`;
    return `<div class="bar"><h1>Loyers</h1>${ib("file", "save", "Exporter les loyers", "rents")}</div>
        ${
            count
                ? `<button class="card split" data-act="stock"><span class="badge">${icon("rent")}</span>
            <span class="grow"><strong>${busyCount} sur ${count} en location</strong>
            <small>Consulter les biens et leurs numéros</small></span>${icon("next")}</button>`
                : hint("Aucun bien disponible. Les fiches passées restent consultables.")
        }
        ${group() ? "" : count ? btn("newLease", "Nouvelle location", "plus") : btn("property", "Ajouter un bien immobilier", "plus")}
        ${current.length ? list(current) : hint("Aucune location en cours ou à venir.")}
        ${past.length ? `<h2>Historique</h2>${list(past)}` : ""}
        <p>Les loyers sont suivis séparément. Cocher un paiement ne modifie pas le patrimoine.</p>`;
}
actions.property = () => entryForm("property");
actions.stock = () =>
    sheet(
        "Biens immobiliers",
        join(
            S.blocks,
            (b, i) =>
                `<div class="bill stack tight"><strong>${h(blockName(b))}</strong>
    ${kv("Biens conservés", b.count + " / " + b.initial)}${kv("Numéros", b.selected)}
    ${kv("Loués", Object.keys(b.busy).length)}
    ${b.review ? hint("Vérifiez les numéros après la sortie.", true) : ""}
    ${!group() && b.count < b.initial ? link("serials", "Préciser les numéros conservés", i) : ""}</div>`,
        ),
    );
actions.serials = (i) => {
    const b = S.blocks[i];
    sheet(
        "Numéros conservés",
        hint(blockName(b) + " · " + b.count + " bien(s) à indiquer, de 1 à " + b.initial) +
            field("selected", "Numéros ou plages", b.selected, "Ex. 1, 3-5", "required"),
        async (fd) => {
            await change("serials", { block: Number(i), selected: fd.get("selected") }, "Numéros enregistrés");
            actions.stock();
        },
        "Enregistrer",
        actions.stock,
    );
};
actions.newLease = () => leaseForm(null);
actions.editLease = (id) => leaseForm(leaseById(id));
actions.endLease = (id) => leaseForm(leaseById(id), true);
function leaseForm(previous, end = false) {
    const l = previous || {};
    const back = previous ? () => actions.lease(l.id) : dismiss;
    const picked = new Set();
    const choose = previous
        ? hint(unitsText(l))
        : `<h3>Biens à louer</h3><select id="block" aria-label="Lot">
        ${join(S.blocks, (b, i) => option(i, blockName(b), 0))}</select>
        <div id="units"></div><strong id="picked"></strong><small id="availability" role="status"></small>`;
    const fields =
        field("tenant", "Locataire", l.tenant, "Ex. Camille Durand", 'required maxlength="100"') +
        when("start", "Début de location", l.start || S.today) +
        when("release", "Premier jour libre (facultatif)", l.release, true) +
        `<div class="pair">${decimal("net", "Loyer HT", l.net, "Ex. 850")}
        ${decimal("tax", "Montant de TVA", l.tax, "Ex. 20", false)}</div>` +
        field(
            "code",
            "Devise du loyer",
            l.code || "EUR",
            "Ex. EUR",
            'required maxlength="3" autocapitalize="characters"',
        );
    sheet(
        end ? "Terminer la location" : previous ? "Modifier la location" : "Nouvelle location",
        end
            ? hint("La fiche et les règlements restent dans l’historique.") +
                  when("release", "Premier jour libre", l.release || S.today)
            : choose + fields,
        async (fd) => {
            const values = end
                ? {
                      tenant: l.tenant,
                      start: l.start,
                      net: l.net,
                      tax: l.tax,
                      code: l.code,
                      release: fd.get("release"),
                  }
                : Object.fromEntries(fd);
            const id = await change(
                "lease",
                { ...values, key: l.id, units: [...picked].map((v) => v.split("/").map(Number)) },
                "Location enregistrée",
            );
            actions.lease(id);
        },
        end ? "Confirmer la date" : "Enregistrer",
        back,
    );
    if (previous) return;
    const form = $("#form");
    const units = $("#units");
    const status = $("#availability");
    const submit = $(".foot button");
    let offset = 0;
    let request = 0;
    let ready = false;
    let issues = {};

    function updateSelection() {
        $("#picked").textContent = picked.size + " bien(s) sélectionné(s)";
        const conflict = [...picked].some((value) => issues[value]);
        submit.disabled = !ready || conflict;
        if (ready) {
            status.textContent = conflict
                ? "Un bien sélectionné est indisponible sur cette période. Modifiez les dates ou la sélection."
                : "";
        }
    }

    async function drawUnits() {
        const i = Number($("#block").value),
            b = S.blocks[i];
        let skip = offset;
        const list = [];
        for (const [lo, hi] of b.spans) {
            if (skip >= hi - lo + 1) {
                skip -= hi - lo + 1;
                continue;
            }
            for (let n = lo + skip; n <= hi && list.length < 12; n++) list.push(n);
            skip = 0;
            if (list.length === 12) break;
        }
        units.innerHTML = `<small>${h(blockName(b))}</small>${join(list, (n) =>
            check("unit", i + "/" + n, b.kind + " " + n, picked.has(i + "/" + n)),
        )}
        ${
            b.count > 12
                ? `<div class="bar">${ib("unitPage", "prev", "Biens précédents", -12)}
        <small>${offset + 1} à ${offset + list.length} sur ${b.count}</small>
        ${ib("unitPage", "next", "Biens suivants", 12)}</div>`
                : ""
        }`;
        const inputs = [...units.querySelectorAll('input[name="unit"]')];
        inputs.forEach((input) => (input.disabled = true));
        const currentRequest = ++request;
        ready = false;
        updateSelection();
        const start = form.elements.start.value;
        const release = form.elements.release.value;
        if (!start || (release && release <= start)) {
            status.textContent = start
                ? "Le premier jour libre doit suivre le début de la location."
                : "Choisissez une date de début.";
            return;
        }
        status.textContent = "Vérification des disponibilités…";
        const candidates = new Set([...picked, ...inputs.map((input) => input.value)]);
        try {
            const result = await rpc("leaseAvailability", {
                start,
                release,
                units: [...candidates].map((value) => value.split("/").map(Number)),
            });
            if (currentRequest !== request || !form.isConnected) return;
            issues = result;
            ready = true;
            for (const input of inputs) {
                const issue = issues[input.value];
                const number = input.value.split("/")[1];
                input.disabled = Boolean(issue) && !input.checked;
                input.nextSibling.textContent = b.kind + " " + number + " · " + (issue || "Disponible");
            }
            updateSelection();
        } catch (error) {
            if (currentRequest === request && form.isConnected) status.textContent = error.message;
        }
    }
    units.onchange = (e) => {
        const el = e.target;
        if (el.checked) picked.add(el.value);
        else {
            picked.delete(el.value);
            el.disabled = Boolean(issues[el.value]);
        }
        updateSelection();
    };
    $("#block").onchange = () => {
        offset = 0;
        drawUnits();
    };
    actions.unitPage = (delta) => {
        const next = offset + Number(delta);
        if (next >= 0 && next < S.blocks[$("#block").value].count) {
            offset = next;
            return drawUnits();
        }
    };
    form.elements.start.onchange = form.elements.release.onchange = drawUnits;
    drawUnits();
}
function yearText(year) {
    return String(year).padStart(4, "0");
}
function monthName(month) {
    return months[Number(month.slice(5)) - 1] + " " + month.slice(0, 4);
}
function calendar(l, year) {
    return `<div class="bar">${ib("year", "prev", "Année précédente", year - 1)}
        <input style="width:105px;text-align:center" type="number" id="year" min="1" max="9999"
        inputmode="numeric" aria-label="Année" value="${year}">${ib("year", "next", "Année suivante", year + 1)}</div>
        <div class="grid months">${join(months, (m, i) => {
            const key = yearText(year) + "-" + String(i + 1).padStart(2, "0");
            const eligible = key >= l.start.slice(0, 7) && (!l.last || key <= l.last);
            const paid = Object.hasOwnProperty.call(l.payments, key);
            return `<button type="button" class="month ${paid ? "paid" : ""}" data-act="pay" data-arg="${key}"
                ${!eligible ? "disabled" : ""}>${m} ${paid ? "✓" : ""}
                <small>${!eligible ? "Hors location" : paid ? (l.payments[key] ? dayText(l.payments[key]) : "Payé") : "Non payé"}</small></button>`;
        })}</div>`;
}
actions.lease = (id) => leaseSheet(leaseById(id));
function leaseSheet(l, selectedYear = null) {
    const first = Number(l.start.slice(0, 4)),
        last = Number(l.last?.slice(0, 4) || 9999);
    const year = selectedYear || Math.max(first, Math.min(last, Number(S.today.slice(0, 4))));
    sheet(
        l.tenant,
        `<div class="bar">${statusTag(l)}<b>${h(owner(l.person))}</b></div>
        <p>${h(unitsText(l))}</p><div class="bill stack tight">
        ${kv("Début", dayText(l.start))}${l.release ? kv("Premier jour libre", dayText(l.release)) : ""}
        ${kv("Loyer HT", amount(l.net, l.code))}${kv("TVA", amount(l.tax, l.code))}
        ${kv("TTC", amount(l.total, l.code) + " · " + l.code)}</div>
        <h3>Règlements mensuels</h3><div id="calendar" class="stack tight"></div>
        ${
            group()
                ? ""
                : btn("editLease", "Modifier la fiche", "edit", "ghost", l.id) +
                  (!l.release ? btn("endLease", "Terminer la location", "", "white", l.id) : "") +
                  btn("removeLease", "Supprimer la location", "trash", "danger", l.id)
        }`,
    );
    function show(y) {
        $("#calendar").innerHTML = calendar(l, y);
        $("#year").onchange = (e) => actions.year(e.target.value);
        actions.year = (v) => {
            const year = Number(v);
            if (year >= 1 && year <= 9999 && Number.isInteger(year)) show(year);
            else {
                $("#year").value = y;
                notify("Année incorrecte.");
            }
        };
        actions.pay = (month) => {
            if (!group()) payment(l, month, y);
            else notify("Choisissez le profil du propriétaire pour modifier les règlements.");
        };
        actions.removeLease = () => {
            if (group()) return;
            sheet(
                "Supprimer la location ?",
                `<strong>${h(l.tenant)} · ${dayText(l.start)}</strong><p>${h(unitsText(l))}</p>` +
                    hint(
                        "Cette fiche et tous ses règlements seront définitivement effacés. Les biens et les opérations du journal seront conservés.",
                        true,
                    ) +
                    btn("close", "Annuler", "", "white"),
                () => change("removeLease", { key: l.id }, "Location supprimée"),
                "Supprimer",
                () => leaseSheet(l, y),
            );
            $(".foot button").classList.add("danger");
        };
    }
    show(year);
}
function payment(l, month, y) {
    const paid = Object.hasOwnProperty.call(l.payments, month);
    const back = () => leaseSheet(l, y);
    sheet(
        monthName(month),
        hint(l.tenant + " · " + amount(l.total, l.code)) +
            check("paid", "yes", "Loyer payé", true) +
            when("date", "Date de paiement (facultative)", paid ? l.payments[month] : "", true) +
            link("today", "Aujourd’hui"),
        async (fd) => {
            await change(
                "pay",
                { key: l.id, month, paid: fd.has("paid"), date: fd.has("paid") ? fd.get("date") : "" },
                "Règlement mis à jour",
            );
            leaseSheet(leaseById(l.id), y);
        },
        "Enregistrer",
        back,
    );
    actions.today = () => {
        $("#form").elements.date.value = S.today;
    };
    $("#form").elements.paid.onchange = (e) => {
        $("#form").elements.date.disabled = !e.target.checked;
        $('[data-act="today"]').disabled = !e.target.checked;
    };
}
