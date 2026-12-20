r"""Lettura e scrittura di talloncini_daemon.ini, thread-safe.

La URL del database arriva da C:\sagra\sagra.ini, chiave database_url.
Il filtro cassa nasce dalla chiave 'cassa' di sagra.ini (default), poi vive
nel nostro INI: l'operatore puo' cambiarlo o svuotarlo (vuoto = tutte le casse).
Il nome sagra vive in [stampa] nome_sagra: vuota = nessuna intestazione.
Le note di fine scontrino sono salvate come stringa unica con '\n' escapati.
Persistenza: ultimo_id e' debounced (flush ogni FLUSH_INTERVALLO); save() scrive subito.
"""
import atexit
import configparser
import threading

from logger import log, set_attivo
from percorsi import CONFIG_FILE, SAGRA_INI

_INTESTAZIONE = "; Configurazione Talloncini Daemon - modificabile anche a mano\n"
_URL_FALLBACK = r"sqlite:///c:\sagra\database.db"

FLUSH_INTERVALLO = 2.0

GIORNI_CHIUSURA_DEFAULT = 8
GIORNI_CHIUSURA_MIN = 1
GIORNI_CHIUSURA_MAX = 100
CRITERIO_CHIUSURA_DEFAULT = "serata"

EXTRA_SEZIONE = "Extra"
EXTRA_CHIAVE = "funzioni"
_EXTRA_ON = {"on", "true", "1", "si", "sì", "yes"}
_EXTRA_OFF = {"off", "false", "0", "no", ""}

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
    },
    "stampa": {"note_fine_scontrino": "", "nome_sagra": ""},
    "chiusura": {
        "giorni_da_caricare": str(GIORNI_CHIUSURA_DEFAULT),
        "criterio": CRITERIO_CHIUSURA_DEFAULT,
    },
    "preordini": {"prefunz": "off", "import_auto": "off", "import_intervallo_sec": "60"},
    "stato": {"ultimo_id": "0"},
}


def _leggi_chiave_sagra_ini(chiave: str) -> str:
    """Valore di una chiave di sagra.ini (commenti ignorati), o stringa vuota."""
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
        k, v = riga.split("=", 1)
        if k.strip().lower() == chiave:
            return v.strip().strip('"').strip("'")
    return ""


def leggi_url_sagra_ini() -> str:
    return _leggi_chiave_sagra_ini("database_url")


def leggi_cassa_sagra_ini() -> str:
    """La cassa di questa postazione, come la dichiara il gestionale."""
    return _leggi_chiave_sagra_ini("cassa")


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
        # Filtro cassa: al primo avvio si semina da sagra.ini; dopo, quello
        # che c'e' nel nostro INI vince (anche se vuoto = tutte le casse).
        if "cassa_filtro" not in self.cp["opzioni"]:
            self.cp["opzioni"]["cassa_filtro"] = leggi_cassa_sagra_ini()
        self._prepara_extra()
        self._articoli_ids_cache = self._parse_articoli_ids()
        self._allinea_url()
        if CONFIG_FILE.exists():
            testo = CONFIG_FILE.read_text(encoding="utf-8", errors="ignore")
            if "[preordini]" not in testo:
                if "preordini" not in self.cp:
                    self.cp.add_section("preordini")
                for chiave, valore in (("prefunz", "off"),
                                       ("import_auto", "off"),
                                       ("import_intervallo_sec", "60")):
                    if chiave not in self.cp["preordini"]:
                        self.cp["preordini"][chiave] = valore
                self._dirty = True

    # ------------------------- funzioni extra -------------------------
    def _sezioni_extra(self) -> list:
        """Le sezioni [Extra] del file, a prescindere da maiuscole e minuscole."""
        return [n for n in self.cp.sections() if n.strip().lower() == "extra"]

    def _valore_extra(self) -> str:
        """Valore grezzo di 'funzioni' (commenti in coda esclusi), in minuscolo."""
        for nome in self._sezioni_extra():
            grezzo = self.cp[nome].get(EXTRA_CHIAVE, None)
            if grezzo is not None:
                pulito = str(grezzo).split(";")[0].split("#")[0]
                return pulito.strip().strip("\"'").lower()
        return ""

    def _prepara_extra(self) -> None:
        """Rende l'opzione visibile nel file (off) senza mai toccare un valore scelto."""
        if not self._sezioni_extra():
            self.cp.add_section(EXTRA_SEZIONE)
        nome = self._sezioni_extra()[0]
        if EXTRA_CHIAVE not in self.cp[nome]:
            self.cp[nome][EXTRA_CHIAVE] = "off"
            self._dirty = True  # lo scrive il prossimo flush
        valore = self._valore_extra()
        if valore not in _EXTRA_ON and valore not in _EXTRA_OFF:
            log(f"[{nome}] {EXTRA_CHIAVE} = {valore!r} non riconosciuto: "
                "uso off (valori ammessi: on, off)")

    @property
    def funzioni_extra(self) -> bool:
        """True solo con [Extra] funzioni = on nel file ini (letto all'avvio)."""
        with self.lock:
            return self._valore_extra() in _EXTRA_ON

    # ------------------------- persistenza -------------------------
    def _scrivi(self):
        with self.lock, open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(_INTESTAZIONE)
            self.cp.write(f)

    def _flush_loop(self):
        while not self._stop.wait(FLUSH_INTERVALLO):
            self.flush()

    def flush(self):
        with self._flush_lock:
            if not self._dirty:
                return
            self._dirty = False
            self._scrivi()

    def save(self):
        with self._flush_lock:
            self._dirty = False
            self._scrivi()

    def chiudi(self):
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
    def nome_sagra(self) -> str:
        """Intestazione del talloncino: vuota = nessuna riga di intestazione."""
        with self.lock:
            return self.cp["stampa"].get("nome_sagra", "").strip()

    @property
    def cassa_filtro(self) -> str:
        """Nome cassa da stampare; stringa vuota = tutte le casse."""
        with self.lock:
            return self.cp["opzioni"].get("cassa_filtro", "").strip()

    @property
    def note_stampa(self) -> str:
        with self.lock:
            return self.cp["stampa"].get("note_fine_scontrino", "").replace("\\n", "\n")

    @property
    def giorni_chiusura(self) -> int:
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

    def set_nome_sagra(self, testo: str):
        with self.lock:
            self.cp["stampa"]["nome_sagra"] = str(testo).strip()

    def set_cassa_filtro(self, valore):
        with self.lock:
            self.cp["opzioni"]["cassa_filtro"] = str(valore).strip()

    def set_note_stampa(self, testo: str):
        with self.lock:
            self.cp["stampa"]["note_fine_scontrino"] = testo.replace("\n", "\\n")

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

    # ------------------------- preordini web -------------------------
    @property
    def preordini_attivi(self) -> bool:
        """[preordini] prefunz: on/true/si/1 accende la scheda."""
        with self.lock:
            grezzo = self.cp["preordini"].get("prefunz", "off")
        return str(grezzo).strip().lower() in ("on", "true", "si", "1")

    def set_preordini_attivi(self, attivo):
        with self.lock:
            self.cp["preordini"]["prefunz"] = "on" if attivo else "off"

    # --------------------- preordini: import automatico ---------------------
    @property
    def preordini_import_auto(self) -> bool:
        """[preordini] import_auto: on/true/si/1 avvia l'import periodico."""
        with self.lock:
            grezzo = self.cp["preordini"].get("import_auto", "off")
        return str(grezzo).strip().lower() in ("on", "true", "si", "1")

    @property
    def preordini_import_intervallo(self) -> int:
        """Secondi tra un import automatico e l'altro (10-3600)."""
        with self.lock:
            grezzo = self.cp["preordini"].get("import_intervallo_sec", "60")
        try:
            n = int(str(grezzo).strip())
        except ValueError:
            return 60
        return max(10, min(3600, n))

    def set_preordini_import_auto(self, attivo):
        with self.lock:
            self.cp["preordini"]["import_auto"] = "on" if attivo else "off"

    def set_preordini_import_intervallo(self, n):
        n = max(10, min(3600, int(n)))
        with self.lock:
            self.cp["preordini"]["import_intervallo_sec"] = str(n)
