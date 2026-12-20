"""Accesso al database di Gestione Stand Gastronomico (SQLite o PostgreSQL).

Connessione condivisa fra worker, GUI e thread di chiusura/ristampa: query()
ed esegui() sono serializzate da un lock. Gli identificatori vanno citati
perche' PostgreSQL piega a minuscolo quelli non quotati (colonna
"totalePagato"). Le colonne si leggono dal motore con SELECT ... LIMIT 0 e
cursor.description: e' il nome che la query risolve davvero.

SICUREZZA DELLE QUERY - tre regole, valide per tutto il progetto:

1. IDENTIFICATORI (tabelle, colonne): non si parametrizzano in SQL, quindi
   arrivano SOLO dall'introspezione dello schema (_tabelle, _colonne,
   trova_tabella_righe) e passano sempre da quot(), che raddoppia le virgolette
   interne. Un nome che non esiste nello schema non viene mai concatenato:
   colonna_copia() e col() risolvono contro la mappa delle colonne reali.
   Nessun testo scritto dall'operatore finisce nel SQL come identificatore:
   l'unico percorso che lo permetteva (reparto di appoggio letto dall'INI)
   passa da colonna_copia(), che valida sullo schema e solleva LookupError.

2. VALORI: sempre segnaposto '?' e tupla di parametri, mai f-string. Vale per
   id ordine, progressivi, pattern LIKE, liste di id (la lista dei '?' si
   costruisce dalla QUANTITA' degli elementi, non dal loro valore).

3. PERCENTUALI E PUNTI INTERROGATIVI NEL TESTO: su PostgreSQL i parametri
   diventano '%s', quindi con parametri attivi un '%' letterale nel testo
   verrebbe interpretato come interpolazione: i pattern LIKE viaggiano come
   VALORI ('2026-10-31%'), mai scritti nel SQL. Per la stessa ragione il testo
   delle query non deve contenere '?' letterali dentro stringhe SQL: la
   conversione '?' -> '%s' e' testuale e non distingue i literal.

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
import time

from logger import log

# Una query piu' lenta di cosi' (o che resta in coda sul lock piu' di cosi')
# lascia una riga "[prestazioni]" nel diario: serve a trovare i colli di bottiglia.
SOGLIA_LENTA_MS = 500
SOGLIA_ATTESA_MS = 1000

# Secondi massimi per aprire la connessione a PostgreSQL. Senza limite un server
# spento o irraggiungibile blocca l'avvio per il timeout di rete di Windows
# (decine di secondi) con la finestra ancora invisibile.
PG_CONNECT_TIMEOUT = 5

# Connessione di sola lettura SQLite (riepiloghi): tabelle temporanee in RAM,
# cache pagine piu' grande (64 MB) e mappatura in memoria del file (256 MB).
# Sono impostazioni della sola connessione: non modificano il file del gestionale.
SQLITE_PRAGMA_LETTURA = (
    "PRAGMA query_only = ON",
    "PRAGMA temp_store = MEMORY",
    "PRAGMA cache_size = -65536",
    "PRAGMA mmap_size = 268435456",
)

# Tabelle dei movimenti, in ordine figlio -> padre: cosi' le chiavi esterne
# non bloccano la cancellazione neanche se il database le applica.
# Sono costanti del programma, non input: l'ordine e' la difesa contro i vincoli.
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

def _decodifica_pwd(testo: str) -> str:
    """Valore della colonna pwd -> stringa in chiaro.

    GSG salva la password in esadecimale (es. 706c75746172636f = plutarco).
    Se il testo e' hex valido lo decodifichiamo; se non lo e' (lunghezza
    dispari, caratteri non hex, byte non utf-8) lo trattiamo come stringa in
    chiaro: cosi' un impianto che salva la pwd in chiaro resta confrontabile.
    """
    pulito = testo.replace(" ", "")
    if (pulito and len(pulito) % 2 == 0
            and all(c in "0123456789abcdefABCDEF" for c in pulito)):
        try:
            return bytes.fromhex(pulito).decode("utf-8")
        except UnicodeDecodeError:
            return testo
    return testo

class DB:
    """Stessa interfaccia query()/esegui() per entrambi i backend."""

    def __init__(self, url: str, log_connessione: bool = True,
                 sola_lettura: bool = False):
        self.url = url
        self.sola_lettura = sola_lettura
        self._lock = threading.Lock()
        self._cache_colonne = {}
        self._cache_tabelle = None
        # registro opzionale dei tempi delle query di UN thread (misura tempi)
        self._registro = None
        self._registro_thread = None
        if url.startswith("sqlite"):
            self.percorso = url.replace("sqlite:///", "").split("?")[0]
            self.conn = sqlite3.connect(self.percorso, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.backend = "sqlite"
            if sola_lettura:
                for pragma in SQLITE_PRAGMA_LETTURA:
                    self.conn.execute(pragma)
        else:
            import psycopg2
            import psycopg2.extras
            self.percorso = url.split("@")[-1] if "@" in url else url
            parametri = {}
            if "connect_timeout" not in url:
                parametri["connect_timeout"] = PG_CONNECT_TIMEOUT
            if sola_lettura:
                # il server rifiuta qualunque scrittura su questa connessione
                parametri["options"] = "-c default_transaction_read_only=on"
            self.conn = psycopg2.connect(url, **parametri)
            self.conn.autocommit = True
            self.dict_cursor = psycopg2.extras.RealDictCursor
            self.backend = "postgres"
        if log_connessione:
            # la URL puo' contenere credenziali: il diario e' locale, ma e'
            # bene sapere che questa riga le riporta quando il backend e' PG
            log(f"Connesso al database: {url} [{self.backend}]")

    def query(self, sql, params=()):
        """Lettura parametrizzata.

        Il testo SQL puo' contenere identificatori quotati (da quot()) e
        segnaposto '?'; i valori stanno in params. Nessuna concatenazione di
        dati esterni: vedi le tre regole in testa al modulo.
        """
        t_richiesta = time.perf_counter()
        with self._lock:
            t_inizio = time.perf_counter()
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
                self._segnala_lentezza(sql, t_richiesta, t_inizio)

    def avvia_registro(self) -> None:
        """Registra i tempi di OGNI query eseguita dal thread che chiama.

        Serve alla misura dei tempi: le query degli altri thread (worker di
        stampa incluso) non finiscono nel registro e la soglia del diario non
        cambia per nessuno.
        """
        self._registro = []
        self._registro_thread = threading.get_ident()

    def ferma_registro(self) -> list:
        """Chiude il registro e ritorna [(durata_ms, attesa_ms, testo_sql), ...]."""
        registro, self._registro = self._registro or [], None
        self._registro_thread = None
        return registro

    def _segnala_lentezza(self, sql, t_richiesta, t_inizio):
        """Registro (se attivo) e diario per le query lente o rimaste in coda.

        Nel testo ci sono solo identificatori e segnaposto, mai i valori.
        """
        adesso = time.perf_counter()
        attesa = (t_inizio - t_richiesta) * 1000
        durata = (adesso - t_inizio) * 1000
        testo = " ".join(str(sql).split())
        registro = self._registro
        if registro is not None and threading.get_ident() == self._registro_thread:
            registro.append((durata, attesa, testo))
        if durata >= SOGLIA_LENTA_MS or attesa >= SOGLIA_ATTESA_MS:
            log(f"[prestazioni] query {durata:.0f} ms "
                f"(attesa lock {attesa:.0f} ms): {testo[:90]}")

    def esegui(self, sql, params=()) -> int:
        """Istruzione di scrittura; su SQLite effettua anche la commit.

        Stesse regole di query(): identificatori quotati, valori parametrizzati.
        """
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
        """Quota un identificatore per entrambi i motori.

        Le virgolette interne vengono raddoppiate: e' la regola SQL standard,
        quindi un nome con caratteri strani resta un identificatore e non puo'
        chiudere la citazione per iniettare testo.
        """
        return '"' + str(nome).replace('"', '""') + '"'

    def _colonne(self, tabella):
        """Colonne reali di una tabella, lette dal motore (nessuna riga letta).

        SELECT ... LIMIT 0 non restituisce dati: serve solo cursor.description.
        Il nome tabella e' quotato; se la tabella non esiste si ritorna [].
        """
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
        """Nomi delle tabelle visibili, dal catalogo del motore (non da input)."""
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
        """Mappa nome_minuscolo -> nome_reale: la fonte degli identificatori."""
        return {c.lower(): c for c in self._colonne(tabella)}

    def col(self, tabella: str, nome: str) -> str:
        """Identificatore quotato di una colonna, risolto sullo schema.

        Se la colonna non esiste si quota il nome richiesto: la query fallira'
        con un errore del motore, che e' il comportamento voluto (meglio un
        errore esplicito che una colonna sbagliata silently usata).
        """
        reali = self.colonne_reali(tabella)
        return self.quot(reali.get(nome.lower(), nome))

    def colonna_copia(self, reparto: str) -> str:
        """Identificatore quotato della colonna 'copia_<reparto>', validata.

        Il suffisso puo' arrivare anche dal file di configurazione, che e'
        modificabile a mano: NON viene mai concatenato nel SQL senza prima
        verificare che la colonna esista nel listino. Se non esiste,
        LookupError: chi chiama la traduce in un messaggio per l'operatore.
        """
        reali = self.colonne_reali("articoli")
        voluto = f"copia_{reparto}".lower()
        if voluto not in reali:
            raise LookupError(f"reparto '{reparto}' non presente nel listino")
        return self.quot(reali[voluto])

    def _nome_tabella(self, voluto: str):
        """Nome reale di una tabella cercata per nome logico, o None."""
        for t in self._tabelle():
            if t.lower() == voluto:
                return t
        return None

    def giorno_sql(self, tabella: str = "ordini", alias: str = "o",
                   preferenza=("data", "serata")) -> str:
        """Espressione SQL della giornata (YYYY-MM-DD) di un ordine.

        L'identificatore della colonna arriva dallo schema; il CAST a TEXT e
        la sottostringa sono identici su SQLite e PostgreSQL.
        """
        reali = self.colonne_reali(tabella)
        for nome in preferenza:
            if nome in reali:
                return f"SUBSTR(CAST({alias}.{self.quot(reali[nome])} AS TEXT), 1, 10)"
        return "'Sconosciuta'"

    def reparti_disponibili(self):
        """Reparti dedotti dalle colonne 'copia_*' del listino (solo schema)."""
        reparti = [c[len("copia_"):] for c in self._colonne("articoli")
                   if c.lower().startswith("copia_")]
        log(f"Reparti letti dal listino: {reparti}")
        return reparti

    def trova_tabella_righe(self, logga: bool = True):
        """Individua la tabella delle righe e la mappa delle sue colonne.

        Tutti i nomi restituiti vengono dal catalogo: sono questi, e solo
        questi, gli identificatori che worker e chiusure inseriscono nel SQL.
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

    # ----------------------------- backup -----------------------------
    def backup_sqlite_su(self, percorso: str) -> bool:
        """Snapshot online e coerente del database SQLite (backup API).

        La copia avviene sotto il lock delle query: e' coerente anche se la
        cassa sta scrivendo, a differenza di un copia-e-incolla del file.
        """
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
    def pwd_amministratore(self):
        """Password amministratore di GSG, decodificata; None se non recuperabile.

        Ritorna None se la tabella/colonna manca o la lettura fallisce (in quel
        caso chi chiama salta la verifica); ritorna stringa vuota se GSG non ha
        impostato una password; altrimenti la password in chiaro.
        """
        reali = self.colonne_reali("configurazione")
        if "pwd" not in reali:
            log("Verifica password saltata: colonna 'pwd' non presente in "
                "'configurazione'.")
            return None
        col = self.quot(reali["pwd"])
        try:
            righe = self.query(f"SELECT {col} AS pwd FROM configurazione LIMIT 1")
        except Exception as err:  # noqa: BLE001 - non si blocca la pulizia
            log(f"Lettura password amministratore non riuscita: {err}")
            return None
        if not righe:
            return None
        grezzo = righe[0]["pwd"]
        testo = str(grezzo).strip() if grezzo is not None else ""
        if not testo:
            log("Password amministratore non impostata: pulizia senza richiesta.")
            return ""
        return _decodifica_pwd(testo)

    def _azzera_progressivo(self, nome: str) -> bool:
        """Azzera il contatore della tabella, per ciascun motore.

        SQLite: il nome tabella e' un VALORE in sqlite_sequence, quindi viaggia
        parametrizzato. PostgreSQL: il nome della sequence si risolve con
        pg_get_serial_sequence (argomenti parametrizzati e castati) e si passa
        a setval come regclass, mai concatenato nel testo.
        """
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
                "SELECT pg_get_serial_sequence(?::text, ?::text) AS seq",
                (nome, id_col))[0]
            seq = riga["seq"]
            if not seq:
                return False
            self.esegui("SELECT setval(?::regclass, 1, false)", (seq,))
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
        Il nome tabella viene dal catalogo ed e' quotato: nessun input nel SQL.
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

        Le tabelle cancellate sono SOLO quelle delle due costanti in testa al
        modulo, incrociate con il catalogo: un nome non previsto non puo'
        finire nella DELETE nemmeno per errore di chiamata.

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