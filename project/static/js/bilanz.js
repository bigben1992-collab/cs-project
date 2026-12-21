//coded with help by Gemini
// Bilanz: Kennzahlen & Chart.js-Diagramme für Artikel, Lagerplatz, Bestände, EK & VK
const artikelSelect = document.getElementById("bilanz-artikel");
const lagerplatzSelect = document.getElementById("bilanz-lagerplatz");
const btnReset = document.getElementById("btn-bilanz-reset");

const kpiLagerwert = document.getElementById("kpi-lagerwert");
const kpiBestand = document.getElementById("kpi-bestand");
const kpiEinkauf = document.getElementById("kpi-einkauf");
const kpiVerkauf = document.getElementById("kpi-verkauf");
const kpiRohertrag = document.getElementById("kpi-rohertrag");

const chartInstances = {
  bestandArtikel: null,
  bestandPlatz: null,
  ekvkArtikel: null,
  ekvkPlatz: null,
};

function isMobileViewport() {
  return window.innerWidth < 640;
}

function formatEur(val) {
  return `${Number(val || 0).toFixed(2).replace(".", ",")} €`;
}

function shortenLabel(label, maxLen = 22) {
  const text = String(label || "");
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen - 1).trim()}…`;
}

function setChartHeight(canvasId, labelCount, horizontal) {
  const canvas = document.getElementById(canvasId);
  const wrap = canvas?.parentElement;
  if (!wrap) return;

  if (horizontal) {
    const rows = Math.max(labelCount || 1, 2);
    wrap.style.height = `${Math.min(Math.max(rows * 58 + 70, 220), 520)}px`;
  } else {
    wrap.style.height = isMobileViewport() ? "250px" : "300px";
  }
}

function renderBarChart(key, canvasId, labels, datasets, options = {}) {
  const { isEuro = false, forceHorizontalOnMobile = false } = options;

  if (chartInstances[key]) {
    chartInstances[key].destroy();
  }

  const mobile = isMobileViewport();
  const horizontal = mobile && forceHorizontalOnMobile;
  setChartHeight(canvasId, labels.length, horizontal);

  const ctx = document.getElementById(canvasId).getContext("2d");
  const valueAxis = horizontal ? "x" : "y";
  const categoryAxis = horizontal ? "y" : "x";

  chartInstances[key] = new Chart(ctx, {
    type: "bar",
    data: { labels, datasets },
    options: {
      indexAxis: horizontal ? "y" : "x",
      responsive: true,
      maintainAspectRatio: false,
      layout: {
        padding: {
          top: 4,
          right: horizontal ? 12 : 6,
          left: 0,
          bottom: 0,
        },
      },
      plugins: {
        legend: {
          display: datasets.length > 1,
          position: "top",
          labels: {
            boxWidth: mobile ? 14 : 28,
            font: { size: mobile ? 11 : 12 },
          },
        },
        tooltip: {
          callbacks: {
            title: (items) => {
              const idx = items[0]?.dataIndex ?? 0;
              return labels[idx] || "";
            },
            label: (context) => {
              const raw = horizontal ? context.parsed.x : context.parsed.y;
              const formatted = isEuro ? formatEur(raw) : `${raw} Stk.`;
              return `${context.dataset.label}: ${formatted}`;
            },
          },
        },
      },
      scales: {
        [categoryAxis]: {
          ticks: {
            autoSkip: !horizontal,
            maxRotation: horizontal ? 0 : mobile ? 35 : 25,
            minRotation: 0,
            font: { size: mobile ? 11 : 12 },
            callback: function (value) {
              const rawLabel = this.getLabelForValue(value);
              return shortenLabel(rawLabel, horizontal ? 20 : mobile ? 14 : 24);
            },
          },
        },
        [valueAxis]: {
          beginAtZero: true,
          ticks: {
            maxTicksLimit: mobile ? 5 : 7,
            font: { size: mobile ? 11 : 12 },
            callback: (value) => (isEuro ? `${value} €` : value),
          },
        },
      },
    },
  });
}

function populateFilters(filterData) {
  const prevArtikel = artikelSelect.value;
  const prevPlatz = lagerplatzSelect.value;

  artikelSelect.innerHTML = '<option value="">-- Alle Artikel --</option>';
  (filterData.artikel || []).forEach((art) => {
    const opt = document.createElement("option");
    opt.value = art.id;
    opt.textContent = `${art.name} (${art.ean})`;
    if (String(art.id) === String(prevArtikel)) opt.selected = true;
    artikelSelect.appendChild(opt);
  });

  lagerplatzSelect.innerHTML = '<option value="">-- Alle Lagerplätze --</option>';
  (filterData.lagerplaetze || []).forEach((code) => {
    const opt = document.createElement("option");
    opt.value = code;
    opt.textContent = `📍 ${code}`;
    if (code === prevPlatz) opt.selected = true;
    lagerplatzSelect.appendChild(opt);
  });
}

let lastBilanzData = null;

function renderAllCharts(data) {
  const artData = data.charts.artikel;
  const platzData = data.charts.platz;

  renderBarChart("bestandArtikel", "chart-bestand-artikel", artData.labels, [
    {
      label: "Bestand (Stk.)",
      data: artData.bestand,
      backgroundColor: "rgba(79, 110, 247, 0.72)",
    },
  ], { forceHorizontalOnMobile: true });

  renderBarChart("bestandPlatz", "chart-bestand-platz", platzData.labels, [
    {
      label: "Bestand (Stk.)",
      data: platzData.bestand,
      backgroundColor: "rgba(139, 92, 246, 0.72)",
    },
  ]);

  renderBarChart(
    "ekvkArtikel",
    "chart-ekvk-artikel",
    artData.labels,
    [
      {
        label: "Einkäufe (€)",
        data: artData.einkauf_eur,
        backgroundColor: "rgba(16, 185, 129, 0.75)",
      },
      {
        label: "Verkäufe (€)",
        data: artData.verkauf_eur,
        backgroundColor: "rgba(2, 132, 199, 0.75)",
      },
    ],
    { isEuro: true, forceHorizontalOnMobile: true }
  );

  renderBarChart(
    "ekvkPlatz",
    "chart-ekvk-platz",
    platzData.labels,
    [
      {
        label: "Einkäufe (€)",
        data: platzData.einkauf_eur,
        backgroundColor: "rgba(16, 185, 129, 0.75)",
      },
      {
        label: "Verkäufe (€)",
        data: platzData.verkauf_eur,
        backgroundColor: "rgba(236, 72, 153, 0.75)",
      },
    ],
    { isEuro: true }
  );
}

async function loadBilanz() {
  const params = new URLSearchParams();
  if (artikelSelect.value) params.set("artikel_id", artikelSelect.value);
  if (lagerplatzSelect.value) params.set("lagerplatz", lagerplatzSelect.value);

  const res = await fetch(`/api/bilanz?${params.toString()}`);
  const data = await res.json();
  if (!res.ok) return;

  lastBilanzData = data;
  populateFilters(data.filter || {});

  const kpis = data.kpis || {};
  kpiLagerwert.textContent = formatEur(kpis.lagerwert_ek);
  kpiBestand.textContent = `${kpis.gesamtbestand_stk || 0} Stk.`;
  kpiEinkauf.textContent = formatEur(kpis.einkauf_summe);
  kpiVerkauf.textContent = formatEur(kpis.verkauf_summe);
  kpiRohertrag.textContent = formatEur(kpis.rohertrag);

  renderAllCharts(data);
}

let resizeTimer = null;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (lastBilanzData) renderAllCharts(lastBilanzData);
  }, 150);
});

artikelSelect.addEventListener("change", loadBilanz);
lagerplatzSelect.addEventListener("change", loadBilanz);
btnReset.addEventListener("click", () => {
  artikelSelect.value = "";
  lagerplatzSelect.value = "";
  loadBilanz();
});

loadBilanz();