//coded with help by Gemini
// Ware Verkaufen: BarcodeScannerHelper, Platzwahl bei mehreren Lagerorten & Bestandsprüfun
const eanInput = document.getElementById("ean-input");
const nameInput = document.getElementById("name-input");
const lagerplatzInput = document.getElementById("lagerplatz-input");
const mengeInput = document.getElementById("menge-input");
const vkPreisInput = document.getElementById("vk-preis-input");
const feedbackEl = document.getElementById("verkauf-feedback");
const plaetzeBoxEl = document.getElementById("vorhandene-plaetze");
const form = document.getElementById("verkauf-form");

let lastLookedUpEan = "";

const scanner = new BarcodeScannerHelper({
  elementId: "qr-reader",
  startBtnId: "btn-start-camera",
  stopBtnId: "btn-stop-camera",
  fileInputId: "file-scan-input",
  statusId: "lookup-status",
  onDecoded: async (code) => {
    eanInput.value = code;
    await lookupEan(code, true);
  },
});

function showFeedback(message, isError = false) {
  feedbackEl.textContent = message;
  feedbackEl.className = "alert-box " + (isError ? "alert-error" : "alert-success");
}

function renderVerkaufsPlaetze(plaetze) {
  plaetzeBoxEl.innerHTML = "";

  if (!Array.isArray(plaetze) || plaetze.length === 0) {
    plaetzeBoxEl.style.display = "none";
    return;
  }

  const label = document.createElement("div");
  label.textContent = "Verfügbare Lagerplätze (Klick wählt Entnahmeplatz):";
  plaetzeBoxEl.appendChild(label);

  const list = document.createElement("div");
  list.className = "plaetze-list";

  const ersterMitBestand = plaetze.find((p) => p.menge > 0);
  if (!lagerplatzInput.value.trim() && ersterMitBestand) {
    lagerplatzInput.value = ersterMitBestand.code;
  }

  plaetze.forEach((platz) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "platz-chip";
    chip.textContent = `📍 ${platz.code} (${platz.menge} Stk.)`;
    chip.disabled = platz.menge <= 0;
    if (platz.menge <= 0) {
      chip.style.opacity = "0.5";
      chip.style.cursor = "not-allowed";
    }
    chip.addEventListener("click", () => {
      lagerplatzInput.value = platz.code;
      mengeInput.focus();
    });
    list.appendChild(chip);
  });

  plaetzeBoxEl.appendChild(list);
  plaetzeBoxEl.style.display = "block";
}

async function lookupEan(rawEan, force = false) {
  const ean = (rawEan || "").trim();
  if (!ean) {
    nameInput.value = "";
    renderVerkaufsPlaetze([]);
    return;
  }
  if (!force && ean === lastLookedUpEan) return;
  lastLookedUpEan = ean;

  scanner.setStatus(`Suche Artikel ${ean}...`);
  try {
    const res = await fetch(`/api/ean/${encodeURIComponent(ean)}`);
    const data = await res.json();

    if (!res.ok || !data.found || data.source !== "Lokaler Artikelstamm") {
      nameInput.value = "";
      renderVerkaufsPlaetze([]);
      scanner.setStatus("Artikel nicht im lokalen Bestand gefunden.");
      return;
    }

    nameInput.value = data.suggested_name || "";
    if (data.vk_preis !== null && data.vk_preis !== undefined && Number(data.vk_preis) > 0) {
      vkPreisInput.value = Number(data.vk_preis).toFixed(2);
    }
    renderVerkaufsPlaetze(data.plaetze || []);
    scanner.setStatus(`Artikel gefunden: "${data.suggested_name}"`);
  } catch (err) {
    scanner.setStatus("Fehler beim Laden des Artikels.");
  }
}

eanInput.addEventListener("change", () => lookupEan(eanInput.value));
eanInput.addEventListener("blur", () => lookupEan(eanInput.value));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const verkaufteEan = eanInput.value.trim();

  const payload = {
    ean: verkaufteEan,
    lagerplatz: lagerplatzInput.value.trim().toUpperCase(),
    menge: parseInt(mengeInput.value, 10),
    vk_preis: parseFloat(vkPreisInput.value),
  };

  try {
    const res = await fetch("/api/verkauf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      showFeedback(data.error || "Verkauf konnte nicht gebucht werden.", true);
      return;
    }

    showFeedback(
      `Verkauft: ${data.menge}x "${data.name}" von Lagerplatz ${data.lagerplatz} (Verbleibend: ${data.neuer_bestand} Stk.).`
    );

    await lookupEan(verkaufteEan, true);
    mengeInput.value = "1";
  } catch (err) {
    showFeedback("Serverfehler beim Buchen des Verkaufs.", true);
  }
});
