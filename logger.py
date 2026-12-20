"""Log con timestamp su file e, se disponibile, su console.

La scrittura su file e' governata dal flag log_attivo in talloncini_daemon.ini
(attivo di default). La console, quando esiste, resta sempre informativa.

La scrittura e' ASINCRONA: log() mette la riga in coda e ritorna subito, un
thread dedicato la scrive a gruppi con una sola apertura del file per raffica.
Prima ogni riga apriva e chiudeva il file nel thread che loggava (interfaccia o
worker di stampa): su Windows ogni apertura costa un passaggio dal filtro
dell'antivirus, e uno stampa-talloncini da 20 pezzi faceva 20 aperture.
All'uscita (anche con sys.exit) la coda viene svuotata.
"""
import atexit
import queue
import sys
import threading
import time

from percorsi import LOG_FILE

_ATTIVO = True

# Dopo la prima riga di una raffica si aspetta un attimo per raccogliere le
# successive: una sola apertura del file per tutte.
FINESTRA_RAFFICA = 0.15

# Il file resta apribile/cancellabile dall'operatore fra un gruppo e l'altro:
# non teniamo mai il handle aperto.
_CODA: "queue.SimpleQueue" = queue.SimpleQueue()
_LOCK_AVVIO = threading.Lock()
_THREAD = None


def is_attivo() -> bool:
    return _ATTIVO


def _riga(messaggio: str) -> str:
    return f"[{time.strftime('%d/%m %H:%M:%S')}] {messaggio}"


def _scrivi_gruppo(righe: list) -> None:
    """Scrittura protetta: un disco pieno non deve mai uccidere il demone."""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("\n".join(righe) + "\n")
    except OSError as err:
        if sys.stdout is not None:
            print(f"LOG NON SCRIVIBILE ({err}): {len(righe)} righe perse")


def _scrittore() -> None:
    """Thread di scrittura: raccoglie le raffiche e le scrive in un colpo."""
    while True:
        voce = _CODA.get()                     # attende la prima riga
        time.sleep(FINESTRA_RAFFICA)           # lascia accumulare la raffica
        righe, eventi = [], []
        while True:
            if isinstance(voce, threading.Event):
                eventi.append(voce)            # richiesta di svuotamento
            else:
                righe.append(voce)
            try:
                voce = _CODA.get_nowait()
            except queue.Empty:
                break
        if righe:
            _scrivi_gruppo(righe)
        for evento in eventi:
            evento.set()


def _avvia_se_serve() -> None:
    global _THREAD
    if _THREAD is not None:
        return
    with _LOCK_AVVIO:
        if _THREAD is None:
            _THREAD = threading.Thread(target=_scrittore, name="log-writer",
                                       daemon=True)
            _THREAD.start()


def _accoda(riga: str) -> None:
    _avvia_se_serve()
    _CODA.put(riga)


def svuota(timeout: float = 3.0) -> bool:
    """Attende che tutte le righe accodate siano su disco. True se ci riesce."""
    if _THREAD is None:
        return True
    fatto = threading.Event()
    _CODA.put(fatto)
    return fatto.wait(timeout)


atexit.register(svuota)


def set_attivo(attivo: bool) -> None:
    """Abilita/disabilita il file lasciando una traccia del cambio di stato."""
    global _ATTIVO
    if attivo == _ATTIVO:
        return
    if not attivo:
        _accoda(_riga("=== Log disattivato da configurazione ==="))
    _ATTIVO = attivo
    if attivo:
        _accoda(_riga("=== Log riattivato da configurazione ==="))


def log(messaggio: str) -> None:
    riga = _riga(messaggio)
    if _ATTIVO:
        _accoda(riga)
    # Con --noconsole sys.stdout puo' essere None: il file resta la fonte di verita'.
    if sys.stdout is not None:
        print(riga)
