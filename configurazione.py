r"""Lettura e scrittura di talloncini_daemon.ini, thread-safe.

La URL del database arriva da C:\sagra\sagra.ini, chiave database_url:
il gestionale resta la fonte autorevole e il demone la segue a ogni avvio.
Lo stesso vale per l'importo del coperto, a meno di un valore forzato a mano
in talloncini_daemon.ini ([opzioni] importo_coperto).
"""

import configparser
import threading

from logger import log, set_attivo
from percorsi import CONFIG_FILE, SAGRA_INI

_INTESTAZIONE = "; Configurazione Talloncini Daemon - modificabile anche a mano\n"
_URL_FALLBACK = r"sqlite:///c:\sagra\database.db"

_VALORI_DEFAULT = {
    "database": {"url": "", "segui_sagra_ini": "true"},
    "stampante": {"nome": "", "modalita": "driver"},
    "articoli": {"ids": "", "nomi": "", "reparto_appoggio": "reparto3"},
    "opzioni": {
        "ignora_cassa_veloce": "true",
        "intervallo_sec": "2",
        "log_attivo": "true",
        "talloncini_attivi": "true",
        # vuoto = si usa l'importo del coperto letto da sagra.ini
        "importo_coperto": "",
    },
    "stato": {"ultimo_id": "0"},
}


def _in_float(testo: str) -> float:
    """'1,50', '1.50' o '€ 1,50' -> 1.5. Solleva ValueError se non e' un numero."""
    pulito = str(testo).strip().strip('"').strip("'")
    pulito = pulito.replace("€", "").replace(" ", "").replace(",", ".")
    return float(pulito)


def _leggi_sagra_ini() -> dict:
    """Coppie chiave=valore di sagra.ini (chiavi in minuscolo, prima occorrenza).

    Ignora commenti e righe vuote, tollera spazi attorno a '=' e virgolette
    nel valore. Dizionario vuoto se il file manca o non si legge.
    """
    if not SAGRA_INI.exists():
        return {}
    try:
        testo = SAGRA_INI.read_text(encoding="utf-8", errors="ignore")
    except OSError as err:
        log(f"Lettura di sagra.ini non riuscita: {err}")
        return {}
    valori: dict = {}
    for riga in testo.splitlines():
        riga = riga.strip()
        if not riga or riga.startswith(("#", ";")) or "=" not in riga:
            continue
        chiave, valore = riga.split("=", 1)
        valori.setdefault(chiave.strip().lower(),
                          valore.strip().strip('"').strip("'"))
    return valori


def leggi_url_sagra_ini() -> str:
    """Estrae database_url da sagra.ini.

    Riconosce la chiave esatta (non suffissi come database_url_backup).
    Restituisce stringa vuota se il file manca o la chiave non c'e'.
    """
    return _leggi_sagra_ini().get("database_url", "")


def leggi_importo_coperto_sagra_ini() -> float:
    """Importo unitario del coperto da sagra.ini; 0.0 se non trovato.

    Il nome esatto della chiave dipende dal gestionale, quindi si cerca la
    prima chiave che contiene 'coperto' (singolare) escludendo i flag come
    'coperti_obbligatorio'. La chiave usata finisce nel log.
    """
    for chiave, valore in _leggi_sagra_ini().items():
        if "coperto" in chiave and "obblig" not in chiave:
            try:
                importo = _in_float(valore)
            except ValueError:
                continue
            log(f"Importo coperto da sagra.ini ({chiave}): {importo:.2f}")
            return importo
    return 0.0


class Config:
    def __init__(self):
        self.lock = threading.RLock()
        self.cp = configparser.ConfigParser()
        self.cp.read_dict(_VALORI_DEFAULT)
        if CONFIG_FILE.exists():
            self.cp.read(CONFIG_FILE, encoding="utf-8")
        self._articoli_ids_cache = self._parse_articoli_ids()
        self._allinea_url()
        set_attivo(self.log_attivo)

    def _parse_articoli_ids(self) -> tuple[int, ...]:
        raw = self.cp["articoli"]["ids"]
        return tuple(int(x) for x in raw.split(",") if x.strip().isdigit())

    def _allinea_url(self):
        """sagra.ini comanda: se contiene database_url, quella vince."""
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

    def save(self):
        with self.lock, open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(_INTESTAZIONE)
            self.cp.write(f)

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

    @property
    def importo_coperto(self) -> float:
        """Importo unitario del coperto: valore forzato a mano, altrimenti sagra.ini."""
        with self.lock:
            manuale = self.cp["opzioni"]["importo_coperto"].strip()
        if manuale:
            try:
                return _in_float(manuale)
            except ValueError:
                log(f"importo_coperto non valido in configurazione: {manuale!r}")
        return leggi_importo_coperto_sagra_ini()

    def get_ultimo_id(self):
        with self.lock:
            return self.cp.getint("stato", "ultimo_id")

    def set_ultimo_id(self, valore):
        with self.lock:
            self.cp["stato"]["ultimo_id"] = str(valore)
            self.save()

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

    def set_reparto_appoggio(self, reparto):
        with self.lock:
            self.cp["articoli"]["reparto_appoggio"] = reparto

    def set_ignora_cassa_veloce(self, attivo):
        with self.lock:
            self.cp["opzioni"]["ignora_cassa_veloce"] = "true" if attivo else "false"

    def set_importo_coperto(self, importo: str):
        """Stringa vuota = torna a seguire sagra.ini."""
        with self.lock:
            self.cp["opzioni"]["importo_coperto"] = str(importo).strip()

    def set_articoli(self, ids, nomi):
        with self.lock:
            ids_tupla = tuple(int(x) for x in ids)
            self.cp["articoli"]["ids"] = ",".join(map(str, ids_tupla))
            self.cp["articoli"]["nomi"] = ", ".join(nomi)
            self._articoli_ids_cache = ids_tupla
