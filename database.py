"""Accesso al database di Gestione Stand Gastronomico (SQLite o PostgreSQL).

La connessione e' condivisa fra worker, GUI e thread di chiusura/ristampa:
query() e' serializzata da un lock perche' sqlite3 e psycopg2 non garantiscono
l'uso concorrente dello stesso cursore.
"""
import sqlite3
import threading

from logger import log


class DB:
    """Stessa interfaccia query() per entrambi i backend."""

    def __init__(self, url: str, log_connessione: bool = True):
        self.url = url
        self._lock = threading.Lock()
        if url.startswith("sqlite"):
            path = url.replace("sqlite:///", "").split("?")[0]
            self.conn = sqlite3.connect(path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.backend = "sqlite"
        else:
            import psycopg2
            import psycopg2.extras
            self.conn = psycopg2.connect(url)
            self.conn.autocommit = True
            self.dict_cursor = psycopg2.extras.RealDictCursor
            self.backend = "postgres"
        if log_connessione:
            log(f"Connesso al database: {url} [{self.backend}]")

    def query(self, sql, params=()):
        with self._lock:
            if self.backend == "postgres":
                sql = sql.replace("?", "%s")
                cur = self.conn.cursor(cursor_factory=self.dict_cursor)
            else:
                cur = self.conn.cursor()
            cur.execute(sql, params)
            return cur.fetchall()

    def close(self):
        """Chiusura best-effort: una connessione gia' chiusa non e' un errore."""
        try:
            self.conn.close()
        except Exception as err:  # noqa: BLE001 - chiusura best-effort
            log(f"Chiusura connessione non riuscita (ignorabile): {err}")

    def _colonne(self, tabella):
        if self.backend == "sqlite":
            return [c["name"] for c in self.query(f"PRAGMA table_info({tabella})")]
        return [c["column_name"] for c in self.query(
            "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
            (tabella,))]

    def _tabelle(self):
        if self.backend == "sqlite":
            return [t["name"] for t in self.query(
                "SELECT name FROM sqlite_master WHERE type='table'")]
        return [t["table_name"] for t in self.query(
            "SELECT DISTINCT table_name FROM information_schema.columns")]

    def reparti_disponibili(self):
        """Legge i reparti dalle colonne copia_* della tabella articoli."""
        reparti = [c[len("copia_"):] for c in self._colonne("articoli")
                   if c.lower().startswith("copia_")]
        log(f"Reparti letti dal listino: {reparti}")
        return reparti

    def trova_tabella_righe(self, logga: bool = True):
        """Auto-rileva la tabella righe ordine (FK id_ordine + colonna quantita).

        La tabella canonica 'righe' ha la precedenza: l'ordine restituito da
        _tabelle() e' arbitrario e altre tabelle di dettaglio (righe_articoli,
        righe_sconti...) potrebbero soddisfare i criteri in modo spurio.
        """
        tabelle = self._tabelle()
        tabelle.sort(key=lambda t: (t.lower() != "righe", t.lower()))
        for tab in tabelle:
            if "sconto" in tab.lower():
                continue
            cols = self._colonne(tab)
            low = [c.lower() for c in cols]
            if "id_ordine" not in low or not any("quantita" in c for c in low):
                continue
            mappa = {
                "ord":  next(c for c in cols if c.lower() == "id_ordine"),
                "qta":  next(c for c in cols if "quantita" in c.lower()),
                "desc": next((c for c in cols if "descrizione" in c.lower()), None),
                "base": next((c for c in cols if "descrizionebase" in c.lower()), None),
                "art":  next((c for c in cols if "id_articolo" in c.lower()), None),
            }
            if logga:
                log(f"AUTO-RILEVAMENTO: tabella righe = {tab}, colonne = {cols}, "
                    f"mappa = {mappa}")
            return tab, mappa
        return None, None