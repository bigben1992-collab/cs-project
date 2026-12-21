// coded with help by Gemini
// Bestandsabfrage & Anpassung: Scanner, Filter, Anpassung, Umlagerung & Einkaufsliste
const radioAlle = document.getElementById("radio-alle");
const radioNull = document.getElementById("radio-null");
const sucheInput = document.getElementById("filter-suche");
const lagerplatzSelect = document.getElementById("filter-lagerplatz");
const btnAktualisieren = document.getElementById("btn-aktualisieren");
const tbodyEl = document.getElementById("bestand-tbody");
const feedbackEl = document.getElementById("bestand-feedback");

// Anpassung
const anpassenPanel = document.getElementById("anpassen-panel");
const anpassenForm = document.getElementById("anpassen-form");
const editArtikelId = document.getElementById("edit-artikel-id");
const editLagerplatzId = document.getElementById("edit-lagerplatz-id");
const editPlatzLabel = document.getElementById("edit-platz-label");
const editName = document.getElementById("edit-name");
const editMenge = document.getElementById("edit-menge");
const editEk = document.getElementById("edit-ek");
const editVk = document.getElementById("edit-vk");
const btnCancelAnpassen = document.getElementById("btn-cancel-anpassen");

// Umlagerung
const umlagerungPanel = document.getElementById("umlagerung-panel");
const umlagerungForm = document.getElementById("umlagerung-form");
const umlagerungInfo = document.getElementById("umlagerung-info");
const umArtikelId = document.getElementById("um-artikel-id");
const umQuellPlatzId = document.getElementById("um-quell-platz-id");
const umZielPlatz = document.getElementById("um-ziel-platz");
const umMenge = document.getElementById("um-menge");
const btnCancelUmlagerung = document.getElementById("btn-cancel-umlagerung");

// Einkaufsliste
// Einkaufsliste
const listeSelect = document.getElementById("liste-select");
const neueListeInput = document.getElementById("neue-liste-input");
const btnListeErstellen = document.getElementById("btn-liste-erstellen");
const einkaufslisteTbody = document.getElementById("einkaufsliste-tbody");
const btnListeLoeschen = document.getElementById("btn-liste-loeschen");

let aktiveListe = "Standard-Einkaufsliste";

const scanner = new BarcodeScannerHelper({
  elementId: "qr-reader",
  startBtnId: "btn-start-camera",
  stopBtnId: "btn-stop-camera",
  fileInputId: "file-scan-input",
  statusId: "scan-status",
  onDecoded: async (code) => {
    sucheInput.value = code;
    scanner.setStatus(`Gefilterter Barcode: ${code}`);
    await loadBestand();
  },
});

function showFeedback(message, isError = false) {
  feedbackEl.textContent = message;
  feedbackEl.className = "alert-box " + (isError ? "alert-error" : "alert-success");
}

function populateLagerplaetze(plaetze) {
  const aktuellerWert = lagerplatzSelect.value;
  lagerplatzSelect.innerHTML = '<option value="">-- Alle Lagerorte --</option>';
  plaetze.forEach((code) => {
    const opt = document.createElement("option");
    opt.value = code;
    opt.textContent = `📍 ${code}`;
    if (code === aktuellerWert) opt.selected = true;
    lagerplatzSelect.appendChild(opt);
  });
}

function openAnpassen(item) {
  umlagerungPanel.style.display = "none";
  anpassenPanel.style.display = "block";

  editArtikelId.value = item.artikel_id;
  editLagerplatzId.value = item.lagerplatz_id;
  editPlatzLabel.textContent = item.lagerplatz;
  editName.value = item.name;
  editMenge.value = item.menge;
  editEk.value = Number(item.ek_preis).toFixed(2);
  editVk.value = Number(item.vk_preis).toFixed(2);
  editName.focus();
}

function openUmlagerung(item) {
  anpassenPanel.style.display = "none";
  umlagerungPanel.style.display = "block";

  umArtikelId.value = item.artikel_id;
  umQuellPlatzId.value = item.lagerplatz_id;
  umlagerungInfo.textContent =
    `Artikel: "${item.name}" | Aktueller Platz: ${item.lagerplatz} (Verfügbar: ${item.menge} Stk.)`;
  umZielPlatz.value = "";
  umMenge.max = item.menge;
  umMenge.value = item.menge > 0 ? "1" : "0";
  umZielPlatz.focus();
}

async function addToEinkaufsliste(item) {
  const res = await fetch("/api/einkaufsliste/hinzufuegen", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      liste: aktiveListe,
      ean: item.ean,
      artikel_name: item.name,
      lagerplatz_code: item.lagerplatz,
      menge: 1,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showFeedback(data.error || "Konnte nicht auf die Einkaufsliste gesetzt werden.", true);
    return;
  }
  showFeedback(`"${item.name}" auf Einkaufsliste "${aktiveListe}" gesetzt.`);
  await loadEinkaufsliste();
}

function renderBestandTable(items) {
  tbodyEl.innerHTML = "";
  if (!Array.isArray(items) || items.length === 0) {
    tbodyEl.innerHTML = '<tr><td colspan="7">Keine passenden Einträge gefunden.</td></tr>';
    return;
  }

  items.forEach((item) => {
    const tr = document.createElement("tr");

    const tdEan = document.createElement("td");
    tdEan.textContent = item.ean;

    const tdName = document.createElement("td");
    tdName.style.fontWeight = "600";
    tdName.textContent = item.name;

    const tdPlatz = document.createElement("td");
    const platzSpan = document.createElement("span");
    platzSpan.className = "badge-platz";
    platzSpan.textContent = `📍 ${item.lagerplatz}`;
    tdPlatz.appendChild(platzSpan);

    const tdMenge = document.createElement("td");
    const mengeSpan = document.createElement("span");
    mengeSpan.className = item.menge === 0 ? "badge-zero" : "badge-ok";
    mengeSpan.textContent = `${item.menge} Stk.`;
    tdMenge.appendChild(mengeSpan);

    const tdEk = document.createElement("td");
    tdEk.textContent = `${Number(item.ek_preis).toFixed(2)} €`;

    const tdVk = document.createElement("td");
    tdVk.textContent = `${Number(item.vk_preis).toFixed(2)} €`;

    const tdAktionen = document.createElement("td");
    tdAktionen.style.display = "flex";
    tdAktionen.style.gap = "6px";
    tdAktionen.style.flexWrap = "wrap";

    const btnEdit = document.createElement("button");
    btnEdit.type = "button";
    btnEdit.className = "btn btn-secondary btn-sm";
    btnEdit.textContent = "✏️ Anpassen";
    btnEdit.addEventListener("click", () => openAnpassen(item));

    const btnMove = document.createElement("button");
    btnMove.type = "button";
    btnMove.className = "btn btn-secondary btn-sm";
    btnMove.textContent = "🔄 Umlagern";
    btnMove.disabled = item.menge <= 0;
    btnMove.addEventListener("click", () => openUmlagerung(item));

    const btnListe = document.createElement("button");
    btnListe.type = "button";
    btnListe.className = "btn btn-secondary btn-sm";
    btnListe.textContent = "🛒 + Liste";
    btnListe.addEventListener("click", () => addToEinkaufsliste(item));

    tdAktionen.appendChild(btnEdit);
    tdAktionen.appendChild(btnMove);
    tdAktionen.appendChild(btnListe);

    tr.appendChild(tdEan);
    tr.appendChild(tdName);
    tr.appendChild(tdPlatz);
    tr.appendChild(tdMenge);
    tr.appendChild(tdEk);
    tr.appendChild(tdVk);
    tr.appendChild(tdAktionen);
    tbodyEl.appendChild(tr);
  });
}

async function loadBestand() {
  const params = new URLSearchParams();
  if (sucheInput.value.trim()) params.set("suche", sucheInput.value.trim());
  if (lagerplatzSelect.value) params.set("lagerplatz", lagerplatzSelect.value);
  if (radioNull.checked) params.set("bestand_null", "1");

  try {
    const res = await fetch(`/api/bestand?${params.toString()}`);
    const data = await res.json();
    if (!res.ok) {
      tbodyEl.innerHTML = '<tr><td colspan="7">Fehler beim Laden der Bestände.</td></tr>';
      return;
    }

    populateLagerplaetze(data.lagerplaetze || []);
    renderBestandTable(data.items || []);
  } catch (err) {
    tbodyEl.innerHTML = '<tr><td colspan="7">Netzwerkfehler beim Laden.</td></tr>';
  }
}

function renderEinkaufsliste(positionen) {
  einkaufslisteTbody.innerHTML = "";
  if (!Array.isArray(positionen) || positionen.length === 0) {
    einkaufslisteTbody.innerHTML = '<tr><td colspan="6">Keine Artikel auf dieser Einkaufsliste.</td></tr>';
    return;
  }

  positionen.forEach((pos) => {
    const tr = document.createElement("tr");
    if (pos.erledigt) tr.classList.add("row-erledigt");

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
      await loadEinkaufsliste();
    });
    tdCheck.appendChild(chk);

    const tdEan = document.createElement("td");
    tdEan.textContent = pos.ean;

    const tdName = document.createElement("td");
    tdName.style.fontWeight = "600";
    tdName.textContent = pos.artikel_name;

    const tdPlatz = document.createElement("td");
    const platzInput = document.createElement("input");
    platzInput.type = "text";
    platzInput.className = "inline-input-sm";
    platzInput.value = pos.lagerplatz_code;
    tdPlatz.appendChild(platzInput);

    const tdMenge = document.createElement("td");
    const mengeInput = document.createElement("input");
    mengeInput.type = "number";
    mengeInput.min = "1";
    mengeInput.className = "inline-input-sm";
    mengeInput.value = pos.menge;
    tdMenge.appendChild(mengeInput);

    const tdAktion = document.createElement("td");
    tdAktion.style.display = "flex";
    tdAktion.style.gap = "6px";

    const btnSave = document.createElement("button");
    btnSave.type = "button";
    btnSave.className = "btn btn-secondary btn-sm";
    btnSave.textContent = "💾";
    btnSave.title = "Änderungen speichern";
    btnSave.addEventListener("click", async () => {
      const res = await fetch(`/api/einkaufsliste/${pos.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lagerplatz_code: platzInput.value.trim().toUpperCase(),
          menge: parseInt(mengeInput.value, 10),
        }),
      });
      if (res.ok) {
        showFeedback(`Position "${pos.artikel_name}" aktualisiert.`);
        await loadEinkaufsliste();
      }
    });

    const btnDel = document.createElement("button");
    btnDel.type = "button";
    btnDel.className = "btn btn-secondary btn-sm";
    btnDel.textContent = "🗑";
    btnDel.title = "Entfernen";
    btnDel.addEventListener("click", async () => {
      await fetch(`/api/einkaufsliste/${pos.id}`, { method: "DELETE" });
      await loadEinkaufsliste();
    });

    tdAktion.appendChild(btnSave);
    tdAktion.appendChild(btnDel);

    tr.appendChild(tdCheck);
    tr.appendChild(tdEan);
    tr.appendChild(tdName);
    tr.appendChild(tdPlatz);
    tr.appendChild(tdMenge);
    tr.appendChild(tdAktion);
    einkaufslisteTbody.appendChild(tr);
  });
}

async function loadEinkaufsliste() {
  const res = await fetch(`/api/einkaufsliste?liste=${encodeURIComponent(aktiveListe)}`);
  const data = await res.json();
  if (!res.ok) return;

  listeSelect.innerHTML = "";
  (data.listen || []).forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    if (name === aktiveListe) opt.selected = true;
    listeSelect.appendChild(opt);
  });

  renderEinkaufsliste(data.positionen || []);
  if (btnListeLoeschen) {
    btnListeLoeschen.disabled = aktiveListe === "Standard-Einkaufsliste";
  }
}

anpassenForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    artikel_id: parseInt(editArtikelId.value, 10),
    lagerplatz_id: parseInt(editLagerplatzId.value, 10),
    name: editName.value.trim(),
    menge: parseInt(editMenge.value, 10),
    ek_preis: parseFloat(editEk.value),
    vk_preis: parseFloat(editVk.value),
  };

  const res = await fetch("/api/artikel/anpassen", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    showFeedback(data.error || "Fehler beim Speichern.", true);
    return;
  }
  showFeedback(data.message || "Änderungen gespeichert.");
  anpassenPanel.style.display = "none";
  await loadBestand();
});

btnCancelAnpassen.addEventListener("click", () => {
  anpassenPanel.style.display = "none";
});

umlagerungForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    artikel_id: parseInt(umArtikelId.value, 10),
    quell_lagerplatz_id: parseInt(umQuellPlatzId.value, 10),
    ziel_lagerplatz: umZielPlatz.value.trim().toUpperCase(),
    menge: parseInt(umMenge.value, 10),
  };

  const res = await fetch("/api/umlagerung", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    showFeedback(data.error || "Umlagerung fehlgeschlagen.", true);
    return;
  }
  showFeedback(data.message || "Umlagerung gebucht.");
  umlagerungPanel.style.display = "none";
  await loadBestand();
});

btnCancelUmlagerung.addEventListener("click", () => {
  umlagerungPanel.style.display = "none";
});

if (btnListeErstellen) {
  btnListeErstellen.addEventListener("click", async () => {
    const neuerName = neueListeInput.value.trim();
    if (!neuerName) {
      showFeedback("Bitte einen Namen für die neue Einkaufsliste eingeben.", true);
      neueListeInput.focus();
      return;
    }

    try {
      const res = await fetch("/api/einkaufslisten/erstellen", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: neuerName }),
      });
      const data = await res.json();

      if (!res.ok) {
        showFeedback(data.error || "Liste konnte nicht erstellt werden.", true);
        return;
      }

      aktiveListe = data.name || neuerName;
      neueListeInput.value = "";
      showFeedback(`Einkaufsliste "${aktiveListe}" erstellt und ausgewählt.`);
      await loadEinkaufsliste();
    } catch (err) {
      showFeedback("Netzwerkfehler beim Erstellen der Einkaufsliste.", true);
    }
  });
}

if (btnListeLoeschen) {
  btnListeLoeschen.addEventListener("click", async () => {
    const zielListe = listeSelect.value || aktiveListe;
    if (!zielListe || zielListe === "Standard-Einkaufsliste") {
      showFeedback("Die Standard-Einkaufsliste kann nicht gelöscht werden.", true);
      return;
    }

    const bestaetigt = window.confirm(
      `Einkaufsliste "${zielListe}" inklusive aller darin enthaltenen Positionen wirklich löschen?`
    );
    if (!bestaetigt) return;

    try {
      const res = await fetch("/api/einkaufslisten", {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: zielListe }),
      });
      const data = await res.json();

      if (!res.ok) {
        showFeedback(data.error || "Liste konnte nicht gelöscht werden.", true);
        return;
      }

      aktiveListe = "Standard-Einkaufsliste";
      showFeedback(`Einkaufsliste "${zielListe}" wurde gelöscht.`);
      await loadEinkaufsliste();
    } catch (err) {
      showFeedback("Netzwerkfehler beim Löschen der Einkaufsliste.", true);
    }
  });
}

listeSelect.addEventListener("change", async () => {
  aktiveListe = listeSelect.value;
  await loadEinkaufsliste();
});

radioAlle.addEventListener("change", loadBestand);
radioNull.addEventListener("change", loadBestand);
lagerplatzSelect.addEventListener("change", loadBestand);
btnAktualisieren.addEventListener("click", loadBestand);
sucheInput.addEventListener("input", () => {
  clearTimeout(window._bestandTimer);
  window._bestandTimer = setTimeout(loadBestand, 200);
});

loadBestand();
loadEinkaufsliste();
