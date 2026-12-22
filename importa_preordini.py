"""Travasa i preordini web negli ordini sospesi di GSG (pickle protocollo 0).

La struttura SQLAlchemy non si reinventa: si clona un sospeso campione creato
da GSG e se ne sostituiscono i campi. Ogni blob viene riletto (round-trip)
prima di essere scritto: se non coincide, il preordine resta in attesa e
l'errore finisce nel diario. Ogni preordine importato passa a stato
'importato' con l'id del sospeso: ripetibile e reversibile.
"""
import copy
import datetime
import sqlite3
import threading
from decimal import Decimal

from logger import log
from preordini import DB_WEB, _tipologie
from sospesi_pickle import carica, clona, in_base64
from percorsi import SAGRA_DIR
import eventi_preordini as eventi

CAMPI_COPIA = ("copia_cliente", "copia_bar", "copia_cucina", "copia_pizzeria",
               "copia_rosticceria", "copia_reparto1", "copia_reparto2",
               "copia_reparto3")


def _migra_web(c):
    colonne = {r["name"] for r in c.execute("PRAGMA table_info(preordini)")}
    if "id_sospeso" not in colonne:
        c.execute("ALTER TABLE preordini ADD COLUMN id_sospeso INTEGER")


def assicura_esempio(db=None) -> bool:
    """Crea esempiosospeso.txt se manca: prima dal DB, poi dal template."""
    destino = SAGRA_DIR / "esempiosospeso.txt"
    if destino.exists():
        return False
    sorgente = None
    if db is not None:
        righe = db.query("SELECT ordine FROM sospesi ORDER BY id LIMIT 1")
        if righe:
            sorgente = righe[0]["ordine"]
    if sorgente is None:
        try:
            from campione_sospeso import CAMPIONE_BASE64
            sorgente = CAMPIONE_BASE64
        except ImportError:
            return False
    testo = (sorgente.decode("ascii")
             if isinstance(sorgente, (bytes, bytearray)) else str(sorgente)).strip()
    destino.write_text(testo + "\n", encoding="utf-8")
    log(f"Creato esempiosospeso.txt in {destino}")
    return True


def _campione(db):
    """Sospeso vero, poi esempiosospeso.txt, poi template incorporato."""
    assicura_esempio(db)
    righe = db.query("SELECT ordine FROM sospesi ORDER BY id LIMIT 1")
    if righe:
        return carica(righe[0]["ordine"])
    esterno = SAGRA_DIR / "esempiosospeso.txt"
    if esterno.exists():
        testo = "".join(esterno.read_text(encoding="utf-8",
                                          errors="ignore").split())
        if testo:
            return carica(testo)
    try:
        from campione_sospeso import CAMPIONE_BASE64
    except ImportError:
        return None
    return carica(CAMPIONE_BASE64)



def _listino(db) -> dict:
    reali = db.colonne_reali("articoli")
    if not reali:
        return {}
    pezzi = [f"{db.quot(reali['id'])} AS id",
             f"{db.quot(reali['descrizione'])} AS descrizione"]
    for alias, nomi in (("descrizionebreve", ("descrizionebreve",)),
                        ("aggregato", ("aggregato",)),
                        ("posizione", ("posizione", "pos")),
                        ("id_tipologia", ("id_tipologia", "tipologia")),
                        ("prezzo", ("prezzo",))):
        col = next((reali[n] for n in nomi if n in reali), None)
        pezzi.append(f"{db.quot(col)} AS {alias}" if col else f"NULL AS {alias}")
    for campo in CAMPI_COPIA:
        col = reali.get(campo)
        pezzi.append(f"{db.quot(col)} AS {campo}" if col else f"NULL AS {campo}")
    return {int(r["id"]): dict(r)
            for r in db.query(f"SELECT {', '.join(pezzi)} FROM articoli")}


def _momento_preordine(pre) -> datetime.datetime:
    """Quando il cliente ha salvato il preordine; 'adesso' se non leggibile."""
    grezzo = str(pre.get("creato_il") or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return datetime.datetime.strptime(grezzo, fmt)
        except ValueError:
            continue
    return datetime.datetime.now()


def _costruisci(campione, pre, righe, listino, tipi) -> str:
    nuovo = clona(campione)
    nuovo.cliente = pre["cliente"]
    nota_cliente = str(pre["note"] or "").strip()
    testa = f"PREORDINE {pre['codice']}"
    nuovo.note = (testa + (f" - {nota_cliente}" if nota_cliente else ""))[:250]
    nuovo.numeroTavolo = pre["tavolo"] or ""
    nuovo.coperti = pre["coperti"] or None
    nuovo.esportazione = bool(pre["asporto"])
    momento = _momento_preordine(pre)
    nuovo.data, nuovo.ora = momento, momento

    prototipo = nuovo.righe[0]
    nuove = []
    for i, r in enumerate(righe, start=1):
        art = listino.get(r["id_articolo"])
        if art is None:
            raise ValueError(f"articolo {r['id_articolo']} non piu' a listino")
        riga = copy.deepcopy(prototipo, {id(nuovo): nuovo})
        riga.descrizionebase = art["descrizione"]
        riga.descrizione = art["descrizione"]
        riga.descrizionebreve = art["descrizionebreve"] or art["descrizione"]
        riga.aggregato = art["aggregato"] or art["descrizione"]
        riga.prezzo = Decimal(str(r["prezzo"])).quantize(Decimal("0.01"))
        riga.quantita = int(r["quantita"])
        riga.posizione = art["posizione"] or 0
        tipo = tipi.get(art["id_tipologia"])
        riga.desc_tipologia = tipo["nome"] if tipo else "Altro"
        if tipo:
            riga.pos_tipologia = tipo["posizione"]
        for campo in CAMPI_COPIA:
            if art.get(campo) is not None:
                setattr(riga, campo, bool(art[campo]))
        riga.posizione_su_ordini = i
        riga.note = None
        nuove.append(riga)
    nuovo.righe[:] = nuove
    return in_base64(nuovo)


def importa(db, dry_run: bool = False):
    """Ritorna ([(codice, id_sospeso)], [(codice, errore)]).

    dry_run=True costruisce e verifica i blob senza scrivere nulla: e' il
    modo giusto per provarlo la prima volta.
    """
    campione = _campione(db)
    if campione is None:
        raise LookupError("Nessun ordine sospeso campione: ne' nella tabella "
                          "sospesi ne' incorporato. Creane uno in GSG ed "
                          "esportalo con esporta_campione.py.")
    if not getattr(campione, "righe", None):
        raise LookupError("Il sospeso campione non ha righe.")
    reali_sospesi = db.colonne_reali("sospesi")
    col_ordine = reali_sospesi.get("ordine")
    col_data = reali_sospesi.get("data_creazione")
    if not col_ordine or not col_data:
        raise LookupError("Tabella sospesi senza le colonne attese.")

    listino, tipi = _listino(db), _tipologie(db)
    web = sqlite3.connect(DB_WEB)
    web.row_factory = sqlite3.Row
    risultati, errori = [], []
    try:
        _migra_web(web)
        pendenti = [dict(r) for r in web.execute(
            "SELECT * FROM preordini WHERE stato = 'in_attesa' ORDER BY id")]
        for pre in pendenti:
            righe = [dict(r) for r in web.execute(
                "SELECT * FROM righe_preordine WHERE id_preordine = ? "
                "ORDER BY id", (pre["id"],))]
            try:
                if not righe:
                    raise ValueError("preordine senza righe")
                blob = _costruisci(campione, pre, righe, listino, tipi)
                riletto = carica(blob)
                if len(getattr(riletto, "righe", []) or []) != len(righe):
                    raise ValueError("round-trip: numero di righe diverso")
                if str(getattr(riletto, "cliente", "")) != pre["cliente"]:
                    raise ValueError("round-trip: cliente diverso")
                if dry_run:
                    risultati.append((pre["codice"], None))
                    continue
                adesso = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
                sql = (f"INSERT INTO {db.quot('sospesi')}"
                       f"({db.quot(col_ordine)}, {db.quot(col_data)}) "
                       f"VALUES(?,?)")
                if db.backend == "postgres":
                    id_sospeso = db.query(sql + " RETURNING id",
                                          (blob, adesso))[0]["id"]
                else:
                    db.esegui(sql, (blob, adesso))
                    id_sospeso = db.query(
                        "SELECT last_insert_rowid() AS m")[0]["m"]
                web.execute("UPDATE preordini SET stato = 'importato', "
                            "id_sospeso = ? WHERE id = ?",
                            (id_sospeso, pre["id"]))
                risultati.append((pre["codice"], id_sospeso))
                eventi.registra(f"Import {pre['codice']} -> sospeso id={id_sospeso}")
                eventi.registra(f"Import {pre['codice']} -> sospeso id={id_sospeso}")
                eventi.registra(f"Import {pre['codice']} -> sospeso id={id_sospeso}")
                eventi.registra(f"Import {pre['codice']} -> sospeso id={id_sospeso}")
                log(f"Preordine {pre['codice']} -> sospeso id={id_sospeso}")
            except Exception as err:  # noqa: BLE001 - un ordine non blocca gli altri
                errori.append((pre["codice"], str(err)))
                eventi.registra(f"Import {pre['codice']} fallito: {err}")
                eventi.registra(f"Import {pre['codice']} fallito: {err}")
                eventi.registra(f"Import {pre['codice']} fallito: {err}")
                eventi.registra(f"Import {pre['codice']} fallito: {err}")
                log(f"Import preordine {pre['codice']} fallito: {err}")
        web.commit()
    finally:
        web.close()
    return risultati, errori

class ImportatoreAutomatico:
    """Import periodico dei preordini; intervallo riletto dal Config a ogni ciclo."""

    def __init__(self, db, cfg, on_esito=None):
        self._db = db
        self._cfg = cfg
        self._on_esito = on_esito
        self._stop = threading.Event()
        self._thread = None
        self._avvisato = False
        self._avvisato = False
        self._avvisato = False
        self._avvisato = False

    @property
    def attivo(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def avvia(self):
        if self.attivo or not self._cfg.preordini_import_auto:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="import-preordini")
        self._thread.start()
        log(f"Import automatico preordini avviato ogni "
            f"{self._cfg.preordini_import_intervallo} s.")

    def ferma(self):
        self._stop.set()
        self._thread = None

    def _loop(self):
        while not self._stop.is_set():
            if self._stop.wait(self._cfg.preordini_import_intervallo):
                break
            try:
                risultati, errori = importa(self._db)
            except LookupError as err:
                if not self._avvisato:
                    log(f"Import automatico in attesa: {err}")
                    self._avvisato = True
                continue
            except LookupError as err:
                if not self._avvisato:
                    log(f"Import automatico in attesa: {err}")
                    eventi.registra(f"Import in attesa: {err}")
                    self._avvisato = True
                continue
            except LookupError as err:
                if not self._avvisato:
                    log(f"Import automatico in attesa: {err}")
                    eventi.registra(f"Import in attesa: {err}")
                    self._avvisato = True
                continue
            except LookupError as err:
                if not self._avvisato:
                    log(f"Import automatico in attesa: {err}")
                    eventi.registra(f"Import in attesa: {err}")
                    self._avvisato = True
                continue
            except Exception as err:  # noqa: BLE001 - il ciclo non deve morire
                log(f"Import automatico non riuscito: {err}")
                continue
            if risultati:
                self._avvisato = False
            if risultati:
                self._avvisato = False
            if risultati:
                self._avvisato = False
            if risultati:
                self._avvisato = False
            if (risultati or errori) and self._on_esito:
                self._on_esito(risultati, errori)
