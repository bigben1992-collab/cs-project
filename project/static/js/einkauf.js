//coded with help by Gemini
// Ware Einkaufen: BarcodeScannerHelper, EAN-Lookup, Platzanzeige & Einkaufsliste
const eanInput = document.getElementById("ean-input");
const nameInput = document.getElementById("name-input");
const lagerplatzInput = document.getElementById("lagerplatz-input");
const mengeInput = document.getElementById("menge-input");
const ekPreisInput = document.getElementById("ek-preis-input");
const feedbackEl = document.getElementById("einkauf-feedback");
const plaetzeBoxEl = document.getElementById("vorhandene-plaetze");
const form = document.getElementById("einkauf-form");

const einkaufListeSelect = document.getElementById("einkauf-liste-select");
const btnEinkaufListeLaden = document.getElementById("btn-einkauf-liste-laden");
const einkaufListeTbody = document.getElementById("einkauf-liste-tbody");

let lastLookedUpEan = "";
let aktiveEinkaufslistenPositionId = null;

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

function renderPlaetze(plaetze) {
  plaetzeBoxEl.innerHTML = "";

  if (!Array.isArray(plaetze) || plaetze.length === 0) {
    plaetzeBoxEl.style.display = "none";
    return;
  }

  const label = document.createElement("div");
  label.textContent = "Bereits vorhandene Lagerplätze (Klick übernimmt Platz):";
  plaetzeBoxEl.appendChild(label);

  const list = document.createElement("div");
  list.className = "plaetze-list";

  plaetze.forEach((platz) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "platz-chip";
    chip.textContent = `📍 ${platz.code} (${platz.menge} Stk.)`;
    chip.addEventListener("click", () => {
      lagerplatzInput.value = platz.code;
      lagerplatzInput.focus();
    });
    list.appendChild(chip);
  });

  plaetzeBoxEl.appendChild(list);
  plaetzeBoxEl.style.display = "block";
}

async function lookupEan(rawEan, force = false) {
  const ean = (rawEan || "").trim();
  if (!ean) {
    renderPlaetze([]);
    return;
  }
  if (!force && ean === lastLookedUpEan) return;
  lastLookedUpEan = ean;

  scanner.setStatus(`Suche nach EAN ${ean}...`);
  try {
    const res = await fetch(`/api/ean/${encodeURIComponent(ean)}`);
    const data = await res.json();

    if (!res.ok) {
      renderPlaetze([]);
      scanner.setStatus(data.error || "Kein Treffer – bitte Warennamen manuell eingeben.");
      return;
    }

    if (data.found) {
      if (data.suggested_name) {
        nameInput.value = data.suggested_name;
      }
      if (data.ek_preis !== null && data.ek_preis !== undefined) {
        ekPreisInput.value = Number(data.ek_preis).toFixed(2);
      }
      renderPlaetze(data.plaetze || []);
      scanner.setStatus(`Treffer (${data.source}): "${data.suggested_name}"`);
    } else {
      renderPlaetze([]);
      scanner.setStatus("Unbekannter EAN – bitte Warennamen manuell eingeben.");
    }
  } catch (err) {
    renderPlaetze([]);
    scanner.setStatus("Netzwerkfehler bei der EAN-Suche.");
  }
}

function renderEinkaufListe(positionen) {
  einkaufListeTbody.innerHTML = "";
  if (!Array.isArray(positionen) || positionen.length === 0) {
    einkaufListeTbody.innerHTML = '<tr><td colspan="6">Keine Einträge in dieser Einkaufsliste.</td></tr>';
    return;
  }

  positionen.forEach((pos) => {
    const tr = document.createElement("tr");
    if (pos.erledigt) {
      tr.classList.add("row-erledigt");
    }

    const tdCheck = document.createElement("td");
    const chk = document.createElement("input");
    chk.type = "checkbox";
    chk.checked = pos.erledigt;
    chk.addEventListener("change", async () => {
      await fetch(`/api/einkaufsliste/${pos.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ erledigt: chk.checked }),
      });
      await loadEinkaufListe();
    });
    tdCheck.appendChild(chk);

    const tdEan = document.createElement("td");
    tdEan.textContent = pos.ean;

    const tdName = document.createElement("td");
    tdName.style.fontWeight = "600";
    tdName.textContent = pos.artikel_name;

    const tdPlatz = document.createElement("td");
    tdPlatz.textContent = pos.lagerplatz_code || "–";

    const tdMenge = document.createElement("td");
    tdMenge.textContent = `${pos.menge} Stk.`;

    const tdAktion = document.createElement("td");
    const btnUebernehmen = document.createElement("button");
    btnUebernehmen.type = "button";
    btnUebernehmen.className = "btn btn-secondary btn-sm";
    btnUebernehmen.textContent = "📥 Übernehmen";
    btnUebernehmen.addEventListener("click", async () => {
      aktiveEinkaufslistenPositionId = pos.id;
      eanInput.value = pos.ean;
      nameInput.value = pos.artikel_name;
      if (pos.lagerplatz_code) {
        lagerplatzInput.value = pos.lagerplatz_code;
      }
      mengeInput.value = pos.menge;
      await lookupEan(pos.ean, true);
      ekPreisInput.focus();
    });
    tdAktion.appendChild(btnUebernehmen);

    tr.appendChild(tdCheck);
    tr.appendChild(tdEan);
    tr.appendChild(tdName);
    tr.appendChild(tdPlatz);
    tr.appendChild(tdMenge);
    tr.appendChild(tdAktion);
    einkaufListeTbody.appendChild(tr);
  });
}

async function loadEinkaufListe() {
  const gewaehlteListe = einkaufListeSelect.value || "Standard-Einkaufsliste";
  const res = await fetch(`/api/einkaufsliste?liste=${encodeURIComponent(gewaehlteListe)}`);
  const data = await res.json();
  if (!res.ok) return;

  einkaufListeSelect.innerHTML = "";
  (data.listen || []).forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    if (name === data.liste) opt.selected = true;
    einkaufListeSelect.appendChild(opt);
  });

  renderEinkaufListe(data.positionen || []);
}

async function markiereAktivePositionErledigt() {
  if (!aktiveEinkaufslistenPositionId) return;
  await fetch(`/api/einkaufsliste/${aktiveEinkaufslistenPositionId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ erledigt: true }),
  });
  aktiveEinkaufslistenPositionId = null;
  await loadEinkaufListe();
}

eanInput.addEventListener("change", () => lookupEan(eanInput.value));
eanInput.addEventListener("blur", () => lookupEan(eanInput.value));
btnEinkaufListeLaden.addEventListener("click", loadEinkaufListe);
einkaufListeSelect.addEventListener("change", loadEinkaufListe);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const gebuchteEan = eanInput.value.trim();

  const payload = {
    ean: gebuchteEan,
    name: nameInput.value.trim(),
    lagerplatz: lagerplatzInput.value.trim().toUpperCase(),
    menge: parseInt(mengeInput.value, 10),
    ek_preis: parseFloat(ekPreisInput.value),
  };

  try {
    const res = await fetch("/api/einkauf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      showFeedback(data.error || "Fehler beim Buchen des Einkaufs.", true);
      return;
    }

    showFeedback(
      `Gebucht: ${data.menge}x "${data.name}" auf Lagerplatz ${data.lagerplatz} (Neuer Platzbestand: ${data.neuer_bestand}).`
    );

    await lookupEan(gebuchteEan, true);
    await markiereAktivePositionErledigt();
    mengeInput.value = "1";
  } catch (err) {
    showFeedback("Serverfehler beim Speichern des Einkaufs.", true);
  }
});

loadEinkaufListe();
