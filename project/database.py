# database.py coded with help by Gemini
import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "wawi.db"
DB_PATH = Path(os.environ.get("DB_PATH", str(DEFAULT_DB_PATH)))


def get_db_connection() -> sqlite3.Connection:
    """Öffnet eine SQLite-Verbindung mit Spaltenzugriff per Name und aktivierten Foreign Keys."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn



def init_db() -> None:
    """Initialisiert alle Tabellen für das Warenwirtschaftssystem."""
    with get_db_connection() as conn:
        # Artikelstammdaten (EAN eindeutig, Bezeichnung sowie aktuelle EK- und VK-Preise)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS artikel (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ean TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                ek_preis REAL NOT NULL DEFAULT 0.0,
                vk_preis REAL NOT NULL DEFAULT 0.0,
                erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Lagerplätze (z. B. A1, B2)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lagerplaetze (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                beschreibung TEXT DEFAULT ''
            );
        """)

        # Bestände pro Artikel und Lagerplatz (ermöglicht mehrere Lagerplätze pro Artikel)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bestandsplaetze (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                artikel_id INTEGER NOT NULL,
                lagerplatz_id INTEGER NOT NULL,
                menge INTEGER NOT NULL DEFAULT 0 CHECK (menge >= 0),
                UNIQUE (artikel_id, lagerplatz_id),
                FOREIGN KEY (artikel_id) REFERENCES artikel (id) ON DELETE CASCADE,
                FOREIGN KEY (lagerplatz_id) REFERENCES lagerplaetze (id) ON DELETE CASCADE
            );
        """)

        # Buchungsprotokoll für Bilanz & Nachvollziehbarkeit
        conn.execute("""
            CREATE TABLE IF NOT EXISTS buchungen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                typ TEXT NOT NULL, -- EINKAUF, VERKAUF, UMLAGERUNG, INVENTUR
                artikel_id INTEGER NOT NULL,
                von_lagerplatz_id INTEGER,
                nach_lagerplatz_id INTEGER,
                menge INTEGER NOT NULL,
                einzelpreis REAL NOT NULL DEFAULT 0.0,
                erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (artikel_id) REFERENCES artikel (id),
                FOREIGN KEY (von_lagerplatz_id) REFERENCES lagerplaetze (id),
                FOREIGN KEY (nach_lagerplatz_id) REFERENCES lagerplaetze (id)
            );
        """)

        # Gespeicherte Einkaufslisten
        conn.execute("""
            CREATE TABLE IF NOT EXISTS einkaufslisten (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Positionen einer Einkaufsliste (bearbeitbar & abhakbar)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS einkaufsliste_positionen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                liste_id INTEGER NOT NULL,
                ean TEXT NOT NULL,
                artikel_name TEXT NOT NULL,
                lagerplatz_code TEXT DEFAULT '',
                menge INTEGER NOT NULL DEFAULT 1 CHECK (menge > 0),
                erledigt INTEGER NOT NULL DEFAULT 0,
                erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (liste_id) REFERENCES einkaufslisten (id) ON DELETE CASCADE
            );
        """)

        conn.commit()
