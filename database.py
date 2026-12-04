"""Accesso al database di Gestione Stand Gastronomico (SQLite o PostgreSQL).

Connessione condivisa fra worker, GUI e thread di chiusura/ristampa: query()
e' serializzata da un lock.

Due regole che tengono i due backend equivalenti:
  1. gli identificatori si citano sempre, perche' PostgreSQL piega a minuscolo
     quelli non quotati e il gestionale ha colonne mixed-case (totalePagato);
  2. le colonne si leggono dal motore con SELECT ... LIMIT 0 e cursor.description,
     non da information_schema/PRAGMA: cosi' il nome e' quello che la query
     risolve davvero, con lo schema e le maiuscole giuste.
"""
import sqlite3
import threading

from logger import log


class DB:
    """Stessa interfaccia query() per entrambi i backend."""

    def __init__(self, url: str, log_connessione: bool = True):
        self.url = url
        self._lock = threading.Lock()
        self._cache_colonne = {}
        self._cache_tabelle = None
        if url.startswith("sqlite"):
            self.percorso = url.replace("sqlite:///", "").split("?")[0]
            self.conn = sqlite3.connect(self.percorso, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.backend = "sqlite"
        else:
            import psycopg2
            import psycopg2.extras
            self.percorso = url.split("@")[-1] if "@" in url else url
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
            try:
                # senza parametri non si passa una tupla vuota a psycopg2:
                #attiverebbe l'interpolazione dei '%' presenti nel testo SQL
                if params:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)
                return cur.fetchall()
            finally:
                cur.close()

    def close(self):
        try:
            self.conn.close()
        except Exception as err:  # noqa: BLE001 - chiusura best-effort
            log(f"Chiusura connessione non riuscita (ignorabile): {err}")

    @staticmethod
    def quot(nome: str) -> str:
        return '"' + str(nome).replace('"', '""') + '"'

    def _colonne(self, tabella):
        """Nomi colonna esatti, come li risolve il motore sulla tabella reale."""
        if tabella in self._cache_colonne:
            return self._cache_colonne[tabella]
        cols = []
        with self._lock:
            cur = self.conn.cursor()
            try:
                cur.execute(f"SELECT * FROM {self.quot(tabella)} LIMIT 0")
                cols = [d[0] for d in (cur.description or [])]
            except Exception:  # noqa: BLE001 - tabella assente: nessuna colonna
                cols = []
            finally:
                cur.close()
        self._cache_colonne[tabella] = cols
        return cols

    def _tabelle(self):
        if self._cache_tabelle is None:
            if self.backend == "sqlite":
                self._cache_tabelle = [t["name"] for t in self.query(
                    "SELECT name FROM sqlite_master WHERE type='table'")]
            else:
                self._cache_tabelle = [t["tablename"] for t in self.query(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = ANY (current_schemas(true))")]
        return list(self._cache_tabelle)

    def colonne_reali(self, tabella: str) -> dict:
        return {c.lower(): c for c in self._colonne(tabella)}

    def col(self, tabella: str, nome: str) -> str:
        reali = self.colonne_reali(tabella)
        return self.quot(reali.get(nome.lower(), nome))

    def giorno_sql(self, tabella: str = "ordini", alias: str = "o",
                   preferenza=("data", "serata")) -> str:
        """Espressione SQL del giorno reale, normalizzata a AAAA-MM-GG.

        SUBSTR sui primi 10 caratteri funziona con colonne DATE, TIMESTAMP o
        TEXT su entrambi i backend. 'data' e' il giorno reale dell'ordine,
        'serata' la sessione di cassa che puo' accorpare piu' giornate.
        """
        reali = self.colonne_reali(tabella)
        for nome in preferenza:
            if nome in reali:
                return f"SUBSTR(CAST({alias}.{self.quot(reali[nome])} AS TEXT), 1, 10)"
        return "'Sconosciuta'"

    def reparti_disponibili(self):
        reparti = [c[len("copia_"):] for c in self._colonne("articoli")
                   if c.lower().startswith("copia_")]
        log(f"Reparti letti dal listino: {reparti}")
        return reparti

    def trova_tabella_righe(self, logga: bool = True):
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