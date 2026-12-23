"""Preordini web in locale: cartella, database separato, sync e server HTTP.

Il listino sincronizzato porta con se' le TIPOLOGIE di GSG: nome, ordine di
visualizzazione (posizione), colore di sfondo e visibilita'. Il colore e' un
TColor impacchettato BGR, quindi va convertito in #rrggbb per il browser.

Il sito legge e scrive SOLO su preordinievo.db: il database del gestionale
non viene mai toccato da qui. Il travaso dei preordini negli ordini ufficiali
sara' un passo successivo (stato 'in_attesa' -> 'importato').
"""
import json
import sqlite3
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import preordini_web
from logger import log
from percorsi import SAGRA_DIR
import eventi_preordini as eventi

CARTELLA = SAGRA_DIR / "web" / "preordinievo"
DB_WEB = CARTELLA / "preordinievo.db"
PORTA_DEFAULT = 8080
MAX_BODY = 64 * 1024

# possibili chiavi con cui un articolo punta alla sua tipologia
CHIAVI_TIPOLOGIA = ("id_tipologia", "tipologia", "id_tipo", "tipo",
                    "id_categoria", "categoria")

SCHEMA = """
CREATE TABLE IF NOT EXISTS articoli(
    id INTEGER PRIMARY KEY,
    descrizione TEXT NOT NULL,
    prezzo REAL NOT NULL DEFAULT 0,
    categoria TEXT NOT NULL DEFAULT 'Altro',
    posizione INTEGER NOT NULL DEFAULT 0,
    pos_cat INTEGER NOT NULL DEFAULT 999,
    colore TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS preordini(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codice TEXT NOT NULL UNIQUE,
    creato_il TEXT NOT NULL,
    cliente TEXT NOT NULL,
    tavolo TEXT NOT NULL DEFAULT '',
    coperti INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    asporto INTEGER NOT NULL DEFAULT 0,
    totale REAL NOT NULL DEFAULT 0,
    stato TEXT NOT NULL DEFAULT 'in_attesa');
CREATE TABLE IF NOT EXISTS righe_preordine(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_preordine INTEGER NOT NULL REFERENCES preordini(id) ON DELETE CASCADE,
    id_articolo INTEGER NOT NULL,
    descrizione TEXT NOT NULL,
    quantita INTEGER NOT NULL,
    prezzo REAL NOT NULL);
CREATE TABLE IF NOT EXISTS meta(chiave TEXT PRIMARY KEY, valore TEXT);
"""


def _conn():
    conn = sqlite3.connect(DB_WEB, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _migra(c):
    """Aggiunge le colonne nuove a un database creato prima delle tipologie."""
    presenti = {r["name"] for r in c.execute("PRAGMA table_info(articoli)")}
    for colonna, definition in (("pos_cat", "INTEGER NOT NULL DEFAULT 999"),
                                ("colore", "TEXT NOT NULL DEFAULT ''")):
        if colonna not in presenti:
            c.execute(f"ALTER TABLE articoli ADD COLUMN {colonna} {definition}")


def assicura_logo() -> bool:
    """Scrive logo.png dal modulo incorporato, solo se il file non c'e'.

    Il file su disco vince sempre: chi organizza la sagra puo' sostituirlo
    senza ricompilare. Se non c'e' nemmeno il modulo, la pagina web nasconde
    da sola il riquadro del logo.
    """
    destino = CARTELLA / "logo.png"
    if destino.exists():
        return False
    try:
        import base64

        from logo_predefinito import LOGO_BASE64
    except ImportError:
        return False
    try:
        destino.write_bytes(base64.b64decode(LOGO_BASE64))
    except (ValueError, OSError) as err:
        log(f"Logo predefinito non scritto: {err}")
        return False
    log(f"Logo predefinito scritto in {destino}")
    return True


def prepara_cartella():
    """Crea cartella, asset e database. Idempotente."""
    (CARTELLA / "assets").mkdir(parents=True, exist_ok=True)
    (CARTELLA / "index.html").write_text(preordini_web.INDEX_HTML, encoding="utf-8")
    (CARTELLA / "assets" / "stile.css").write_text(preordini_web.STILE_CSS, encoding="utf-8")
    (CARTELLA / "assets" / "app.js").write_text(preordini_web.APP_JS, encoding="utf-8")
    assicura_logo()
    with _conn() as c:
        c.executescript(SCHEMA)
        _migra(c)
    return CARTELLA


def _colore_css(valore) -> str:
    """sfondo di GSG (TColor BGR) -> '#rrggbb'; vuoto se non utilizzabile."""
    try:
        n = int(valore)
    except (TypeError, ValueError):
        return ""
    if not 0 <= n <= 0xFFFFFF:
        return ""
    return f"#{n & 0xFF:02x}{(n >> 8) & 0xFF:02x}{(n >> 16) & 0xFF:02x}"


def _vero(valore) -> bool:
    """BOOLEAN su SQLite (0/1) e PostgreSQL (true/false), con default vero."""
    if valore is None:
        return True
    if isinstance(valore, str):
        return valore.strip().lower() not in ("0", "false", "f", "no", "off", "")
    return bool(valore)


def _tipologie(db) -> dict:
    """{id: {nome, posizione, colore, visibile}} dalla tabella del gestionale."""
    reali = db.colonne_reali("tipologie")
    if not reali or "id" not in reali or "descrizione" not in reali:
        log("Preordini: tabella 'tipologie' assente, categorie non disponibili.")
        return {}
    pezzi = [f"{db.quot(reali['id'])} AS id",
             f"{db.quot(reali['descrizione'])} AS descrizione",
             (f"{db.quot(reali['posizione'])} AS posizione"
              if "posizione" in reali else "0 AS posizione"),
             (f"{db.quot(reali['visibile'])} AS visibile"
              if "visibile" in reali else "1 AS visibile"),
             (f"{db.quot(reali['sfondo'])} AS sfondo"
              if "sfondo" in reali else "NULL AS sfondo")]
    tipi = {}
    for r in db.query(f"SELECT {', '.join(pezzi)} FROM tipologie"):
        try:
            chiave = int(r["id"])
        except (TypeError, ValueError):
            continue
        tipi[chiave] = {
            "nome": str(r["descrizione"] or "").strip() or "Altro",
            "posizione": int(r["posizione"] or 0),
            "colore": _colore_css(r["sfondo"]),
            "visibile": _vero(r["visibile"]),
        }
    return tipi


def sincronizza_articoli(db) -> tuple:
    """Copia listino + tipologie dal database ufficiale al db dei preordini."""
    prepara_cartella()
    reali = db.colonne_reali("articoli")
    if not reali:
        raise LookupError("tabella 'articoli' non trovata nel database ufficiale")

    tipi = _tipologie(db)
    fk = next((reali[c] for c in CHIAVI_TIPOLOGIA if c in reali), None)
    if tipi and fk is None:
        log("Preordini: nessun collegamento articoli->tipologie. Colonne di "
            f"'articoli': {sorted(reali)}")
    per_nome = {t["nome"].lower(): t for t in tipi.values()}

    expr_tipo = db.quot(fk) if fk else "NULL"
    pos_art = next((reali[c] for c in ("posizione", "pos") if c in reali), None)
    expr_pos = db.quot(pos_art) if pos_art else "0"
    righe = db.query(
        f"SELECT {db.col('articoli', 'id')} AS id, "
        f"{db.col('articoli', 'descrizione')} AS descrizione, "
        f"{db.col('articoli', 'prezzo')} AS prezzo, "
        f"{expr_tipo} AS tipo, {expr_pos} AS posizione FROM articoli")

    try:
        from chiusura import fetch_prezzi_unitari
        coperto, asporto = fetch_prezzi_unitari(db)
    except Exception as err:  # noqa: BLE001 - i prezzi sono un contorno
        log(f"Prezzi coperto/asporto non letti, uso 0: {err}")
        coperto, asporto = 0.0, 0.0

    da_scrivere, nascosti = [], 0
    for r in righe:
        tipo = None
        grezzo = r["tipo"]
        if grezzo is not None:
            try:
                tipo = tipi.get(int(grezzo))
            except (TypeError, ValueError):
                tipo = per_nome.get(str(grezzo).strip().lower())
        if tipo is not None and not tipo["visibile"]:
            nascosti += 1
            continue
        da_scrivere.append((
            int(r["id"]), str(r["descrizione"] or "").strip(),
            float(r["prezzo"] or 0),
            tipo["nome"] if tipo else "Altro",
            int(r["posizione"] or 0),
            tipo["posizione"] if tipo else 999,
            tipo["colore"] if tipo else ""))

    with _conn() as c:
        c.execute("DELETE FROM articoli")
        c.executemany(
            "INSERT INTO articoli(id, descrizione, prezzo, categoria, posizione, "
            "pos_cat, colore) VALUES(?,?,?,?,?,?,?)", da_scrivere)
        for chiave, valore in (("ultimo_sync", time.strftime("%Y-%m-%d %H:%M:%S")),
                               ("prezzo_coperto", f"{coperto:.2f}"),
                               ("prezzo_asporto", f"{asporto:.2f}")):
            c.execute("INSERT OR REPLACE INTO meta(chiave, valore) VALUES(?,?)",
                      (chiave, valore))
    log(f"Preordini: sincronizzati {len(da_scrivere)} articoli in {len(tipi)} "
        f"tipologie ({nascosti} nascosti) -> {DB_WEB}")
    eventi.registra(f"Sincronizzati {len(da_scrivere)} articoli in {len(tipi)} tipologie")
    eventi.registra(f"Sincronizzati {len(da_scrivere)} articoli in {len(tipi)} tipologie")
    return len(da_scrivere), coperto, asporto


def _meta(c) -> dict:
    return {r["chiave"]: r["valore"] for r in c.execute("SELECT * FROM meta")}


def menu() -> dict:
    with _conn() as c:
        m = _meta(c)
        articoli = [dict(r) for r in c.execute(
            "SELECT id, descrizione, prezzo, categoria, colore FROM articoli "
            "ORDER BY pos_cat, categoria, posizione, descrizione")]
    return {"articoli": articoli,
            "coperto": float(m.get("prezzo_coperto", 0) or 0),
            "asporto": float(m.get("prezzo_asporto", 0) or 0),
            "aggiornato": m.get("ultimo_sync", "")}


def preordini_pendenti(limite: int = 50) -> list:
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT codice, cliente, totale, creato_il FROM preordini "
            "WHERE stato = 'in_attesa' ORDER BY id DESC LIMIT ?", (limite,))]


def salva_preordine(dati: dict) -> dict:
    """Valida, ricalcola gli importi dal listino e salva. Ritorna il codice."""
    cliente = str(dati.get("cliente", "")).strip()[:40]
    if not cliente:
        raise ValueError("Serve il nome del cliente.")
    righe = dati.get("righe") or []
    if not isinstance(righe, list) or not righe:
        raise ValueError("Il carrello e' vuoto.")
    if len(righe) > 100:
        raise ValueError("Troppe righe nell'ordine.")
    try:
        coperti = max(0, min(50, int(dati.get("coperti") or 0)))
    except (TypeError, ValueError):
        coperti = 0
    tavolo = str(dati.get("tavolo", "")).strip()[:10]
    note = str(dati.get("note", "")).strip()[:200]
    asporto = 1 if dati.get("asporto") else 0

    with _conn() as c:
        m = _meta(c)
        listino = {r["id"]: dict(r) for r in c.execute("SELECT * FROM articoli")}
        dettaglio, totale = [], 0.0
        for r in righe:
            try:
                aid, q = int(r.get("id")), int(r.get("q"))
            except (TypeError, ValueError):
                raise ValueError("Riga non valida nel carrello.")
            if aid not in listino:
                raise ValueError("Articolo non piu' a listino: ricarica la pagina.")
            if not 1 <= q <= 99:
                raise ValueError("Quantita' non valida (1-99).")
            a = listino[aid]
            dettaglio.append((aid, a["descrizione"], q, a["prezzo"]))
            totale += q * a["prezzo"]
        totale += coperti * float(m.get("prezzo_coperto", 0) or 0)
        if asporto:
            totale += float(m.get("prezzo_asporto", 0) or 0)
        totale = round(totale, 2)

        prefisso = "P" + time.strftime("%d%m")
        for tentativo in range(20):
            n = c.execute("SELECT COUNT(*) FROM preordini WHERE codice LIKE ?",
                          (prefisso + "-%",)).fetchone()[0] + 1 + tentativo
            codice = f"{prefisso}-{n:03d}"
            try:
                cur = c.execute(
                    "INSERT INTO preordini(codice, creato_il, cliente, tavolo, "
                    "coperti, note, asporto, totale) VALUES(?,?,?,?,?,?,?,?)",
                    (codice, time.strftime("%Y-%m-%d %H:%M:%S"), cliente, tavolo,
                     coperti, note, asporto, totale))
                break
            except sqlite3.IntegrityError:
                continue
        else:
            raise ValueError("Codice ordine non generato: riprova.")
        c.executemany(
            "INSERT INTO righe_preordine(id_preordine, id_articolo, descrizione, "
            "quantita, prezzo) VALUES(?,?,?,?,?)",
            [(cur.lastrowid, aid, desc, q, pz) for aid, desc, q, pz in dettaglio])
    log(f"Preordine {codice} salvato: {cliente}, EUR {totale:.2f}")
    eventi.registra(f"Salvato preordine {codice}: {cliente}, EUR {totale:.2f}")
    eventi.registra(f"Salvato preordine {codice}: {cliente}, EUR {totale:.2f}")
    return {"ok": True, "codice": codice, "totale": totale}


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, codice=200):
        corpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/menu":
            try:
                self._json(menu())
            except Exception as err:  # noqa: BLE001 - il sito mostra l'errore
                log(f"Preordini /api/menu: {err}")
                self._json({"errore": "Listino non disponibile"}, 500)
            return
        super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/preordine":
            self._json({"ok": False, "errore": "Endpoint sconosciuto"}, 404)
            return
        try:
            lunghezza = int(self.headers.get("Content-Length") or 0)
            if lunghezza <= 0 or lunghezza > MAX_BODY:
                raise ValueError("Richiesta non valida.")
            dati = json.loads(self.rfile.read(lunghezza).decode("utf-8"))
            self._json(salva_preordine(dati))
        except ValueError as err:
            self._json({"ok": False, "errore": str(err)}, 400)
        except Exception as err:  # noqa: BLE001 - la risposta deve arrivare
            log(f"Preordini /api/preordine: {err}")
            self._json({"ok": False, "errore": "Salvataggio non riuscito"}, 500)


class ServerWeb:
    """Server locale della pagina preordini, in un thread demone."""

    def __init__(self, porta: int = PORTA_DEFAULT):
        self.porta = int(porta)
        self._httpd = None
        self._thread = None

    @property
    def attivo(self) -> bool:
        return self._httpd is not None

    def avvia(self):
        if self.attivo:
            return
        prepara_cartella()
        handler = partial(_Handler, directory=str(CARTELLA))
        self._httpd = ThreadingHTTPServer(("0.0.0.0", self.porta), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        daemon=True, name="preordini-web")
        self._thread.start()
        eventi.registra(f"Server web attivo su porta {self.porta}")
        eventi.registra(f"Server web attivo su porta {self.porta}")
        log(f"Preordini: server web attivo su porta {self.porta} ({CARTELLA})")

    def ferma(self):
        if not self.attivo:
            return
        self._httpd.shutdown()
        self._httpd.server_close()
        self._httpd, self._thread = None, None
        eventi.registra("Server web fermato")
        eventi.registra("Server web fermato")
        log("Preordini: server web fermato.")