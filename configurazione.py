r"""Lettura e scrittura di talloncini_daemon.ini, thread-safe.

La URL del database arriva da C:\sagra\sagra.ini, chiave database_url:
il gestionale resta la fonte autorevole e il demone la segue a ogni avvio.
Le note di fine scontrino sono salvate come stringa unica con '\n' escapati.
I campi importo_coperto e importo_asporto servono solo come FALLBACK se la
tabella 'configurazione' del gestionale non esiste o non ha quei valori.

Persistenza: le modifiche di servizio (ultimo_id a ogni ordine) NON scrivono
il file a ogni chiamata: marciano lo stato come sporco e un thread di flush
lo scrive al massimo ogni FLUSH_INTERVALLO secondi. Le azioni dell'operatore
(save()) scrivono subito. Il compromesso e' dichiarato: in caso di crash
dentro la finestra di flush si perde al piu' FLUSH_INTERVALLO secondi di
avanzamento, e al riavvio quegli ordini vengono ristampati; in cambio il
disco non viene battuto a ogni singolo talloncino.
"""
import atexit
import configparser
import threading

from logger import log, set_attivo
from percorsi import CONFIG_FILE, SAGRA_INI

_INTESTAZIONE = "; Configurazione Talloncini Daemon - modificabile anche a mano\n"

_URL_FALLBACK = r"sqlite:///c:\sagra\database.db"

# Secondi massimi fra una modifica di servizio e la scrittura su disco.
FLUSH_INTERVALLO = 2.0

# Scheda Chiusura: quanti giorni/serate mostrare nell'elenco e quale criterio.
GIORNI_CHIUSURA_DEFAULT = 8
GIORNI_CHIUSURA_MIN = 1
GIORNI_CHIUSURA_MAX = 100
CRITERIO_CHIUSURA_DEFAULT = "serata"

_VALORI_DEFAULT = {
    "database": {"url": "", "segui_sagra_ini": "true"},
    "stampante": {"nome": "", "modalita": "driver"},
    "articoli": {"ids": "", "nomi": "", "reparto_appoggio": "reparto3"},
    "opzioni": {
        "ignora_cassa_veloce": "true",
        "intervallo_sec": "2",
        "log_attivo": "true",
        "talloncini_attivi": "true",
        "importo_coperto": "0",
        "importo_asporto": "0",
        "stampa": {"note_fine_scontrino": "", "nome_sagra": ""},
    },
    "stampa": {"note_fine_scontrino": "", "nome_sagra": ""},
    "chiusura": {
        "giorni_da_caricare": str(GIORNI_CHIUSURA_DEFAULT),
        "criterio": CRITERIO_CHIUSURA_DEFAULT,
    },
    "stato": {"ultimo_id": "0"},
}


def leggi_url_sagra_ini() -> str:
    """Estrae database_url da sagra.ini (chiave esatta, commenti ignorati)."""
    if not SAGRA_INI.exists():
        return ""
    try:
        testo = SAGRA_INI.read_text(encoding="utf-8", errors="ignore")
    except OSError as err:
        log(f"Lettura di sagra.ini non riuscita: {err}")
        return ""
    for riga in testo.splitlines():
        riga = riga.strip()
        if not riga or riga.startswith(("#", ";")) or "=" not in riga:
            continue
        chiave, valore = riga.split("=", 1)
        if chiave.strip().lower() == "database_url":
            return valore.strip().strip('"').strip("'")
    return ""


class Config:
    def __init__(self):
        self.lock = threading.RLock()
        self._flush_lock = threading.Lock()
        self._dirty = False
        self._stop = threading.Event()
        self.cp = configparser.ConfigParser()
        self.cp.read_dict(_VALORI_DEFAULT)
        if CONFIG_FILE.exists():
            self.cp.read(CONFIG_FILE, encoding="utf-8")

        if "modalita" not in self.cp["stampante"]:
            self.cp["stampante"]["modalita"] = "driver"
        for sezione, chiave, valore in (
            ("opzioni", "log_attivo", "true"),
            ("opzioni", "talloncini_attivi", "true"),
            ("opzioni", "importo_coperto", "0"),
            ("opzioni", "importo_asporto", "0"),
            ("database", "segui_sagra_ini", "true"),
        ):
            if chiave not in self.cp[sezione]:
                self.cp[sezione][chiave] = valore
        if "stampa" not in self.cp:
            self.cp.add_section("stampa")
        if "note_fine_scontrino" not in self.cp["stampa"]:
            self.cp["stampa"]["note_fine_scontrino"] = ""
        if "nome_sagra" not in self.cp["stampa"]:
            self.cp["stampa"]["nome_sagra"] = ""

        self._articoli_ids_cache = self._parse_articoli_ids()
        self._allinea_url()
        set_attivo(self.log_attivo)

        self._flusher = threading.Thread(
            target=self._flush_loop, daemon=True, name="config-flush")
        self._flusher.start()
        atexit.register(self.flush)

    # ------------------------- persistenza -------------------------
    def _scrivi(self):
        with self.lock, open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(_INTESTAZIONE)
            self.cp.write(f)

    def _flush_loop(self):
        while not self._stop.wait(FLUSH_INTERVALLO):
            self.flush()

    def flush(self):
        """Scrive su disco se c'e' qualcosa di sporco; altrimenti non fa nulla."""
        with self._flush_lock:
            if not self._dirty:
                return
            self._dirty = False
            self._scrivi()

    def save(self):
        """Scrittura immediata: per le azioni dell'operatore, non per il servizio."""
        with self._flush_lock:
            self._dirty = False
            self._scrivi()

    def chiudi(self):
        """Ferma il flusher e scarica lo stato: da chiamare allo shutdown."""
        self._stop.set()
        self.flush()

    def _parse_articoli_ids(self) -> tuple:
        raw = self.cp["articoli"]["ids"]
        return tuple(int(x) for x in raw.split(",") if x.strip().isdigit())

    def _allinea_url(self):
        url_sagra = leggi_url_sagra_ini()
        url_attuale = self.cp["database"]["url"].strip()
        if self.segui_sagra_ini and url_sagra:
            if url_attuale != url_sagra:
                self.cp["database"]["url"] = url_sagra
                self.save()
                log(f"URL database allineata a sagra.ini: {url_sagra}")
            return
        if not url_attuale:
            self.cp["database"]["url"] = url_sagra or _URL_FALLBACK
            self.save()
            log(f"URL database inizializzata: {self.cp['database']['url']}")

    # ------------------------- lettura -------------------------
    @property
    def url(self):
        with self.lock:
            return self.cp["database"]["url"]

    @property
    def segui_sagra_ini(self):
        with self.lock:
            return self.cp.getboolean("database", "segui_sagra_ini")

    @property
    def stampante(self):
        with self.lock:
            return self.cp["stampante"]["nome"]

    @property
    def modalita_stampa(self):
        with self.lock:
            return self.cp["stampante"]["modalita"]

    @property
    def log_attivo(self):
        with self.lock:
            return self.cp.getboolean("opzioni", "log_attivo")

    @property
    def talloncini_attivi(self):
        with self.lock:
            return self.cp.getboolean("opzioni", "talloncini_attivi")

    @property
    def importo_coperto(self):
        with self.lock:
            return float(self.cp["opzioni"].get("importo_coperto", "0") or 0)

    @property
    def importo_asporto(self):
        with self.lock:
            return float(self.cp["opzioni"].get("importo_asporto", "0") or 0)

    @property
    def note_stampa(self) -> str:
        with self.lock:
            return self.cp["stampa"].get("note_fine_scontrino", "").replace("\\n", "\n")
    
    @property
    def nome_sagra(self) -> str:
        """Intestazione del talloncino: vuota = nessuna riga di intestazione."""
        with self.lock:
            return self.cp["stampa"].get("nome_sagra", "").strip()

    @property
    def giorni_chiusura(self) -> int:
        """Giorni/serate da caricare nella scheda Chiusura (1-100, default 8)."""
        with self.lock:
            grezzo = self.cp["chiusura"].get("giorni_da_caricare", "")
        try:
            n = int(str(grezzo).strip())
        except ValueError:
            return GIORNI_CHIUSURA_DEFAULT
        if not GIORNI_CHIUSURA_MIN <= n <= GIORNI_CHIUSURA_MAX:
            return GIORNI_CHIUSURA_DEFAULT
        return n

    @property
    def criterio_chiusura(self) -> str:
        """'giorno' o 'serata' (default serata): l'ultima scelta dell'operatore."""
        with self.lock:
            grezzo = self.cp["chiusura"].get("criterio", "")
        grezzo = str(grezzo).strip().lower()
        return grezzo if grezzo in ("giorno", "serata") else CRITERIO_CHIUSURA_DEFAULT

    @property
    def reparto_appoggio(self):
        with self.lock:
            return self.cp["articoli"]["reparto_appoggio"]

    @property
    def articoli_ids(self):
        with self.lock:
            return self._articoli_ids_cache

    @property
    def ignora_cassa_veloce(self):
        with self.lock:
            return self.cp.getboolean("opzioni", "ignora_cassa_veloce")

    @property
    def intervallo(self):
        with self.lock:
            return self.cp.getint("opzioni", "intervallo_sec")

    def get_ultimo_id(self):
        with self.lock:
            return self.cp.getint("stato", "ultimo_id")

    # ------------------------- scrittura -------------------------
    def set_ultimo_id(self, valore):
        """Avanzamento di servizio: sporco + flush differito, non scrittura immediata."""
        with self.lock:
            self.cp["stato"]["ultimo_id"] = str(valore)
            self._dirty = True

    def set_segui_sagra_ini(self, attivo):
        with self.lock:
            self.cp["database"]["segui_sagra_ini"] = "true" if attivo else "false"

    def set_stampante(self, nome):
        with self.lock:
            self.cp["stampante"]["nome"] = nome

    def set_modalita_stampa(self, modalita):
        with self.lock:
            self.cp["stampante"]["modalita"] = modalita

    def set_log_attivo(self, attivo):
        with self.lock:
            self.cp["opzioni"]["log_attivo"] = "true" if attivo else "false"

    def set_talloncini_attivi(self, attivi):
        with self.lock:
            self.cp["opzioni"]["talloncini_attivi"] = "true" if attivi else "false"

    def set_importo_coperto(self, valore):
        with self.lock:
            self.cp["opzioni"]["importo_coperto"] = f"{float(valore):.2f}"

    def set_importo_asporto(self, valore):
        with self.lock:
            self.cp["opzioni"]["importo_asporto"] = f"{float(valore):.2f}"

    def set_note_stampa(self, testo: str):
        with self.lock:
            self.cp["stampa"]["note_fine_scontrino"] = testo.replace("\n", "\\n")

    def set_nome_sagra(self, testo: str):
        with self.lock:
            self.cp["stampa"]["nome_sagra"] = str(testo).strip()

    def set_giorni_chiusura(self, n):
        n = int(n)
        if not GIORNI_CHIUSURA_MIN <= n <= GIORNI_CHIUSURA_MAX:
            raise ValueError(
                f"giorni_da_caricare fuori intervallo "
                f"({GIORNI_CHIUSURA_MIN}-{GIORNI_CHIUSURA_MAX}): {n}")
        with self.lock:
            self.cp["chiusura"]["giorni_da_caricare"] = str(n)

    def set_criterio_chiusura(self, criterio):
        criterio = str(criterio).strip().lower()
        if criterio not in ("giorno", "serata"):
            raise ValueError(f"criterio non valido: {criterio!r}")
        with self.lock:
            self.cp["chiusura"]["criterio"] = criterio

    def set_reparto_appoggio(self, reparto):
        with self.lock:
            self.cp["articoli"]["reparto_appoggio"] = reparto

    def set_ignora_cassa_veloce(self, attivo):
        with self.lock:
            self.cp["opzioni"]["ignora_cassa_veloce"] = "true" if attivo else "false"

    def set_articoli(self, ids, nomi):
        with self.lock:
            ids_tupla = tuple(int(x) for x in ids)
            self.cp["articoli"]["ids"] = ",".join(map(str, ids_tupla))
            self.cp["articoli"]["nomi"] = ", ".join(nomi)
            self._articoli_ids_cache = ids_tupla