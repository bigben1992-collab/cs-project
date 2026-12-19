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

function formatEur(val) {
  return `${Number(val || 0).toFixed(2).replace(".", ",")} €`;
}

function renderBarChart(key, canvasId, labels, datasets, isEuro = false) {
  if (chartInstances[key]) {
    chartInstances[key].destroy();
  }
  const ctx = document.getElementById(canvasId).getContext("2d");
  chartInstances[key] = new Chart(ctx, {
    type: "bar",
    data: { labels, datasets },
    options: {
      responsive: true,
      plugins: {
        legend: { display: datasets.length > 1 },
      },
      scales: {
        y: {
          beginAtZero: true,
          ticks: {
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

async function loadBilanz() {
  const params = new URLSearchParams();
  if (artikelSelect.value) params.set("artikel_id", artikelSelect.value);
  if (lagerplatzSelect.value) params.set("lagerplatz", lagerplatzSelect.value);

  const res = await fetch(`/api/bilanz?${params.toString()}`);
  const data = await res.json();
  if (!res.ok) return;

  populateFilters(data.filter || {});

  const kpis = data.kpis || {};
  kpiLagerwert.textContent = formatEur(kpis.lagerwert_ek);
  kpiBestand.textContent = `${kpis.gesamtbestand_stk || 0} Stk.`;
  kpiEinkauf.textContent = formatEur(kpis.einkauf_summe);
  kpiVerkauf.textContent = formatEur(kpis.verkauf_summe);
  kpiRohertrag.textContent = formatEur(kpis.rohertrag);

  const artData = data.charts.artikel;
  const platzData = data.charts.platz;

  renderBarChart("bestandArtikel", "chart-bestand-artikel", artData.labels, [
    {
      label: "Bestand (Stk.)",
      data: artData.bestand,
      backgroundColor: "rgba(79, 110, 247, 0.72)",
    },
  ]);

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
    true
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
    true
  );
}

artikelSelect.addEventListener("change", loadBilanz);
lagerplatzSelect.addEventListener("change", loadBilanz);
btnReset.addEventListener("click", () => {
  artikelSelect.value = "";
  lagerplatzSelect.value = "";
  loadBilanz();
});

loadBilanz();
