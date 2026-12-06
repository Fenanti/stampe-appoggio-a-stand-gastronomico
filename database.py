"""Accesso al database di Gestione Stand Gastronomico (SQLite o PostgreSQL).

Connessione condivisa fra worker, GUI e thread di chiusura/ristampa: query()
ed esegui() sono serializzate da un lock. Gli identificatori vanno citati
perche' PostgreSQL piega a minuscolo quelli non quotati (colonna
"totalePagato"). Le colonne si leggono dal motore con SELECT ... LIMIT 0 e
cursor.description: e' il nome che la query risolve davvero.

Manutenzione:
  - pulisci_sospesi(): svuota la tabella sospesi e azzera il progressivo;
  - pulisci_movimenti(): cancella i movimenti (ordini e tabelle figlie,
    sospesi, totali per serata) e azzera i progressivi; con
    includi_anagrafiche=True cancella anche articoli, tipologie e metodi di
    pagamento, lasciando la cassa senza listino fino al prossimo import;
  - backup_sqlite_su(): snapshot online e coerente del database SQLite.
"""
import sqlite3
import threading

from logger import log

# Tabelle dei movimenti, in ordine figlio -> padre: cosi' le chiavi esterne
# non bloccano la cancellazione neanche se il database le applica.
TABELLE_MOVIMENTO = (
    "righe_ingredienti",
    "righe_articoli",
    "righe",
    "sospesi",
    "venduto_per_serata",
    "legame_serata_ordini",
    "ordini",
)

# Anagrafiche: dati di listino, non movimenti. Vanno toccate solo su richiesta
# esplicita, perche' senza di queste la cassa non ha prodotti da vendere.
TABELLE_ANAGRAFICHE = (
    "articoli",
    "tipologie",
    "tipo_pagamenti",
)


class DB:
    """Stessa interfaccia query()/esegui() per entrambi i backend."""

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
                # attiverebbe l'interpolazione dei '%' presenti nel testo SQL
                if params:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)
                return cur.fetchall()
            finally:
                cur.close()

    def esegui(self, sql, params=()) -> int:
        """Istruzione di scrittura; su SQLite effettua anche la commit."""
        with self._lock:
            if self.backend == "postgres":
                sql = sql.replace("?", "%s")
                cur = self.conn.cursor()
            else:
                cur = self.conn.cursor()
            try:
                if params:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)
                if self.backend == "sqlite":
                    self.conn.commit()
                return cur.rowcount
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

    def _nome_tabella(self, voluto: str):
        for t in self._tabelle():
            if t.lower() == voluto:
                return t
        return None

    def giorno_sql(self, tabella: str = "ordini", alias: str = "o",
                   preferenza=("data", "serata")) -> str:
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

    # ----------------------------- backup -----------------------------
    def backup_sqlite_su(self, percorso: str) -> bool:
        """Snapshot online e coerente del database SQLite (backup API)."""
        if self.backend != "sqlite":
            return False
        dst = sqlite3.connect(percorso)
        try:
            with self._lock:
                self.conn.backup(dst)
            log(f"Backup del database creato in: {percorso}")
            return True
        except Exception as err:  # noqa: BLE001 - si riporta l'esito
            log(f"Backup del database non riuscito: {err}")
            return False
        finally:
            dst.close()

    # ------------------------- manutenzione -------------------------
    def _azzera_progressivo(self, nome: str) -> bool:
        if self.backend == "sqlite":
            # con AUTOINCREMENT il contatore vive in sqlite_sequence
            try:
                self.esegui(
                    "UPDATE sqlite_sequence SET seq = 0 WHERE name = ?", (nome,))
                return True
            except Exception as err:  # noqa: BLE001 - si riporta l'esito
                log(f"Azzeramento progressivo di {nome} non riuscito: {err}")
                return False
        reali = self.colonne_reali(nome)
        id_col = reali.get("id")
        if not id_col:
            return False
        try:
            riga = self.query(
                "SELECT pg_get_serial_sequence(?, ?) AS seq", (nome, id_col))[0]
            seq = riga["seq"]
            if not seq:
                return False
            self.esegui("SELECT setval(?, 1, false)", (seq,))
            return True
        except Exception as err:  # noqa: BLE001 - si riporta l'esito
            log(f"Azzeramento progressivo di {nome} non riuscito: {err}")
            return False

    def conteggio_sospesi(self):
        """Numero di ordini sospesi; None se la tabella non esiste."""
        nome = self._nome_tabella("sospesi")
        if nome is None:
            return None
        try:
            return int(self.query(
                f"SELECT COUNT(*) AS n FROM {self.quot(nome)}")[0]["n"])
        except Exception as err:  # noqa: BLE001 - la GUI mostra il messaggio
            log(f"Lettura ordini sospesi non riuscita: {err}")
            return None

    def pulisci_sospesi(self) -> tuple:
        """Svuota la tabella sospesi e azzera il progressivo.

        Ritorna (righe_eliminate, progressivo_azzerato). Solleva LookupError
        se la tabella non esiste: chi chiama lo traduce in un messaggio.
        """
        nome = self._nome_tabella("sospesi")
        if nome is None:
            raise LookupError("tabella 'sospesi' non presente nel database")
        contati = self.conteggio_sospesi() or 0
        self.esegui(f"DELETE FROM {self.quot(nome)}")
        azzerato = self._azzera_progressivo(nome)
        log(f"Pulizia sospesi: eliminati {contati} ordini, "
            f"progressivo azzerato={azzerato}")
        return contati, azzerato

    def pulisci_movimenti(self, includi_anagrafiche: bool = False) -> list:
        """Cancella i movimenti e azzera i progressivi.

        Elimina, nell'ordine figlio -> padre, le righe di: righe_ingredienti,
        righe_articoli, righe, sospesi, venduto_per_serata,
        legame_serata_ordini, ordini (solo le tabelle che esistono).

        Con includi_anagrafiche=True cancella anche articoli, tipologie e
        tipo_pagamenti: il database resta senza listino e senza metodi di
        pagamento, e vanno reimportati dal gestionale prima di riaprire la
        cassa. E' l'opzione da usare solo su un database di prova.

        Non tocca mai: configurazione, stati e le tabelle di sistema.

        Ritorna [(tabella, righe_eliminate), ...] per il messaggio all'utente.
        """
        volute = list(TABELLE_MOVIMENTO)
        if includi_anagrafiche:
            volute.extend(TABELLE_ANAGRAFICHE)
        presenti = {t.lower(): t for t in self._tabelle()}
        esiti = []
        for voluto in volute:
            nome = presenti.get(voluto)
            if nome is None:
                continue
            try:
                contati = int(self.query(
                    f"SELECT COUNT(*) AS n FROM {self.quot(nome)}")[0]["n"])
            except Exception:  # noqa: BLE001 - tabella illeggibile: zero
                contati = 0
            self.esegui(f"DELETE FROM {self.quot(nome)}")
            self._azzera_progressivo(nome)
            esiti.append((nome, contati))
        log(f"Pulizia movimenti completata (anagrafiche="
            f"{'si' if includi_anagrafiche else 'no'}): {esiti}")
        return esiti