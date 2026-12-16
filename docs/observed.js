"use strict";

const $ = (id) => document.getElementById(id);
const full = new Intl.NumberFormat("en-GB");
const compact = new Intl.NumberFormat("en-GB", { notation: "compact", maximumFractionDigits: 2 });
const rate = new Intl.NumberFormat("en-GB", { style: "percent", maximumFractionDigits: 1 });
const money = (value, currency) => value === null ? "—" : new Intl.NumberFormat("en-GB", {
  style: "currency", currency, notation: "compact", maximumFractionDigits: 2,
}).format(value);
const corridor = (row) => row.origin + " → " + row.destination;
let payload;

function node(tag, label, cls) {
  const item = document.createElement(tag);
  if (label !== undefined) item.textContent = label;
  if (cls) item.className = cls;
  return item;
}

function setOptions(select, values, start, preferred) {
  select.replaceChildren(new Option(start, ""), ...values.map((value) => new Option(value, value)));
  select.value = preferred;
}

function sum(rows, key) {
  const values = rows.map((row) => row[key]);
  return values.length && values.every((value) => Number.isFinite(value))
    ? values.reduce((total, value) => total + value, 0) : null;
}

function render() {
  const { report, settings } = payload;
  const paymentFeed = report.kind === "payments";
  const trend = report.rows.filter((row) => (!$("corridor").value || corridor(row) === $("corridor").value)
    && (!$("currency").value || row.currency === $("currency").value));
  const rows = trend.filter((row) => !$("period").value || row.period === $("period").value);
  const count = sum(rows, "count");
  const currencies = Array.from(new Set(rows.map((row) => row.currency)));
  const value = currencies.length === 1 ? sum(rows, "amount") : null;
  const settled = sum(rows, "settled");
  const within = sum(rows, "on_time");
  const average = value !== null && count ? value / count : null;

  $("count-label").textContent = paymentFeed ? "Accepted payments" : "Reported transfers";
  $("volume").textContent = count === null ? "—" : compact.format(count);
  $("volume-note").textContent = count === null ? "Observation missing in selection" : full.format(count) + " transfers";
  $("value").textContent = money(value, currencies[0]);
  $("value-note").textContent = currencies.length > 1 ? "Select one currency to compare values" : "Values shown in source currency";
  $("third-label").textContent = paymentFeed ? `Settled within ${settings.sla_hours}h` : "Average transfer value";
  $("third").textContent = paymentFeed ? (settled ? rate.format(within / settled) : "—") : money(average, currencies[0]);
  $("third-note").textContent = paymentFeed ? (settled ? `Among ${full.format(settled)} settled payments` : "No settled payments") : "Reported value per transfer";
  $("excluded").textContent = full.format(report.quality.excluded);
  $("quality").textContent = `${full.format(report.quality.accepted)} accepted source rows in this dataset`;
  $("filter-status").textContent = `Showing ${rows.length} reporting groups.`;

  const periods = Array.from(new Set(trend.map((row) => row.period))).sort().slice(-16);
  const totals = periods.map((period) => sum(trend.filter((row) => row.period === period), "count"));
  const maximum = Math.max(1, ...totals);
  $("bars").replaceChildren(...periods.map((period, index) => {
    const total = totals[index];
    const row = node("div", undefined, "bar-row");
    const track = node("div", undefined, "track");
    track.setAttribute("aria-hidden", "true");
    const bar = node("span", undefined, "fill");
    bar.style.width = `${(total ?? 0) / maximum * 100}%`;
    track.append(bar);
    row.append(node("span", period), track, node("span", total === null ? "—" : compact.format(total), "bar-value"));
    return row;
  }));

  $("definition").textContent = paymentFeed
    ? "Monthly groups use the UTC receipt date. The SLA denominator is settled payments only."
    : "ECB PAY · Quarterly outward credit transfers. Each reporting corridor is displayed as published.";
  $("table-end").textContent = paymentFeed ? "SLA met" : "Average value";
  $("rows").replaceChildren(...rows.slice().reverse().map((row) => {
    const tr = node("tr");
    const title = node("th", corridor(row));
    title.scope = "row";
    tr.append(title, node("td", row.period), node("td", row.count === null ? "—" : full.format(row.count)),
      node("td", money(row.amount, row.currency)), node("td", paymentFeed ?
        (row.settled ? rate.format(row.on_time / row.settled) : "—") :
        money(row.amount !== null && row.count ? row.amount / row.count : null, row.currency)));
    return tr;
  }));
}

function initialise(result) {
  payload = result;
  const { report, dataset, settings } = result;
  $("brand").textContent = settings.title;
  $("dataset").textContent = dataset.title;
  if (/^https?:\/\//i.test(dataset.source)) {
    $("source").href = dataset.source;
    $("source").hidden = false;
  } else {
    $("source").hidden = true;
  }
  $("scope").replaceChildren(node("span", report.kind === "ecb" ? "ECB Data Portal" : "Imported payment events"),
    node("span", `${report.rows.length} reporting groups`));
  $("hero-text").textContent = report.kind === "ecb"
    ? "Analyse observed credit transfer counts and values reported by the European Central Bank."
    : "Compare payment volumes, currencies and actual settlement timing from your imported data.";
  setOptions($("corridor"), Array.from(new Set(report.rows.map(corridor))).sort(), "All corridors", "");
  const currencies = Array.from(new Set(report.rows.map((row) => row.currency))).sort();
  setOptions($("currency"), currencies, "All currencies", "");
  $("currency-label").hidden = currencies.length < 2;
  const dates = Array.from(new Set(report.rows.map((row) => row.period))).sort().reverse();
  setOptions($("period"), dates, "All periods", dates[0]);
  render();
}

$("corridor").addEventListener("change", render);
$("period").addEventListener("change", render);
$("currency").addEventListener("change", render);
initialise(window.BANK_REPORT);
if (location.protocol.startsWith("http")) {
  fetch("api/report", { cache: "no-store" }).then((response) => response.ok ? response.json() : null)
    .then((result) => { if (result?.report?.kind) initialise(result); }).catch(() => {});
}
