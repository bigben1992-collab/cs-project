# app.py coded with help by Gemini
import os
from functools import wraps

import requests
from flask import (
    Flask,
    g,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database import _is_postgres, get_db_connection, init_db

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Auf Render (HTTPS) automatisch Secure-Cookies aktivieren
if os.environ.get("RENDER") or os.environ.get("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SECURE"] = True

init_db()


def login_required(view):
    """Schützt Seiten- und API-Routen und stellt g.tenant_id & g.user_id bereit."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        tenant_id = session.get("tenant_id")
        if not user_id or not tenant_id:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Nicht angemeldet."}), 401
            return redirect(url_for("login", next=request.path))
        g.user_id = user_id
        g.tenant_id = tenant_id
        return view(*args, **kwargs)
    return wrapped


def _get_or_create_liste_id(conn, tenant_id: int, listen_name: str) -> int:
    """Gibt die ID einer Einkaufsliste des Mandanten zurück und legt sie bei Bedarf an."""
    clean_name = (listen_name or "Standard-Einkaufsliste").strip() or "Standard-Einkaufsliste"
    conn.execute(
        "INSERT OR IGNORE INTO einkaufslisten (tenant_id, name) VALUES (?, ?)",
        (tenant_id, clean_name),
    )
    row = conn.execute(
        "SELECT id FROM einkaufslisten WHERE tenant_id = ? AND name = ?",
        (tenant_id, clean_name),
    ).fetchone()
    return row["id"]


# ---------------------------------------------------------------------------
# Auth: Registrierung, Login & Logout
# ---------------------------------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        tenant_name = (request.form.get("tenant_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not tenant_name or not email or len(password) < 6:
            return render_template(
                "register.html",
                error="Bitte Betriebsname, gültige E-Mail und Passwort (mind. 6 Zeichen) angeben.",
                tenant_name=tenant_name,
                email=email,
            ), 400

        pw_hash = generate_password_hash(password)
        with get_db_connection() as conn:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                return render_template(
                    "register.html",
                    error="Diese E-Mail-Adresse ist bereits registriert.",
                    tenant_name=tenant_name,
                    email=email,
                ), 409

            if _is_postgres():
                tenant_id = conn.execute(
                    "INSERT INTO tenants (name) VALUES (?) RETURNING id",
                    (tenant_name,),
                ).fetchone()["id"]
                user_id = conn.execute(
                    """
                    INSERT INTO users (tenant_id, email, password_hash, rolle)
                    VALUES (?, ?, ?, 'owner') RETURNING id
                    """,
                    (tenant_id, email, pw_hash),
                ).fetchone()["id"]
            else:
                cur_t = conn.execute("INSERT INTO tenants (name) VALUES (?)", (tenant_name,))
                tenant_id = cur_t.lastrowid
                cur_u = conn.execute(
                    """
                    INSERT INTO users (tenant_id, email, password_hash, rolle)
                    VALUES (?, ?, ?, 'owner')
                    """,
                    (tenant_id, email, pw_hash),
                )
                user_id = cur_u.lastrowid

            conn.execute(
                "INSERT OR IGNORE INTO einkaufslisten (tenant_id, name) VALUES (?, ?)",
                (tenant_id, "Standard-Einkaufsliste"),
            )
            conn.commit()

        session.clear()
        session["user_id"] = user_id
        session["tenant_id"] = tenant_id
        session["tenant_name"] = tenant_name
        return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        with get_db_connection() as conn:
            user = conn.execute(
                """
                SELECT u.id, u.tenant_id, u.password_hash, t.name AS tenant_name
                FROM users u
                JOIN tenants t ON t.id = u.tenant_id
                WHERE u.email = ?
                """,
                (email,),
            ).fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            return render_template(
                "login.html",
                error="E-Mail oder Passwort ist falsch.",
                email=email,
            ), 401

        session.clear()
        session["user_id"] = user["id"]
        session["tenant_id"] = user["tenant_id"]
        session["tenant_name"] = user["tenant_name"]
        next_url = request.args.get("next") or url_for("index")
        return redirect(next_url)

    return render_template("login.html")


@app.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# PWA & TWA: Service Worker und Digital Asset Links (öffentlich)
# ---------------------------------------------------------------------------

@app.route("/sw.js")
def service_worker():
    response = make_response(app.send_static_file("sw.js"))
    response.headers["Content-Type"] = "application/javascript; charset=utf-8"
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.route("/.well-known/assetlinks.json")
def assetlinks():
    sha256_fingerprint = (os.environ.get("ANDROID_SHA256_FINGERPRINT") or "").strip().upper()
    package_name = (os.environ.get("ANDROID_PACKAGE_NAME") or "app.lagerverwaltung.twa").strip()

    if not sha256_fingerprint:
        return jsonify([]), 200

    payload = [
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": package_name,
                "sha256_cert_fingerprints": [sha256_fingerprint],
            },
        }
    ]
    response = jsonify(payload)
    response.headers["Content-Type"] = "application/json; charset=utf-8"
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


# ---------------------------------------------------------------------------
# Seitenrouten (geschützt)
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def index():
    return render_template("index.html")


@app.route("/einkauf")
@login_required
def einkauf():
    return render_template("einkauf.html")


@app.route("/verkauf")
@login_required
def verkauf():
    return render_template("verkauf.html")


@app.route("/bestand")
@login_required
def bestandsabfrage():
    return render_template("bestandsabfrage.html")


@app.route("/bilanz")
@login_required
def bilanz():
    return render_template("bilanz.html")


# ---------------------------------------------------------------------------
# EAN-Lookup (mandantenspezifischer Stamm + OpenFoodFacts)
# ---------------------------------------------------------------------------

@app.route("/api/ean/<ean>")
@login_required
def api_ean_lookup(ean: str):
    clean_ean = ean.strip()
    if not clean_ean:
        return jsonify({"error": "Ungültige EAN"}), 400

    with get_db_connection() as conn:
        lokal = conn.execute(
            "SELECT id, name, ek_preis, vk_preis FROM artikel WHERE tenant_id = ? AND ean = ?",
            (g.tenant_id, clean_ean),
        ).fetchone()

        if lokal:
            platz_rows = conn.execute(
                """
                SELECT l.code, bp.menge
                FROM bestandsplaetze bp
                JOIN lagerplaetze l ON l.id = bp.lagerplatz_id
                WHERE bp.tenant_id = ? AND bp.artikel_id = ?
                ORDER BY l.code ASC
                """,
                (g.tenant_id, lokal["id"]),
            ).fetchall()

            return jsonify({
                "found": True,
                "source": "Lokaler Artikelstamm",
                "suggested_name": lokal["name"],
                "ek_preis": lokal["ek_preis"],
                "vk_preis": lokal["vk_preis"],
                "plaetze": [{"code": r["code"], "menge": r["menge"]} for r in platz_rows],
            })

    try:
        url = f"https://world.openfoodfacts.org/api/v2/product/{clean_ean}.json"
        resp = requests.get(
            url,
            headers={"User-Agent": "CS50-Warenwirtschaft/2.0 (student-project)"},
            timeout=5,
        )
        if resp.status_code == 200:
            payload = resp.json()
            if payload.get("status") == 1:
                product = payload.get("product", {})
                suggested = (
                    product.get("product_name_de")
                    or product.get("product_name")
                    or product.get("generic_name")
                    or ""
                ).strip()
                if suggested:
                    return jsonify({
                        "found": True,
                        "source": "OpenFoodFacts",
                        "suggested_name": suggested,
                        "ek_preis": None,
                        "vk_preis": None,
                        "plaetze": [],
                    })
    except requests.RequestException:
        pass

    return jsonify({"found": False, "suggested_name": "", "plaetze": []})


# ---------------------------------------------------------------------------
# Einkauf & Verkauf
# ---------------------------------------------------------------------------

@app.route("/api/einkauf", methods=["POST"])
@login_required
def api_einkauf():
    data = request.get_json(silent=True) or {}
    ean = (data.get("ean") or "").strip()
    name = (data.get("name") or "").strip()
    lagerplatz = (data.get("lagerplatz") or "").strip().upper()

    try:
        menge = int(data.get("menge", 0))
        ek_preis = float(data.get("ek_preis", 0.0))
    except (TypeError, ValueError):
        return jsonify({"error": "Menge und Einkaufspreis müssen gültige Zahlen sein."}), 400

    if not ean or not name or not lagerplatz:
        return jsonify({"error": "EAN, Warenname und Lagerplatz sind Pflichtfelder."}), 400
    if menge <= 0:
        return jsonify({"error": "Die Einkaufsmenge muss größer als 0 sein."}), 400
    if ek_preis < 0:
        return jsonify({"error": "Der Einkaufspreis darf nicht negativ sein."}), 400

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO artikel (tenant_id, ean, name, ek_preis)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tenant_id, ean) DO UPDATE SET
                name = EXCLUDED.name,
                ek_preis = EXCLUDED.ek_preis
            """,
            (g.tenant_id, ean, name, ek_preis),
        )
        artikel_id = conn.execute(
            "SELECT id FROM artikel WHERE tenant_id = ? AND ean = ?",
            (g.tenant_id, ean),
        ).fetchone()["id"]

        conn.execute(
            "INSERT OR IGNORE INTO lagerplaetze (tenant_id, code) VALUES (?, ?)",
            (g.tenant_id, lagerplatz),
        )
        lagerplatz_id = conn.execute(
            "SELECT id FROM lagerplaetze WHERE tenant_id = ? AND code = ?",
            (g.tenant_id, lagerplatz),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO bestandsplaetze (tenant_id, artikel_id, lagerplatz_id, menge)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tenant_id, artikel_id, lagerplatz_id) DO UPDATE SET
                menge = bestandsplaetze.menge + EXCLUDED.menge
            """,
            (g.tenant_id, artikel_id, lagerplatz_id, menge),
        )
        neuer_bestand = conn.execute(
            """
            SELECT menge FROM bestandsplaetze
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (g.tenant_id, artikel_id, lagerplatz_id),
        ).fetchone()["menge"]

        conn.execute(
            """
            INSERT INTO buchungen (tenant_id, typ, artikel_id, nach_lagerplatz_id, menge, einzelpreis)
            VALUES (?, 'EINKAUF', ?, ?, ?, ?)
            """,
            (g.tenant_id, artikel_id, lagerplatz_id, menge, ek_preis),
        )
        conn.commit()

    return jsonify({
        "status": "ok",
        "ean": ean,
        "name": name,
        "lagerplatz": lagerplatz,
        "menge": menge,
        "neuer_bestand": neuer_bestand,
    }), 201


@app.route("/api/verkauf", methods=["POST"])
@login_required
def api_verkauf():
    data = request.get_json(silent=True) or {}
    ean = (data.get("ean") or "").strip()
    lagerplatz = (data.get("lagerplatz") or "").strip().upper()

    try:
        menge = int(data.get("menge", 0))
        vk_preis = float(data.get("vk_preis", 0.0))
    except (TypeError, ValueError):
        return jsonify({"error": "Menge und Verkaufspreis müssen gültige Zahlen sein."}), 400

    if not ean or not lagerplatz:
        return jsonify({"error": "EAN und Lagerplatz sind Pflichtfelder."}), 400
    if menge <= 0:
        return jsonify({"error": "Die Verkaufsmenge muss größer als 0 sein."}), 400
    if vk_preis < 0:
        return jsonify({"error": "Der Verkaufspreis darf nicht negativ sein."}), 400

    with get_db_connection() as conn:
        artikel = conn.execute(
            "SELECT id, name FROM artikel WHERE tenant_id = ? AND ean = ?",
            (g.tenant_id, ean),
        ).fetchone()
        if not artikel:
            return jsonify({"error": f"Artikel mit EAN '{ean}' wurde nicht gefunden."}), 404

        platz = conn.execute(
            "SELECT id, code FROM lagerplaetze WHERE tenant_id = ? AND code = ?",
            (g.tenant_id, lagerplatz),
        ).fetchone()
        if not platz:
            return jsonify({"error": f"Lagerplatz '{lagerplatz}' existiert nicht."}), 404

        bestand_row = conn.execute(
            """
            SELECT menge FROM bestandsplaetze
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (g.tenant_id, artikel["id"], platz["id"]),
        ).fetchone()

        aktueller_bestand = bestand_row["menge"] if bestand_row else 0
        if aktueller_bestand < menge:
            return jsonify({
                "error": (
                    f"Nicht genügend Bestand auf {platz['code']}: "
                    f"verfügbar {aktueller_bestand} Stk., angefragt {menge} Stk."
                )
            }), 400

        neuer_bestand = aktueller_bestand - menge
        conn.execute(
            """
            UPDATE bestandsplaetze SET menge = ?
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (neuer_bestand, g.tenant_id, artikel["id"], platz["id"]),
        )
        conn.execute(
            "UPDATE artikel SET vk_preis = ? WHERE tenant_id = ? AND id = ?",
            (vk_preis, g.tenant_id, artikel["id"]),
        )
        conn.execute(
            """
            INSERT INTO buchungen (tenant_id, typ, artikel_id, von_lagerplatz_id, menge, einzelpreis)
            VALUES (?, 'VERKAUF', ?, ?, ?, ?)
            """,
            (g.tenant_id, artikel["id"], platz["id"], menge, vk_preis),
        )
        conn.commit()

    return jsonify({
        "status": "ok",
        "ean": ean,
        "name": artikel["name"],
        "lagerplatz": platz["code"],
        "menge": menge,
        "neuer_bestand": neuer_bestand,
    }), 201


# ---------------------------------------------------------------------------
# Bestandsabfrage, Anpassung & Umlagerung
# ---------------------------------------------------------------------------

@app.route("/api/bestand")
@login_required
def api_bestand():
    suche = (request.args.get("suche") or "").strip()
    lagerplatz = (request.args.get("lagerplatz") or "").strip().upper()
    nur_bestand_null = (request.args.get("bestand_null") or "").strip() in ("1", "true", "yes")

    sql = """
        SELECT
            a.id AS artikel_id,
            a.ean,
            a.name,
            a.ek_preis,
            a.vk_preis,
            l.id AS lagerplatz_id,
            l.code AS lagerplatz,
            bp.menge
        FROM bestandsplaetze bp
        JOIN artikel a ON a.id = bp.artikel_id
        JOIN lagerplaetze l ON l.id = bp.lagerplatz_id
        WHERE bp.tenant_id = ?
    """
    params = [g.tenant_id]

    if suche:
        sql += " AND (a.ean LIKE ? OR a.name LIKE ?)"
        term = f"%{suche}%"
        params.extend([term, term])

    if lagerplatz:
        sql += " AND l.code = ?"
        params.append(lagerplatz)

    if nur_bestand_null:
        sql += " AND bp.menge = 0"

    sql += " ORDER BY a.name ASC, l.code ASC"

    with get_db_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        plaetze = conn.execute(
            "SELECT code FROM lagerplaetze WHERE tenant_id = ? ORDER BY code ASC",
            (g.tenant_id,),
        ).fetchall()

    return jsonify({
        "items": [
            {
                "artikel_id": r["artikel_id"],
                "ean": r["ean"],
                "name": r["name"],
                "ek_preis": r["ek_preis"],
                "vk_preis": r["vk_preis"],
                "lagerplatz_id": r["lagerplatz_id"],
                "lagerplatz": r["lagerplatz"],
                "menge": r["menge"],
            }
            for r in rows
        ],
        "lagerplaetze": [p["code"] for p in plaetze],
    })


@app.route("/api/artikel/anpassen", methods=["POST"])
@login_required
def api_artikel_anpassen():
    data = request.get_json(silent=True) or {}

    try:
        artikel_id = int(data.get("artikel_id", 0))
        lagerplatz_id = int(data.get("lagerplatz_id", 0))
        neue_menge = int(data.get("menge", 0))
        ek_preis = float(data.get("ek_preis", 0.0))
        vk_preis = float(data.get("vk_preis", 0.0))
    except (TypeError, ValueError):
        return jsonify({"error": "Ungültige Zahlenwerte bei Menge oder Preisen."}), 400

    neuer_name = (data.get("name") or "").strip()
    if artikel_id <= 0 or lagerplatz_id <= 0 or not neuer_name:
        return jsonify({"error": "Artikel, Lagerplatz und Bezeichnung sind erforderlich."}), 400
    if neue_menge < 0 or ek_preis < 0 or vk_preis < 0:
        return jsonify({"error": "Menge und Preise dürfen nicht negativ sein."}), 400

    with get_db_connection() as conn:
        bestand_row = conn.execute(
            """
            SELECT menge FROM bestandsplaetze
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (g.tenant_id, artikel_id, lagerplatz_id),
        ).fetchone()
        if not bestand_row:
            return jsonify({"error": "Bestandseintrag wurde nicht gefunden."}), 404

        alte_menge = bestand_row["menge"]

        conn.execute(
            """
            UPDATE artikel SET name = ?, ek_preis = ?, vk_preis = ?
            WHERE tenant_id = ? AND id = ?
            """,
            (neuer_name, ek_preis, vk_preis, g.tenant_id, artikel_id),
        )
        conn.execute(
            """
            UPDATE bestandsplaetze SET menge = ?
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (neue_menge, g.tenant_id, artikel_id, lagerplatz_id),
        )
        if neue_menge != alte_menge:
            conn.execute(
                """
                INSERT INTO buchungen
                    (tenant_id, typ, artikel_id, von_lagerplatz_id, nach_lagerplatz_id, menge, einzelpreis)
                VALUES (?, 'INVENTUR', ?, ?, ?, ?, ?)
                """,
                (g.tenant_id, artikel_id, lagerplatz_id, lagerplatz_id, neue_menge, ek_preis),
            )
        conn.commit()

    return jsonify({"status": "ok", "message": f'"{neuer_name}" wurde aktualisiert.'})


@app.route("/api/umlagerung", methods=["POST"])
@login_required
def api_umlagerung():
    data = request.get_json(silent=True) or {}
    ziel_code = (data.get("ziel_lagerplatz") or "").strip().upper()

    try:
        artikel_id = int(data.get("artikel_id", 0))
        quell_platz_id = int(data.get("quell_lagerplatz_id", 0))
        menge = int(data.get("menge", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Ungültige Werte für die Umlagerung."}), 400

    if artikel_id <= 0 or quell_platz_id <= 0 or not ziel_code or menge <= 0:
        return jsonify({"error": "Artikel, Quellplatz, Zielplatz und Menge (> 0) sind erforderlich."}), 400

    with get_db_connection() as conn:
        quell_platz = conn.execute(
            "SELECT id, code FROM lagerplaetze WHERE tenant_id = ? AND id = ?",
            (g.tenant_id, quell_platz_id),
        ).fetchone()
        if not quell_platz:
            return jsonify({"error": "Quell-Lagerplatz nicht gefunden."}), 404
        if quell_platz["code"] == ziel_code:
            return jsonify({"error": "Quell- und Ziel-Lagerplatz dürfen nicht gleich sein."}), 400

        quell_bestand_row = conn.execute(
            """
            SELECT menge FROM bestandsplaetze
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (g.tenant_id, artikel_id, quell_platz_id),
        ).fetchone()
        quell_bestand = quell_bestand_row["menge"] if quell_bestand_row else 0
        if quell_bestand < menge:
            return jsonify({
                "error": f"Nicht genug Bestand auf {quell_platz['code']} (verfügbar: {quell_bestand} Stk.)."
            }), 400

        conn.execute(
            "INSERT OR IGNORE INTO lagerplaetze (tenant_id, code) VALUES (?, ?)",
            (g.tenant_id, ziel_code),
        )
        ziel_platz = conn.execute(
            "SELECT id, code FROM lagerplaetze WHERE tenant_id = ? AND code = ?",
            (g.tenant_id, ziel_code),
        ).fetchone()

        conn.execute(
            """
            UPDATE bestandsplaetze SET menge = menge - ?
            WHERE tenant_id = ? AND artikel_id = ? AND lagerplatz_id = ?
            """,
            (menge, g.tenant_id, artikel_id, quell_platz_id),
        )
        conn.execute(
            """
            INSERT INTO bestandsplaetze (tenant_id, artikel_id, lagerplatz_id, menge)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tenant_id, artikel_id, lagerplatz_id) DO UPDATE SET
                menge = bestandsplaetze.menge + EXCLUDED.menge
            """,
            (g.tenant_id, artikel_id, ziel_platz["id"], menge),
        )

        ek_preis = conn.execute(
            "SELECT ek_preis FROM artikel WHERE tenant_id = ? AND id = ?",
            (g.tenant_id, artikel_id),
        ).fetchone()["ek_preis"]
        conn.execute(
            """
            INSERT INTO buchungen
                (tenant_id, typ, artikel_id, von_lagerplatz_id, nach_lagerplatz_id, menge, einzelpreis)
            VALUES (?, 'UMLAGERUNG', ?, ?, ?, ?, ?)
            """,
            (g.tenant_id, artikel_id, quell_platz_id, ziel_platz["id"], menge, ek_preis),
        )
        conn.commit()

    return jsonify({
        "status": "ok",
        "message": f"{menge} Stk. von {quell_platz['code']} nach {ziel_platz['code']} umgelagert.",
    })


# ---------------------------------------------------------------------------
# Einkaufsliste
# ---------------------------------------------------------------------------

@app.route("/api/einkaufsliste", methods=["GET"])
@login_required
def api_get_einkaufsliste():
    listen_name = (request.args.get("liste") or "Standard-Einkaufsliste").strip()
    with get_db_connection() as conn:
        listen_rows = conn.execute(
            "SELECT name FROM einkaufslisten WHERE tenant_id = ? ORDER BY id ASC",
            (g.tenant_id,),
        ).fetchall()
        listen = [r["name"] for r in listen_rows]
        if "Standard-Einkaufsliste" not in listen:
            listen.insert(0, "Standard-Einkaufsliste")

        liste_row = conn.execute(
            "SELECT id FROM einkaufslisten WHERE tenant_id = ? AND name = ?",
            (g.tenant_id, listen_name),
        ).fetchone()

        positionen = []
        if liste_row:
            pos_rows = conn.execute(
                """
                SELECT id, ean, artikel_name, lagerplatz_code, menge, erledigt
                FROM einkaufsliste_positionen
                WHERE tenant_id = ? AND liste_id = ?
                ORDER BY erledigt ASC, id ASC
                """,
                (g.tenant_id, liste_row["id"]),
            ).fetchall()
            positionen = [
                {
                    "id": p["id"],
                    "ean": p["ean"],
                    "artikel_name": p["artikel_name"],
                    "lagerplatz_code": p["lagerplatz_code"] or "",
                    "menge": p["menge"],
                    "erledigt": bool(p["erledigt"]),
                }
                for p in pos_rows
            ]

    return jsonify({"liste": listen_name, "listen": listen, "positionen": positionen})


@app.route("/api/einkaufslisten/erstellen", methods=["POST"])
@login_required
def api_einkaufsliste_erstellen():
    data = request.get_json(silent=True) or {}
    listen_name = (data.get("name") or "").strip()

    if not listen_name:
        return jsonify({"error": "Bitte einen Namen für die Einkaufsliste eingeben."}), 400

    with get_db_connection() as conn:
        _get_or_create_liste_id(conn, g.tenant_id, listen_name)
        conn.commit()

    return jsonify({"status": "ok", "name": listen_name}), 201


@app.route("/api/einkaufslisten", methods=["DELETE"])
@login_required
def api_einkaufsliste_loeschen():
    data = request.get_json(silent=True) or {}
    listen_name = (data.get("name") or "").strip()

    if not listen_name:
        return jsonify({"error": "Bitte den Namen der zu löschenden Liste angeben."}), 400
    if listen_name == "Standard-Einkaufsliste":
        return jsonify({"error": "Die Standard-Einkaufsliste kann nicht gelöscht werden."}), 400

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT id FROM einkaufslisten WHERE tenant_id = ? AND name = ?",
            (g.tenant_id, listen_name),
        ).fetchone()
        if not row:
            return jsonify({"error": f'Einkaufsliste "{listen_name}" wurde nicht gefunden.'}), 404

        liste_id = row["id"]
        conn.execute(
            "DELETE FROM einkaufsliste_positionen WHERE tenant_id = ? AND liste_id = ?",
            (g.tenant_id, liste_id),
        )
        conn.execute(
            "DELETE FROM einkaufslisten WHERE tenant_id = ? AND id = ?",
            (g.tenant_id, liste_id),
        )
        conn.commit()

    return jsonify({"status": "ok", "deleted": listen_name})


@app.route("/api/einkaufsliste/hinzufuegen", methods=["POST"])
@login_required
def api_einkaufsliste_hinzufuegen():
    data = request.get_json(silent=True) or {}
    listen_name = (data.get("liste") or "Standard-Einkaufsliste").strip()
    ean = (data.get("ean") or "").strip()
    artikel_name = (data.get("artikel_name") or "").strip()
    lagerplatz_code = (data.get("lagerplatz_code") or "").strip().upper()

    try:
        menge = int(data.get("menge", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "Ungültige Bestellmenge."}), 400

    if not ean or not artikel_name or menge <= 0:
        return jsonify({"error": "EAN, Artikelname und Menge (> 0) sind erforderlich."}), 400

    with get_db_connection() as conn:
        liste_id = _get_or_create_liste_id(conn, g.tenant_id, listen_name)
        existing = conn.execute(
            """
            SELECT id, menge FROM einkaufsliste_positionen
            WHERE tenant_id = ? AND liste_id = ? AND ean = ? AND lagerplatz_code = ?
            """,
            (g.tenant_id, liste_id, ean, lagerplatz_code),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE einkaufsliste_positionen
                SET menge = ?, artikel_name = ?, erledigt = 0
                WHERE tenant_id = ? AND id = ?
                """,
                (existing["menge"] + menge, artikel_name, g.tenant_id, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO einkaufsliste_positionen
                    (tenant_id, liste_id, ean, artikel_name, lagerplatz_code, menge, erledigt)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (g.tenant_id, liste_id, ean, artikel_name, lagerplatz_code, menge),
            )
        conn.commit()

    return jsonify({"status": "ok", "message": f'"{artikel_name}" auf Einkaufsliste gesetzt.'}), 201


@app.route("/api/einkaufsliste/<int:pos_id>", methods=["PATCH"])
@login_required
def api_einkaufsliste_update(pos_id: int):
    data = request.get_json(silent=True) or {}
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT id, menge, lagerplatz_code, erledigt
            FROM einkaufsliste_positionen
            WHERE tenant_id = ? AND id = ?
            """,
            (g.tenant_id, pos_id),
        ).fetchone()
        if not row:
            return jsonify({"error": "Position nicht gefunden."}), 404

        neue_menge = row["menge"]
        if "menge" in data:
            try:
                neue_menge = int(data["menge"])
            except (TypeError, ValueError):
                return jsonify({"error": "Menge muss eine Ganzzahl sein."}), 400
            if neue_menge <= 0:
                return jsonify({"error": "Menge muss größer als 0 sein."}), 400

        neuer_platz = (
            (data.get("lagerplatz_code") or "").strip().upper()
            if "lagerplatz_code" in data
            else row["lagerplatz_code"]
        )
        neuer_status = (
            (1 if bool(data["erledigt"]) else 0)
            if "erledigt" in data
            else row["erledigt"]
        )

        conn.execute(
            """
            UPDATE einkaufsliste_positionen
            SET menge = ?, lagerplatz_code = ?, erledigt = ?
            WHERE tenant_id = ? AND id = ?
            """,
            (neue_menge, neuer_platz, neuer_status, g.tenant_id, pos_id),
        )
        conn.commit()

    return jsonify({"status": "ok"})


@app.route("/api/einkaufsliste/<int:pos_id>", methods=["DELETE"])
@login_required
def api_einkaufsliste_delete(pos_id: int):
    with get_db_connection() as conn:
        cur = conn.execute(
            "DELETE FROM einkaufsliste_positionen WHERE tenant_id = ? AND id = ?",
            (g.tenant_id, pos_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return jsonify({"error": "Position nicht gefunden."}), 404
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Bilanz & Diagrammdaten
# ---------------------------------------------------------------------------

@app.route("/api/bilanz")
@login_required
def api_bilanz():
    artikel_filter = (request.args.get("artikel_id") or "").strip()
    lagerplatz_filter = (request.args.get("lagerplatz") or "").strip().upper()

    with get_db_connection() as conn:
        alle_artikel = [
            {"id": r["id"], "ean": r["ean"], "name": r["name"]}
            for r in conn.execute(
                "SELECT id, ean, name FROM artikel WHERE tenant_id = ? ORDER BY name ASC",
                (g.tenant_id,),
            ).fetchall()
        ]
        alle_plaetze = [
            r["code"]
            for r in conn.execute(
                "SELECT code FROM lagerplaetze WHERE tenant_id = ? ORDER BY code ASC",
                (g.tenant_id,),
            ).fetchall()
        ]

        bestand_sql = """
            SELECT a.id AS artikel_id, a.name AS artikel_name, a.ek_preis, l.code AS lagerplatz, bp.menge
            FROM bestandsplaetze bp
            JOIN artikel a ON a.id = bp.artikel_id
            JOIN lagerplaetze l ON l.id = bp.lagerplatz_id
            WHERE bp.tenant_id = ?
        """
        bestand_params = [g.tenant_id]
        if artikel_filter:
            bestand_sql += " AND a.id = ?"
            bestand_params.append(int(artikel_filter))
        if lagerplatz_filter:
            bestand_sql += " AND l.code = ?"
            bestand_params.append(lagerplatz_filter)

        bestand_rows = conn.execute(bestand_sql, bestand_params).fetchall()

        lagerwert_ek = 0.0
        gesamtbestand_stk = 0
        bestand_pro_platz = {}
        bestand_pro_artikel = {}

        for r in bestand_rows:
            menge = int(r["menge"])
            ek = float(r["ek_preis"])
            gesamtbestand_stk += menge
            lagerwert_ek += menge * ek
            bestand_pro_platz[r["lagerplatz"]] = bestand_pro_platz.get(r["lagerplatz"], 0) + menge
            bestand_pro_artikel[r["artikel_name"]] = bestand_pro_artikel.get(r["artikel_name"], 0) + menge

        buchung_sql = """
            SELECT b.typ, b.menge, b.einzelpreis, a.name AS artikel_name,
                   lp_nach.code AS nach_platz, lp_von.code AS von_platz
            FROM buchungen b
            JOIN artikel a ON a.id = b.artikel_id
            LEFT JOIN lagerplaetze lp_nach ON lp_nach.id = b.nach_lagerplatz_id
            LEFT JOIN lagerplaetze lp_von ON lp_von.id = b.von_lagerplatz_id
            WHERE b.tenant_id = ? AND b.typ IN ('EINKAUF', 'VERKAUF')
        """
        buchung_params = [g.tenant_id]
        if artikel_filter:
            buchung_sql += " AND a.id = ?"
            buchung_params.append(int(artikel_filter))
        if lagerplatz_filter:
            buchung_sql += " AND (lp_nach.code = ? OR lp_von.code = ?)"
            buchung_params.extend([lagerplatz_filter, lagerplatz_filter])

        buchung_rows = conn.execute(buchung_sql, buchung_params).fetchall()

        einkauf_summe = 0.0
        verkauf_summe = 0.0
        ek_pro_artikel = {}
        vk_pro_artikel = {}
        ek_pro_platz = {}
        vk_pro_platz = {}

        for b in buchung_rows:
            betrag = int(b["menge"]) * float(b["einzelpreis"])
            art = b["artikel_name"]
            if b["typ"] == "EINKAUF":
                einkauf_summe += betrag
                ek_pro_artikel[art] = round(ek_pro_artikel.get(art, 0.0) + betrag, 2)
                platz = b["nach_platz"]
                if platz and (not lagerplatz_filter or platz == lagerplatz_filter):
                    ek_pro_platz[platz] = round(ek_pro_platz.get(platz, 0.0) + betrag, 2)
            elif b["typ"] == "VERKAUF":
                verkauf_summe += betrag
                vk_pro_artikel[art] = round(vk_pro_artikel.get(art, 0.0) + betrag, 2)
                platz = b["von_platz"]
                if platz and (not lagerplatz_filter or platz == lagerplatz_filter):
                    vk_pro_platz[platz] = round(vk_pro_platz.get(platz, 0.0) + betrag, 2)

        platz_labels = sorted(set(bestand_pro_platz) | set(ek_pro_platz) | set(vk_pro_platz))
        artikel_labels = sorted(set(bestand_pro_artikel) | set(ek_pro_artikel) | set(vk_pro_artikel))

    return jsonify({
        "filter": {"artikel": alle_artikel, "lagerplaetze": alle_plaetze},
        "kpis": {
            "lagerwert_ek": round(lagerwert_ek, 2),
            "gesamtbestand_stk": gesamtbestand_stk,
            "einkauf_summe": round(einkauf_summe, 2),
            "verkauf_summe": round(verkauf_summe, 2),
            "rohertrag": round(verkauf_summe - einkauf_summe, 2),
        },
        "charts": {
            "platz": {
                "labels": platz_labels,
                "bestand": [bestand_pro_platz.get(k, 0) for k in platz_labels],
                "einkauf_eur": [ek_pro_platz.get(k, 0.0) for k in platz_labels],
                "verkauf_eur": [vk_pro_platz.get(k, 0.0) for k in platz_labels],
            },
            "artikel": {
                "labels": artikel_labels,
                "bestand": [bestand_pro_artikel.get(k, 0) for k in artikel_labels],
                "einkauf_eur": [ek_pro_artikel.get(k, 0.0) for k in artikel_labels],
                "verkauf_eur": [vk_pro_artikel.get(k, 0.0) for k in artikel_labels],
            },
        },
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)