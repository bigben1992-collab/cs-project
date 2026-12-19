//coded with help by Gemini
// Wiederverwendbarer Scanner-Helper für html5-qrcode (Kamera & Bilddatei)
class BarcodeScannerHelper {
  constructor({
    elementId,
    startBtnId,
    stopBtnId,
    fileInputId,
    statusId,
    onDecoded,
  }) {
    this.elementId = elementId;
    this.startBtn = document.getElementById(startBtnId);
    this.stopBtn = document.getElementById(stopBtnId);
    this.fileInput = document.getElementById(fileInputId);
    this.statusEl = document.getElementById(statusId);
    this.onDecoded = onDecoded;

    this.scanner = null;
    this.isRunning = false;

    this._bindEvents();
  }

  setStatus(text) {
    if (this.statusEl) {
      this.statusEl.textContent = text;
    }
  }

  _bindEvents() {
    if (this.startBtn) {
      this.startBtn.addEventListener("click", () => this.startCamera());
    }
    if (this.stopBtn) {
      this.stopBtn.addEventListener("click", () => this.stopCamera());
    }
    if (this.fileInput) {
      this.fileInput.addEventListener("change", (event) => this._handleFile(event));
    }
  }

  async startCamera() {
    if (this.isRunning || typeof Html5Qrcode === "undefined") return;

    this.scanner = new Html5Qrcode(this.elementId);
    try {
      await this.scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 250, height: 140 } },
        async (decodedText) => {
          const code = (decodedText || "").trim();
          await this.stopCamera();
          if (code && this.onDecoded) {
            await this.onDecoded(code, "camera");
          }
        },
        () => {}
      );
      this.isRunning = true;
      if (this.startBtn) this.startBtn.style.display = "none";
      if (this.stopBtn) this.stopBtn.style.display = "inline-flex";
      this.setStatus("Kamera aktiv – halte einen Barcode vor die Linse.");
    } catch (err) {
      this.setStatus("Kamera konnte nicht gestartet werden (Berechtigung oder HTTPS/Localhost prüfen).");
    }
  }

  async stopCamera() {
    if (this.scanner && this.isRunning) {
      try {
        await this.scanner.stop();
        await this.scanner.clear();
      } catch (err) {
        // Aufräumfehler beim Stoppen ignorieren
      }
    }
    this.isRunning = false;
    if (this.startBtn) this.startBtn.style.display = "inline-flex";
    if (this.stopBtn) this.stopBtn.style.display = "none";
  }

  async _handleFile(event) {
    const file = event.target.files && event.target.files[0];
    if (!file || typeof Html5Qrcode === "undefined") return;

    const fileScanner = new Html5Qrcode(this.elementId);
    try {
      const decodedText = await fileScanner.scanFile(file, true);
      const code = (decodedText || "").trim();
      if (code && this.onDecoded) {
        await this.onDecoded(code, "file");
      }
    } catch (err) {
      this.setStatus("Im ausgewählten Bild wurde kein Barcode erkannt.");
    } finally {
      try {
        await fileScanner.clear();
      } catch (err) {
        // ignorieren
      }
      event.target.value = "";
    }
  }
}
