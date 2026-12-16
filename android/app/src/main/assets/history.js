"use strict";

// Les soldes et les parts proviennent du même calcul que sur Linux.
function historyRing(parts) {
    const length = 2 * Math.PI * 40;
    let offset = 0;
    const arcs = join(parts, (part) => {
        const size = part.fraction * length;
        const arc = `<circle cx="50" cy="50" r="40" stroke="${part.color}"
            stroke-dasharray="${size} ${length}" stroke-dashoffset="${-offset}"/>`;
        offset += size;
        return arc;
    });
    return `<svg class="composition" aria-hidden="true" viewBox="0 0 100 100" fill="none" stroke-width="19">
        <g transform="rotate(-90 50 50)">${arcs || '<circle cx="50" cy="50" r="40" stroke="#dce6e7"/>'}</g></svg>`;
}

function historyLine(points) {
    // Une conversion manquante interrompt le tracé, sans faire retomber le solde à zéro.
    const x = (i) => (100 * (i + 0.5)) / points.length;
    return `<svg class="trend" aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
        <defs><linearGradient id="tint" x1="0" x2="0" y1="0" y2="100" gradientUnits="userSpaceOnUse">
        <stop stop-color="#1baf8c" stop-opacity=".22"/><stop offset="1" stop-color="#1baf8c" stop-opacity=".02"/>
        </linearGradient></defs>
        ${join(points, (p, i) => {
            if (!i || p.position == null || points[i - 1].position == null) return "";
            const segment = `M${x(i - 1)} ${100 - 100 * points[i - 1].position}L${x(i)} ${100 - 100 * p.position}`;
            return `<path d="${segment}V100H${x(i - 1)}Z" fill="url(#tint)"/>
                <path d="${segment}" fill="none" stroke="#07816d" stroke-width="2.4" vector-effect="non-scaling-stroke"
                ${p.projected ? 'stroke-dasharray="4 3"' : ""}/>`;
        })}</svg>`;
}

function historyDetail(p) {
    const note = p.missing.length ? "Taux manquant pour " + p.missing.join(", ") : "Solde nul à cette date.";
    return `<div class="split"><span class="muted">${h(p.title)}${p.projected ? " · à venir" : ""}</span>
        <strong class="money">${h(p.usd)}</strong></div>
        ${
            p.parts.length
                ? `<div class="flow">${historyRing(p.parts)}<div class="grow stack tight">
        ${join(
            p.parts,
            (part) => `<div class="split"><span><i style="background:${part.color}"></i>${h(part.name)}</span>
        <b>${h(part.pct)}</b></div>`,
        )}</div></div>`
                : `<small>${h(note)}</small>`
        }`;
}

function drawHistory(data) {
    const root = $("#history");
    const { points, span, year, ticks } = data;
    const currentYear = Number(S.today.slice(0, 4));
    const future = points.some((p) => p.projected);
    root.innerHTML = `<div class="split"><h2>Évolution du patrimoine</h2><span class="tag">USD</span></div>
        <div class="intervals">${join([1, 5, 10], (n) => `<button data-act="period" data-arg="${n}" aria-pressed="${n === span}">${n === 1 ? "1 an" : n + " ans"}</button>`)}</div>
        <div class="bar calendar">${ib("shiftYear", "prev", "Année précédente", -1)}
        <div class="flow">${span === 1 ? "" : year - span + 1 + " –"}
        <input aria-label="Année de fin" inputmode="numeric" type="number" min="${span}" max="${currentYear}" value="${year}"></div>
        ${ib("shiftYear", "next", "Année suivante", 1)}</div>
        <div class="evolution">
        ${join(ticks, (t) => `<div class="tick" style="bottom:${100 * t.position}%"><span>${h(t.label)}</span></div>`)}
        ${historyLine(points)}
        ${join(points, (p) => {
            const short = span === 1 ? p.label[0].toUpperCase() : span === 10 ? p.label.slice(-2) : p.label;
            const label = [
                p.title + (p.projected ? " · à venir" : ""),
                p.usd,
                ...p.missing,
                ...p.parts.map((c) => c.name + " " + c.pct),
            ].join(" · ");
            return `<button type="button" class="sample" aria-label="${h(label)}" title="${h(label)}">
            <span class="track">${p.position == null ? "?" : `<i style="bottom:${100 * p.position}%"></i>`}</span>
            <span>${h(short)}</span>${historyRing(p.parts)}</button>`;
        })}</div>
        <div class="snapshot stack tight" aria-live="polite"></div>
        <small>Touchez une date pour voir sa répartition. Conversion aux taux actuels.${future ? " Les pointillés indiquent les dates à venir d’après les opérations saisies." : ""}</small>
        ${data.missing.length ? btn("nav", "Renseigner les taux · " + data.missing.join(", "), "rates", "white", "rates") : ""}`;
    const arrows = root.querySelectorAll(".calendar button");
    arrows[0].disabled = year <= span;
    arrows[1].disabled = year >= currentYear;
    const input = root.querySelector("input");
    input.addEventListener("change", () => {
        const next = input.valueAsNumber;
        input.value = year;
        if (!Number.isInteger(next) || next < span || next > currentYear) {
            notify(`Choisissez une année entre ${span} et ${currentYear}.`);
        } else if (next !== year) run(() => loadHistory(next, span));
    });
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") input.blur();
    });
    const samples = root.querySelectorAll(".sample");
    function select(i) {
        data.selected = i;
        samples.forEach((b, j) => b.setAttribute("aria-pressed", j === i));
        root.querySelector(".snapshot").innerHTML = historyDetail(points[i]);
    }
    samples.forEach((button, i) => {
        const show = () => {
            if (data.selected !== i) select(i);
        };
        button.addEventListener("pointerenter", (e) => {
            if (e.pointerType === "mouse") show();
        });
        button.addEventListener("click", show);
        button.addEventListener("focus", show);
    });
    select(data.selected);
}

async function loadHistory(year, span) {
    S.history = await rpc("history", { year, span });
    drawHistory(S.history);
}
actions.period = (arg) => loadHistory(Math.max(S.history.year, Number(arg)), Number(arg));
actions.shiftYear = (arg) => loadHistory(S.history.year + Number(arg), S.history.span);
