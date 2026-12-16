"use strict";

const data = window.PAYMENTS_DATA;
const markets = { GB: "United Kingdom", DE: "Germany", SG: "Singapore" };
const reasonLabels = {
  duplicate_id: "Duplicate payment ID",
  missing_id: "Missing payment ID",
  invalid_amount: "Invalid amount",
  unknown_status: "Unknown status",
  invalid_received_time: "Invalid received timestamp",
  invalid_settlement_time: "Invalid settlement timestamp",
};
const target = 0.95;
const whole = new Intl.NumberFormat("en-GB");
const pct = new Intl.NumberFormat("en-GB", { style: "percent", maximumFractionDigits: 1, minimumFractionDigits: 1 });
const shortMonth = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" });
const fullMonth = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
const el = (id) => document.getElementById(id);
const market = el("market");
const period = el("period");

function monthName(month, format = fullMonth) {
  return month === "unassigned" ? "Unassigned" : format.format(new Date(month + "-01T00:00:00Z"));
}

function sum(rows, key) {
  return rows.reduce((total, row) => total + row[key], 0);
}

function ratio(numerator, denominator) {
  return denominator ? numerator / denominator : null;
}

function formatRate(rate) {
  return rate === null ? "—" : pct.format(rate);
}

function selectRows(marketKey, month) {
  return data.rows.filter((row) =>
    (marketKey === "all" || row.market === marketKey) &&
    (month === "all" || row.month === month));
}

function renderChart(rows) {
  const trends = period.value === "all";
  const categories = trends ? data.months : (market.value === "all" ? data.markets : [market.value]);
  el("chart-subtitle").textContent = trends ? "On-time rate by intake month" : "On-time rate by market";
  const lines = categories.map((key) => {
    const group = rows.filter((row) => row[trends ? "month" : "market"] === key);
    const rate = ratio(sum(group, "on_time"), sum(group, "settled"));
    const label = trends ? monthName(key, shortMonth) : markets[key];
    return `<div class="bar-row">
      <span>${label}</span>
      <div class="track" aria-hidden="true">
        <span class="fill ${rate !== null && rate < target ? "missed" : ""}" style="width:${(rate ?? 0) * 100}%"></span>
        <span class="threshold"></span>
      </div>
      <span class="bar-value ${rate !== null && rate < target ? "below" : ""}">${formatRate(rate)}</span>
    </div>`;
  });
  const axis = '<div class="bar-row" aria-hidden="true"><span></span><div class="axis"><span>0%</span><span>100%</span></div></div>';
  el("chart").innerHTML = lines.join("") + axis;
}

function renderReasons(rows, quarantined) {
  const reasons = Object.entries(reasonLabels)
    .map(([key, label]) => ({ label, count: sum(rows, key) }))
    .filter(({ count }) => count > 0)
    .sort((a, b) => b.count - a.count);
  el("reasons").innerHTML = reasons.length ? reasons.map(({ label, count }) => `
    <div class="reason">
      <div class="reason-line"><span>${label}</span><span class="reason-value">${whole.format(count)}</span></div>
      <div class="track" aria-hidden="true"><span class="fill" style="width:${count / quarantined * 100}%"></span></div>
    </div>`).join("") : '<p class="empty">No quarantined rows in this selection.</p>';
}

function renderMarketTable(rows) {
  const visible = market.value === "all" ? data.markets : [market.value];
  el("market-table").innerHTML = visible.map((key) => {
    const group = rows.filter((row) => row.market === key);
    const rate = ratio(sum(group, "on_time"), sum(group, "settled"));
    return `<tr><th scope="row">${markets[key]}</th>
      <td>${whole.format(sum(group, "received"))}</td>
      <td>${whole.format(sum(group, "accepted"))}</td>
      <td>${whole.format(sum(group, "quarantined"))}</td>
      <td class="${rate !== null && rate < target ? "below" : ""}">${formatRate(rate)}</td></tr>`;
  }).join("");
}

function render() {
  const rows = selectRows(market.value, period.value);
  const received = sum(rows, "received");
  const accepted = sum(rows, "accepted");
  const quarantined = sum(rows, "quarantined");
  const settled = sum(rows, "settled");
  const rate = ratio(sum(rows, "on_time"), settled);
  el("received").textContent = whole.format(received);
  el("accepted").textContent = whole.format(accepted);
  el("quarantined").textContent = whole.format(quarantined);
  el("sla").textContent = formatRate(rate);
  el("sla").classList.toggle("below", rate !== null && rate < target);
  el("accepted-share").textContent = received ? `${formatRate(accepted / received)} of source rows` : "Passed data quality checks";
  el("quarantine-share").textContent = received ? `${formatRate(quarantined / received)} of source rows` : "Excluded from settlement KPIs";
  el("sla-base").textContent = settled ? `Across ${whole.format(settled)} settled payments` : "No settled payments";
  el("filter-status").textContent = `${market.options[market.selectedIndex].text}, ${period.options[period.selectedIndex].text}. ${whole.format(received)} received, ${whole.format(quarantined)} quarantined, ${formatRate(rate)} settled within 24 hours.`;
  renderChart(rows);
  renderReasons(rows, quarantined);
  renderMarketTable(rows);
}

for (const key of data.markets) market.add(new Option(markets[key], key));
for (const month of data.months) period.add(new Option(monthName(month), month));
if (data.rows.some((row) => row.month === "unassigned")) period.add(new Option("Unassigned", "unassigned"));
market.addEventListener("change", render);
period.addEventListener("change", render);
el("reset").addEventListener("click", () => {
  market.value = "all";
  period.value = "all";
  render();
});
el("investigate").addEventListener("click", () => {
  market.value = "SG";
  period.value = "2025-11";
  render();
  market.focus({ preventScroll: true });
  el("dashboard").scrollIntoView();
});

const incident = selectRows("SG", "2025-11");
const prior = selectRows("SG", "2025-10");
const incidentRate = ratio(sum(incident, "on_time"), sum(incident, "settled"));
const priorRate = ratio(sum(prior, "on_time"), sum(prior, "settled"));
if (incidentRate !== null && priorRate !== null) {
  const duplicates = whole.format(sum(incident, "duplicate_id"));
  el("finding").textContent = `Singapore’s on-time rate fell from ${formatRate(priorRate)} in October to ${formatRate(incidentRate)} in November, below the 95% target. The November feed also had ${duplicates} duplicate IDs. Operations can review settlement delays with the local team while Data Engineering checks for feed replays.`;
} else {
  el("finding").textContent = "The full portfolio dataset includes a simulated November incident in Singapore for investigation.";
}
render();
