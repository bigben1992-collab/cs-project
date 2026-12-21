# database.py coded with help by Gemini
import os
import re
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "wawi.db"
DB_PATH = Path(os.environ.get("DB_PATH", str(DEFAULT_DB_PATH)))
DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip()


def _is_postgres() -> bool:
    return DATABASE_URL.startswith(("postgres://", "postgresql://"))


def _adapt_sql_for_pg(sql: str) -> str:
    """Übersetzt SQLite-Syntax aus app.py auf PostgreSQL."""
    adapted = sql.replace("?", "%s")
    adapted = re.sub(
        r"INSERT\s+OR\s+IGNORE\s+INTO\s+",
        "INSERT INTO ",
        adapted,
        flags=re.IGNORECASE,
    )
    adapted = re.sub(r"\bexcluded\.", "EXCLUDED.", adapted)
    if re.search(r"INSERT\s+INTO\s+lagerplaetze\s*\(code\)\s*VALUES", adapted, re.IGNORECASE):
        adapted += " ON CONFLICT (code) DO NOTHING"
    elif re.search(r"INSERT\s+INTO\s+einkaufslisten\s*\(name\)\s*VALUES", adapted, re.IGNORECASE):
        adapted += " ON CONFLICT (name) DO NOTHING"
    return adapted


def _split_sql_statements(script: str) -> list[str]:
    """Zerlegt ein DDL-Skript sauber in einzelne Statements für PostgreSQL."""
    cleaned = re.sub(r"--[^\n]*", "", script)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


class _PgCursorWrapper:
    def __init__(self, cursor):
        self._cursor = cursor

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    @property
    def rowcount(self):
        return self._cursor.rowcount


class _PgConnectionWrapper:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql: str, params=()):
        cur = self._conn.cursor()
        cur.execute(_adapt_sql_for_pg(sql), params)
        return _PgCursorWrapper(cur)

    def executescript(self, script: str):
        cur = self._conn.cursor()
        for stmt in _split_sql_statements(script):
            cur.execute(stmt)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        self._conn.close()


def get_db_connection():
    """Öffnet PostgreSQL (wenn DATABASE_URL gesetzt ist) oder lokal SQLite."""
    if _is_postgres():
        import psycopg2
        from psycopg2.extras import RealDictCursor

        kwargs = {"cursor_factory": RealDictCursor}
        if "sslmode=" not in DATABASE_URL:
            kwargs["sslmode"] = "require"
        conn = psycopg2.connect(DATABASE_URL, **kwargs)
        return _PgConnectionWrapper(conn)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS artikel (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ean TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    ek_preis REAL NOT NULL DEFAULT 0.0,
    vk_preis REAL NOT NULL DEFAULT 0.0,
    erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lagerplaetze (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    beschreibung TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bestandsplaetze (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    artikel_id INTEGER NOT NULL,
    lagerplatz_id INTEGER NOT NULL,
    menge INTEGER NOT NULL DEFAULT 0 CHECK (menge >= 0),
    UNIQUE (artikel_id, lagerplatz_id),
    FOREIGN KEY (artikel_id) REFERENCES artikel (id) ON DELETE CASCADE,
    FOREIGN KEY (lagerplatz_id) REFERENCES lagerplaetze (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS buchungen (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    typ TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS einkaufslisten (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP
);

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

INSERT OR IGNORE INTO einkaufslisten (name) VALUES ('Standard-Einkaufsliste');
"""

SCHEMA_POSTGRES = """
CREATE TABLE IF NOT EXISTS artikel (
    id SERIAL PRIMARY KEY,
    ean TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    ek_preis DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    vk_preis DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    erstellt_am TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lagerplaetze (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    beschreibung TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bestandsplaetze (
    id SERIAL PRIMARY KEY,
    artikel_id INTEGER NOT NULL REFERENCES artikel (id) ON DELETE CASCADE,
    lagerplatz_id INTEGER NOT NULL REFERENCES lagerplaetze (id) ON DELETE CASCADE,
    menge INTEGER NOT NULL DEFAULT 0 CHECK (menge >= 0),
    UNIQUE (artikel_id, lagerplatz_id)
);

CREATE TABLE IF NOT EXISTS buchungen (
    id SERIAL PRIMARY KEY,
    typ TEXT NOT NULL,
    artikel_id INTEGER NOT NULL REFERENCES artikel (id),
    von_lagerplatz_id INTEGER REFERENCES lagerplaetze (id),
    nach_lagerplatz_id INTEGER REFERENCES lagerplaetze (id),
    menge INTEGER NOT NULL,
    einzelpreis DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    erstellt_am TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS einkaufslisten (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    erstellt_am TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS einkaufsliste_positionen (
    id SERIAL PRIMARY KEY,
    liste_id INTEGER NOT NULL REFERENCES einkaufslisten (id) ON DELETE CASCADE,
    ean TEXT NOT NULL,
    artikel_name TEXT NOT NULL,
    lagerplatz_code TEXT DEFAULT '',
    menge INTEGER NOT NULL DEFAULT 1 CHECK (menge > 0),
    erledigt INTEGER NOT NULL DEFAULT 0,
    erstellt_am TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO einkaufslisten (name)
VALUES ('Standard-Einkaufsliste')
ON CONFLICT (name) DO NOTHING;
"""


def init_db() -> None:
    """Initialisiert alle Tabellen für das Warenwirtschaftssystem."""
    with get_db_connection() as conn:
        if _is_postgres():
            conn.executescript(SCHEMA_POSTGRES)
        else:
            conn.executescript(SCHEMA_SQLITE)
        conn.commit()