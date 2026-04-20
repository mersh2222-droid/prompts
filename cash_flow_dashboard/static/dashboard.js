const fmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const num = new Intl.NumberFormat("en-US");

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url} -> ${res.status}`);
  return res.json();
}

function renderKpis(summary) {
  const el = document.getElementById("kpis");
  const varianceClass = Math.abs(summary.total_variance) < 5 ? "ok"
                      : Math.abs(summary.total_variance) < 25 ? "warn" : "bad";
  const flaggedClass = summary.flagged_shifts === 0 ? "ok"
                      : summary.flagged_shifts < 3 ? "warn" : "bad";
  el.innerHTML = `
    <div class="kpi"><div class="label">Shifts</div><div class="value">${num.format(summary.shift_count)}</div></div>
    <div class="kpi"><div class="label">Cash sales</div><div class="value">${fmt.format(summary.total_cash_sales)}</div></div>
    <div class="kpi"><div class="label">Card sales</div><div class="value">${fmt.format(summary.total_card_sales)}</div></div>
    <div class="kpi ${varianceClass}"><div class="label">Total variance</div><div class="value">${fmt.format(summary.total_variance)}</div></div>
    <div class="kpi ${flaggedClass}"><div class="label">Flagged (&gt; ${fmt.format(summary.tolerance)})</div><div class="value">${num.format(summary.flagged_shifts)}</div></div>
  `;
}

let dailyChart, mixChart;

function renderDaily(rows) {
  const labels = rows.map(r => r.business_date);
  const cash = rows.map(r => r.cash_sales);
  const card = rows.map(r => r.card_sales);
  const variance = rows.map(r => r.variance);

  if (dailyChart) dailyChart.destroy();
  dailyChart = new Chart(document.getElementById("dailyChart"), {
    data: {
      labels,
      datasets: [
        { type: "bar",  label: "Cash sales", data: cash, backgroundColor: "#3182ce", yAxisID: "y" },
        { type: "bar",  label: "Card sales", data: card, backgroundColor: "#63b3ed", yAxisID: "y" },
        { type: "line", label: "Variance",   data: variance, borderColor: "#c0392b",
          backgroundColor: "#c0392b", yAxisID: "y1", tension: 0.25 },
      ],
    },
    options: {
      responsive: true,
      scales: {
        y:  { position: "left",  ticks: { callback: v => fmt.format(v) } },
        y1: { position: "right", grid: { drawOnChartArea: false },
              ticks: { callback: v => fmt.format(v) } },
      },
    },
  });

  const totalCash = cash.reduce((a, b) => a + b, 0);
  const totalCard = card.reduce((a, b) => a + b, 0);
  if (mixChart) mixChart.destroy();
  mixChart = new Chart(document.getElementById("mixChart"), {
    type: "doughnut",
    data: {
      labels: ["Cash", "Card"],
      datasets: [{ data: [totalCash, totalCard], backgroundColor: ["#3182ce", "#63b3ed"] }],
    },
    options: { plugins: { legend: { position: "bottom" } } },
  });
}

function renderCashiers(rows) {
  const tbody = document.querySelector("#cashierTable tbody");
  tbody.innerHTML = rows.map(r => `
    <tr>
      <td>${r.cashier_name}</td>
      <td>${num.format(r.shifts)}</td>
      <td>${fmt.format(r.cash_sales)}</td>
      <td>${num.format(r.voids)}</td>
      <td>${fmt.format(r.refunds)}</td>
      <td class="${r.total_variance < 0 ? 'negative' : 'positive'}">${fmt.format(r.total_variance)}</td>
      <td class="${r.avg_variance < 0 ? 'negative' : 'positive'}">${fmt.format(r.avg_variance)}</td>
    </tr>
  `).join("");
}

function renderShifts(rows) {
  const tbody = document.querySelector("#shiftTable tbody");
  tbody.innerHTML = rows.map(r => `
    <tr class="${r.flagged ? 'flagged' : ''}">
      <td>${r.business_date}</td>
      <td>${r.store_name}</td>
      <td>${r.register_label}</td>
      <td>${r.cashier_name}</td>
      <td>${fmt.format(r.opening_float)}</td>
      <td>${fmt.format(r.cash_sales)}</td>
      <td>${fmt.format(r.cash_refunds)}</td>
      <td>${fmt.format(r.drops)}</td>
      <td>${fmt.format(r.pickups)}</td>
      <td>${fmt.format(r.expected_close)}</td>
      <td>${r.counted_close == null ? '—' : fmt.format(r.counted_close)}</td>
      <td class="variance ${r.variance < 0 ? 'negative' : 'positive'}">${fmt.format(r.variance)}</td>
    </tr>
  `).join("");
}

async function refreshShifts() {
  const date = document.getElementById("dateFilter").value;
  const url = date ? `/api/shifts?date=${date}` : "/api/shifts";
  renderShifts(await getJSON(url));
}

async function refreshAll() {
  const [summary, daily, cashiers] = await Promise.all([
    getJSON("/api/summary"),
    getJSON("/api/daily"),
    getJSON("/api/cashiers"),
  ]);
  renderKpis(summary);
  renderDaily(daily);
  renderCashiers(cashiers);
  await refreshShifts();
  document.getElementById("updated").textContent =
    `Updated ${new Date().toLocaleTimeString()}`;
}

document.getElementById("dateFilter").addEventListener("change", refreshShifts);
document.getElementById("clearFilter").addEventListener("click", () => {
  document.getElementById("dateFilter").value = "";
  refreshShifts();
});

refreshAll();
setInterval(refreshAll, 60_000);
