# Grocery Managment System
#### Video Demo: (https://youtube.com/shorts/RXAe7lbaavs?is=Sx5_KHhyB5Y00pHD)
#### Description:

A web-based, Grocery Management System built with Python (Flask), SQLite, HTML5, CSS3, and vanilla JavaScript. Inspired by real-world warehouse and retail logistics workflows, this application allows users to scan EAN barcodes using a smartphone camera, retrieve product name suggestions from the OpenFoodFacts API, manage inventory across multiple storage locations, record purchases and sales, maintain interactive shopping lists, and analyze financial metrics through dynamic charts.

The goal of this project is to provide a lightweight, self-contained inventory solution that works equally well on a desktop computer in an office and on a mobile phone directly in a storage room or warehouse aisle.


---

### Core Features

1. **Barcode Scanning & Two-Stage Product Lookup**
   - Integrates the `html5-qrcode` JavaScript library inside a reusable `BarcodeScannerHelper` class (`static/js/scanner-helper.js`) so users can scan barcodes via live rear-camera video or by selecting/capturing an image file (`Scan an Image File`).
   - Whenever an EAN is scanned or entered manually, the frontend queries `/api/ean/<ean>`. The backend first checks the local SQLite `artikel` table so previously purchased products, prices, and existing storage locations load instantaneously.
   - If the EAN does not exist locally, the backend performs a fallback HTTP GET request to the public OpenFoodFacts v2 REST API (`https://world.openfoodfacts.org/api/v2/product/<ean>.json`) to suggest a matching product name.

2. **Purchasing Module (`Ware Einkaufen`)**
   - Enables booking incoming goods with EAN barcode, product name, target storage location code (e.g., `A1`, `B2`, or `Fridge`), quantity, and unit purchase price (`EK-Preis`).
   - When an existing item is scanned, all current storage locations and their respective quantities appear as clickable chips beneath the location field, making it effortless to either restock an existing shelf or assign a brand-new location.
   - Embeds saved shopping lists directly below the purchase form. Users can load an item from a shopping list into the purchase form with a single click, and once the purchase is booked, the corresponding shopping list entry is automatically marked as completed.

3. **Sales Module (`Ware Verkaufen`)**
   - Looks up local products by EAN and displays all available storage locations along with current stock counts as interactive chips.
   - Because the same product can be stored in multiple locations simultaneously, the user explicitly chooses which shelf or room to pick the goods from.
   - Enforces strict backend validation to prevent negative inventory: if the requested sales quantity exceeds the available stock at the selected location, the server rejects the transaction with a clear error message.

4. **Inventory Query, Adjustments & Transfers (`Bestandsabfrage & Anpassung`)**
   - Combines stock lookup, filtering, editing, stock transfers, and shopping list administration into one unified workspace.
   - Users can filter inventory in real time by EAN or product name, filter by specific storage location, scan a barcode to jump straight to an item, or toggle between all items (`Alle Artikel`) and zero-stock items (`Nur Bestand 0`) to identify products that need reordering.
   - Inline editing allows updating a product's name, purchase price (`EK`), sale price (`VK`), and location-specific stock count. Any manual stock correction is automatically logged as an `INVENTUR` entry in the audit trail.
   - A dedicated transfer panel (`Umlagern`) lets users move a specified quantity of an item from one storage location to another, creating the destination location automatically if it does not yet exist.
   - Includes a full shopping list manager where users can create new named lists, add items directly from the stock table, edit target locations and order quantities inline, check off purchased items, or delete rows.

5. **Financial Balance & Analytics (`Bilanz`)**
   - Computes real-time financial KPIs across the entire warehouse or filtered by a specific product and/or storage location: current inventory valuation at purchase cost (`Lagerwert EK`), total units in stock (`Gesamtbestand`), cumulative purchase expenditure (`Einkaufssumme`), cumulative sales revenue (`Verkaufsumsatz`), and gross profit difference (`VK - EK`).
   - Uses `Chart.js` to render four responsive bar charts: stock quantities by product, stock quantities by storage location, purchase vs. sales monetary volume by product, and purchase vs. sales monetary volume by storage location.

---

### Project Structure

- `app.py`: Main Flask application defining all HTML page routes (`/`, `/einkauf`, `/verkauf`, `/bestand`, `/bilanz`) and RESTful JSON API endpoints (`/api/ean/<ean>`, `/api/einkauf`, `/api/verkauf`, `/api/bestand`, `/api/artikel/anpassen`, `/api/umlagerung`, `/api/einkaufsliste`, and `/api/bilanz`).
- `database.py`: SQLite initialization and connection factory (`get_db_connection`) with `PRAGMA foreign_keys = ON`. Defines six normalized tables: `artikel`, `lagerplaetze`, `bestandsplaetze`, `buchungen`, `einkaufslisten`, and `einkaufsliste_positionen`.
- `requirements.txt`: Lists the external Python dependencies (`Flask`, `requests`, and `gunicorn`).
- `templates/`:
  - `base.html`: Base Jinja2 template providing the responsive container, logo header box, and shared script imports.
  - `index.html`: Main menu featuring color-coded module cards for quick touch navigation.
  - `einkauf.html`: Purchasing interface with camera/file scanner, input form, location chips, and shopping list table.
  - `verkauf.html`: Sales interface with scanner, read-only product confirmation, location selector, and validation alerts.
  - `bestandsabfrage.html`: Comprehensive inventory table with filter controls, collapsible edit/transfer panels, and shopping list editor.
  - `bilanz.html`: Financial dashboard with KPI cards, product/location filters, and four Chart.js canvases.
- `static/css/style.css`: Custom responsive CSS using CSS variables, card elevation shadows, color-coded module accents, badges, and mobile media queries.
- `static/js/`:
  - `nav.js`: Handles collapsing and expanding the module navigation bar on smaller screens.
  - `scanner-helper.js`: Encapsulates `html5-qrcode` camera lifecycle management and image file decoding into a single reusable JavaScript class.
  - `einkauf.js`, `verkauf.js`, `bestandsabfrage.js`, `bilanz.js`: Client-side application logic handling asynchronous `fetch` requests, dynamic DOM rendering, form validation, and chart updates.

---

### Architectural & Design Decisions

- **Consolidating Redundant Views:** Early prototypes separated product queries, location queries, and administrative stock edits into distinct pages. During iterative testing, it became clear that warehouse workflows feel much faster when filtering, editing, transferring, and adding items to a shopping list happen in a single unified view (`Bestandsabfrage & Anpassung`).
- **Multi-Location Stock Modeling:** Storing a single `quantity` column directly inside the `artikel` table would have restricted each product to one shelf. Instead, inventory is modeled via a junction table (`bestandsplaetze`) linking `artikel_id` and `lagerplatz_id` with a `UNIQUE` constraint and `CHECK (menge >= 0)`. This mirrors real warehouse operations where identical goods are split across reserve and picking locations.
- **Immutable Transaction Log (`buchungen`):** Rather than overwriting historical totals, every purchase (`EINKAUF`), sale (`VERKAUF`), transfer (`UMLAGERUNG`), and stock adjustment (`INVENTUR`) writes a timestamped record to `buchungen`. This preserves a complete audit trail and allows the `Bilanz` dashboard to aggregate accurate financial figures by product or storage location.


---

### How to Run Locally

1. Create and activate a Python virtual environment, then install dependencies:
   ```bash
   pip install -r requirements.txt
