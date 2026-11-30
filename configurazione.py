"""Lettura e scrittura di talloncini_daemon.ini, thread-safe."""
import configparser
import threading

from logger import set_attivo
from percorsi import CONFIG_FILE, SAGRA_INI

_INTESTAZIONE = "; Configurazione Talloncini Daemon - modificabile anche a mano\n"

_VALORI_DEFAULT = {
    "database": {"url": ""},
    "stampante": {"nome": "", "modalita": "driver"},
    "articoli": {"ids": "", "nomi": "", "reparto_appoggio": "reparto3"},
    "opzioni": {
        "ignora_cassa_veloce": "true",
        "intervallo_sec": "2",
        "log_attivo": "true",
        "talloncini_attivi": "true",
    },
    "stato": {"ultimo_id": "0"},
}


def leggi_url_sagra_ini() -> str:
    """Al primo avvio eredita la URL del database da sagra.ini."""
    if SAGRA_INI.exists():
        for riga in SAGRA_INI.read_text(encoding="utf-8", errors="ignore").splitlines():
            if riga.strip().startswith("database_url"):
                return riga.split("=", 1)[1].strip()
    return r"sqlite:///c:\sagra\database.db"


class Config:
    def __init__(self):
        self.lock = threading.Lock()
        self.cp = configparser.ConfigParser()
        self.cp.read_dict(_VALORI_DEFAULT)
        if CONFIG_FILE.exists():
            self.cp.read(CONFIG_FILE, encoding="utf-8")
        if not self.cp.get("database", "url"):
            self.cp["database"]["url"] = leggi_url_sagra_ini()
            self.save()
        # Difesa: INI vecchi scritti prima dell'introduzione di queste chiavi
        if "modalita" not in self.cp["stampante"]:
            self.cp["stampante"]["modalita"] = "driver"
        if "log_attivo" not in self.cp["opzioni"]:
            self.cp["opzioni"]["log_attivo"] = "true"
        if "talloncini_attivi" not in self.cp["opzioni"]:
            self.cp["opzioni"]["talloncini_attivi"] = "true"
        set_attivo(self.log_attivo)

    def save(self):
        with self.lock, open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(_INTESTAZIONE)
            self.cp.write(f)

    @property
    def url(self):
        return self.cp["database"]["url"]

    @property
    def stampante(self):
        return self.cp["stampante"]["nome"]

    @property
    def modalita_stampa(self):
        return self.cp["stampante"]["modalita"]

    @property
    def log_attivo(self):
        return self.cp.getboolean("opzioni", "log_attivo")

    @property
    def talloncini_attivi(self):
        return self.cp.getboolean("opzioni", "talloncini_attivi")

    @property
    def reparto_appoggio(self):
        return self.cp["articoli"]["reparto_appoggio"]

    @property
    def articoli_ids(self):
        return [int(x) for x in self.cp["articoli"]["ids"].split(",") if x.strip().isdigit()]

    @property
    def ignora_cassa_veloce(self):
        return self.cp.getboolean("opzioni", "ignora_cassa_veloce")

    @property
    def intervallo(self):
        return self.cp.getint("opzioni", "intervallo_sec")

    def get_ultimo_id(self):
        return self.cp.getint("stato", "ultimo_id")

    def set_ultimo_id(self, valore):
        self.cp["stato"]["ultimo_id"] = str(valore)
        self.save()

    def set_stampante(self, nome):
        self.cp["stampante"]["nome"] = nome

    def set_modalita_stampa(self, modalita):
        self.cp["stampante"]["modalita"] = modalita

    def set_log_attivo(self, attivo):
        self.cp["opzioni"]["log_attivo"] = "true" if attivo else "false"

    def set_talloncini_attivi(self, attivi):
        self.cp["opzioni"]["talloncini_attivi"] = "true" if attivi else "false"

    def set_reparto_appoggio(self, reparto):
        self.cp["articoli"]["reparto_appoggio"] = reparto

    def set_ignora_cassa_veloce(self, attivo):
        self.cp["opzioni"]["ignora_cassa_veloce"] = "true" if attivo else "false"

    def set_articoli(self, ids, nomi):
        self.cp["articoli"]["ids"] = ",".join(map(str, ids))
        self.cp["articoli"]["nomi"] = ", ".join(nomi)